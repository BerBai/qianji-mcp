#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
钱迹私有后端只读客户端（网页登录画像）。

协议来源：cloverstd/qianji-bridge 的公开研究文档与 server/client.ts 参考实现
（docs/01 认证与签名、docs/02 接口参考，交叉核对于 2026-12-03）。
签名常量与画像原样取自该参考实现，不自行逆向。

传输层关键约束（2026-12-03 实测定位，勿改回 urllib）：
钱迹服务端按「全小写」请求头名读取画像字段（如 vs），且大小写敏感。
urllib 的 Request.add_header 会把头名首字母大写（Vs/Pkg/…），服务端读不到
vs 就按版本 0 处理，一切已认证接口统一回 ec=8888「当前版本太旧」。
fetch（fangzhengjin 实现）按规范发小写头名所以可用。本模块改用
http.client 逐字发送小写头名，已用真实账号实测 init/book/list 通过。

硬约束（v1 只读）：
- 本模块没有任何写接口调用：不包含 /bill/syncall、/bill/refund2、/baoxiao/*。
- ID 与金额全程字符串：响应 JSON 用 parse_int=str / parse_float=str 无损解析。
- 未知结构抛错，绝不把空结果伪装成「没有数据」。
- 密码只在 login() 调用处以明文传入并立即 MD5，明文不落盘、不进日志。
"""
import base64
import hashlib
import http.client
import json
import os
import ssl
import time
import urllib.parse

BASE_URL = "https://api.qianjiapp.com"

PROFILE = {
    "pkg": "com.mutangtech.qianji",
    "vs": "1207",
    "vsn": "4.5.1b3",
    "os": "1",
    "osvs": "36",
    "clang": "zh",
    "cregion": "CN",
    "timezoneoffset": "28800",
    "mk": "beta",
    "devbrand": "MCP",
    "devname": "MCP",
}

# 需要 htoken: 1 的路径（与参考实现一致，只读版只用到前者与 tag/list）
HTOKEN_PATHS = {"/syncv2/pull", "/bill/syncall", "/tag/list"}

EC_MESSAGES = {
    8888: "登录失败，请核对邮箱和密码或重新登录",
    400404: "钱迹签名校验失败：画像/签名可能已变更，或本机时间不准",
    9002: "钱迹拒绝了请求参数（ec=9002），当前操作未完成",
    5: "钱迹接口不存在或已变更（ec=5）",
}


def md5(s: str) -> str:
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def signature(path: str, ms: int):
    """与 bridge server/client.ts 的 signature() 逐字对应。"""
    parts = path.split("/")
    if len(parts) != 3 or not parts[1] or not parts[2]:
        raise ValueError("接口路径必须恰好两段：/{ctrl}/{act}")
    ctrl, act = parts[1], parts[2]
    reqidv2 = md5(
        PROFILE["pkg"]
        + str(ms + int(PROFILE["vs"]) + 9081127)
        + ctrl
        + act
        + "free20170908&x_*1127"
    )
    tok = md5(reqidv2 + "1172020" + ctrl + md5(reqidv2 + "michaeljackson") + act)
    return {"ctrl": ctrl, "act": act, "reqidv2": reqidv2, "tok": tok}


class QianjiError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def parse_upstream(text: str):
    """无损解析：所有 JSON 数字先变字符串，避免大整数 ID 被 float/int 舍入后丢真。
    注意 Python int 本身任意精度，parse_int=str 主要是统一口径并保住原始文本形式。"""
    try:
        return json.loads(text, parse_int=str, parse_float=str)
    except Exception:
        raise QianjiError("UPSTREAM_FORMAT", "钱迹返回了无法解析的数据")


def em_message(data):
    """em 有时是二次编码的 JSON 字符串 {"msg": ...}，解出可读消息供报错。"""
    em = data.get("em") if isinstance(data, dict) else None
    if isinstance(em, str) and em.strip().startswith("{"):
        try:
            msg = json.loads(em).get("msg")
            if isinstance(msg, str) and msg:
                return msg
        except Exception:
            pass
    return em if isinstance(em, str) else ""


def _raw_post(url, headers, body_str):
    """逐字发送小写头名的 POST（见模块头注）。支持 HTTPS_PROXY 环境变量（CONNECT 隧道）。"""
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname
    port = parsed.port or 443
    path = parsed.path or "/"
    body = body_str.encode("utf-8")
    ctx = ssl.create_default_context()
    proxy_url = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    try:
        if proxy_url:
            p = urllib.parse.urlparse(proxy_url)
            conn = http.client.HTTPSConnection(
                p.hostname, p.port or 8080, timeout=25, context=ctx
            )
            tunnel_headers = {}
            if p.username:
                cred = base64.b64encode(
                    f"{urllib.parse.unquote(p.username)}:{urllib.parse.unquote(p.password or '')}".encode()
                ).decode()
                tunnel_headers["Proxy-Authorization"] = f"Basic {cred}"
            conn.set_tunnel(host, port, headers=tunnel_headers)
        else:
            conn = http.client.HTTPSConnection(host, port, timeout=25, context=ctx)
        conn.putrequest("POST", path, skip_accept_encoding=True)
        for k, v in headers.items():
            conn.putheader(k, str(v))
        conn.putheader("Content-Length", str(len(body)))
        conn.endheaders(body)
        resp = conn.getresponse()
        text = resp.read().decode("utf-8")
        status = resp.status
        conn.close()
    except QianjiError:
        raise
    except Exception:
        raise QianjiError("UPSTREAM_UNCERTAIN", "钱迹连接超时或中断，请重试查询")
    if status != 200:
        raise QianjiError("UPSTREAM_HTTP", f"钱迹服务暂不可用（HTTP {status}）")
    return text


class QianjiClient:
    def __init__(self, session=None, fetcher=None, now_ms=None):
        # session: {"uid": str, "utoken": str, "devid": str}
        self.session = session or {"uid": "", "utoken": "", "devid": ""}
        self._fetcher = fetcher  # 可注入的假传输层（测试用）：fn(url, headers, body_str) -> text
        self._now_ms = now_ms or (lambda: int(time.time() * 1000))
        self._last_ms = {}

    # ---------- 传输层 ----------
    def _http_post(self, url, headers, body_str):
        if self._fetcher is not None:
            return self._fetcher(url, headers, body_str)
        return _raw_post(url, headers, body_str)

    def call(self, path, body=None):
        body = dict(body or {})
        ms = max(self._now_ms(), self._last_ms.get(path, 0) + 1)
        self._last_ms[path] = ms
        headers = dict(PROFILE)
        headers.update(signature(path, ms))
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        headers["devid"] = self.session.get("devid", "")
        if self.session.get("utoken"):
            headers["utoken"] = self.session["utoken"]
        if path in HTOKEN_PATHS:
            headers["htoken"] = "1"
        fields = dict(body)
        uid = self.session.get("uid", "")
        if uid:
            fields.setdefault("uid", uid)
            fields.setdefault("fr", uid)
        body_str = urllib.parse.urlencode(
            {k: str(v) for k, v in fields.items()}
        )
        text = self._http_post(BASE_URL + path, headers, body_str)
        data = parse_upstream(text)
        if not isinstance(data, dict) or "ec" not in data:
            raise QianjiError("UPSTREAM_FORMAT", "钱迹返回信封结构异常（缺 ec）")
        ec = int(data["ec"])
        if ec != 200:
            upstream_msg = em_message(data)
            msg = upstream_msg or EC_MESSAGES.get(ec, f"钱迹返回业务错误（ec={ec}）")
            raise QianjiError(f"QIANJI_{ec}", msg)
        return data.get("data")

    # ---------- 登录 ----------
    @staticmethod
    def new_devid():
        import secrets

        return "mac-" + secrets.token_hex(8)

    def login(self, email: str, password_plain: str, devid: str):
        """密码只在此处即时 MD5 后发送；明文不保存。调用方负责持久化 devid。"""
        anon = QianjiClient(
            session={"uid": "", "utoken": "", "devid": devid},
            fetcher=self._fetcher,
            now_ms=self._now_ms,
        )
        result = anon.call(
            "/account/login", {"v": email, "pwd": md5(password_plain)}
        )
        if (
            not isinstance(result, dict)
            or not isinstance(result.get("user"), dict)
            or result["user"].get("id") in (None, "")
            or not isinstance(result.get("token"), str)
            or not result.get("token")
        ):
            raise QianjiError("LOGIN_RESPONSE", "登录响应不完整，未保存会话")
        uid = str(result["user"]["id"])
        if uid.startswith("__"):
            raise QianjiError("LOGIN_RESPONSE", "登录响应异常，未保存会话")
        self.session = {
            "uid": uid,
            "utoken": result["token"],
            "devid": devid,
        }
        return {
            "uid": uid,
            "name": result["user"].get("name"),
            "email": result["user"].get("email"),
        }

    # ---------- 只读接口 ----------
    def client_init(self):
        data = self.call("/client/init", {})
        if (
            not isinstance(data, dict)
            or not isinstance(data.get("userinfo"), dict)
            or str(data["userinfo"].get("id", "")) != self.session.get("uid", "")
        ):
            raise QianjiError(
                "INIT_STRUCTURE", "初始化返回的账号信息不完整"
            )
        # 上游对无账本账号不返回 books 字段（参考实现同口径：缺失即空列表）；
        # 字段存在但不是列表仍属结构异常，必须抛错。
        if "books" in data and not isinstance(data["books"], list):
            raise QianjiError("INIT_STRUCTURE", "初始化返回的账本列表结构异常")
        data.setdefault("books", [])
        return data

    def book_list(self, include_hidden=False):
        data = self.call("/book/list", {"t": -1 if include_hidden else 1})
        return require_list(data, "list")

    def sync_pull_all(self, bookid="-1"):
        """全量拉取一个账本的账单与分类：游标分页走完才返回，失败不返回半成品。"""
        bills = {}
        categories = {}
        deletes = []
        cur_bookid, pageoffset, pagesign = str(bookid), 0, ""
        lasttimes = "0"
        seen = set()
        complete = False
        cursors = None
        for _page in range(1000):
            key = json.dumps([cur_bookid, pageoffset, pagesign])
            if key in seen:
                raise QianjiError("SYNC_STALLED", "同步游标没有前进，已中止")
            seen.add(key)
            data = self.call(
                "/syncv2/pull",
                {
                    "bookid": cur_bookid,
                    "pageoffset": pageoffset,
                    "pagesign": pagesign,
                    "lasttimes": lasttimes,
                },
            )
            if (
                not isinstance(data, dict)
                or str(data.get("hasmore")) not in ("0", "1")
                or data.get("bookid") is None
                or not isinstance(data.get("deletes"), list)
            ):
                raise QianjiError("SYNC_STRUCTURE", "同步响应结构异常")
            for raw in require_list(data, "changes"):
                b = normalize_bill(raw)
                bills[b["id"]] = b
            for did in data["deletes"]:
                if not str(did).lstrip("-").isdigit():
                    raise QianjiError("SYNC_DELETE", "删除记录 ID 无效")
                deletes.append(str(did))
                bills.pop(str(did), None)
            if data.get("categories") is not None:
                for raw in require_list(data, "categories"):
                    c = normalize_category(raw)
                    categories[c["bookid"] + ":" + c["id"]] = c
            if str(data["hasmore"]) == "0":
                lt = data.get("lasttimes")
                if not isinstance(lt, dict):
                    raise QianjiError("SYNC_CURSOR", "同步缺少最终增量游标")
                cursors = lt
                complete = True
                break
            cur_bookid = str(data["bookid"])
            pageoffset = int(data["pageoffset"])
            pagesign = str(data["pagesign"])
        if not complete:
            raise QianjiError("SYNC_LIMIT", "同步超过页数上限，已中止")
        return {
            "bills": list(bills.values()),
            "categories": list(categories.values()),
            "deletes": deletes,
            "cursors": cursors,
        }

    def budget_list(self, bookid="-1", kind="month", year=None, month=None):
        if kind == "month":
            if year is None or month is None:
                raise QianjiError("PERIOD", "月预算需要 year 与 month")
            flts = json.dumps({"month": f"{int(year)},{int(month)}"})
        else:
            if year is None:
                raise QianjiError("PERIOD", "年预算需要 year")
            flts = json.dumps({"year": str(int(year))})
        data = self.call("/budget/list", {"bookid": str(bookid), "flts": flts})
        out = []
        for b in require_list(data, "list"):
            if b.get("money") is None or b.get("used") is None:
                raise QianjiError("BUDGET_STRUCTURE", "预算金额结构尚未确认")
            from decimal import Decimal

            item = dict(b)
            item["money"] = str(b["money"])
            item["used"] = str(b["used"])
            item["remaining"] = str(
                Decimal(str(b["money"])) - Decimal(str(b["used"]))
            )
            out.append(item)
        return {"list": out, "daystats": data.get("daystats") if isinstance(data, dict) else None}


def require_list(data, field="list"):
    if (
        not isinstance(data, dict)
        or not isinstance(data.get(field), list)
        or any(
            not isinstance(x, dict) for x in data[field]
        )
    ):
        raise QianjiError(
            "UPSTREAM_STRUCTURE",
            f"接口数据结构尚未确认（{field} 不是对象数组），不能判断为空数据",
        )
    return data[field]


def normalize_bill(raw):
    if (
        not isinstance(raw, dict)
        or raw.get("id") is None
        or raw.get("bookid") is None
        or raw.get("money") is None
        or raw.get("time") is None
    ):
        raise QianjiError("BILL_STRUCTURE", "账单结构不完整，同步未保存")
    from decimal import Decimal, InvalidOperation

    try:
        money = Decimal(str(raw["money"]))
        btype = int(raw["type"])
        btime = int(raw["time"])
    except (InvalidOperation, ValueError, TypeError, KeyError):
        raise QianjiError("BILL_STRUCTURE", "账单金额或类型无效")
    out = dict(raw)
    out.update(
        {
            "id": str(raw["id"]),
            "bookid": str(raw["bookid"]),
            "userid": str(raw.get("userid", "")),
            "cateid": str(raw.get("cateid", "-1")),
            "type": btype,
            "time": btime,
            "money": format(money, "f"),
        }
    )
    return out


def normalize_category(raw):
    if not isinstance(raw, dict) or raw.get("id") is None or not isinstance(
        raw.get("name"), str
    ):
        raise QianjiError("CATEGORY_STRUCTURE", "分类结构不完整")
    out = dict(raw)
    out.update(
        {
            "name": str(raw["name"]),
            "id": str(raw["id"]),
            "bookid": str(raw.get("bookid", "-1")),
            "parentid": str(raw.get("parentid", "-1")),
            "type": int(raw["type"]) if raw.get("type") is not None else None,
            "level": int(raw.get("level", 1)),
        }
    )
    return out
