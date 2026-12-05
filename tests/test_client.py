#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线测试：假传输层，不连真实钱迹、不碰真实账号。
运行：python3 -m unittest discover -s tests -v"""
import csv
import io
import json
import sys
import os
import stat
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from qianji_mcp import client as client_mod  # noqa: E402
from qianji_mcp.client import QianjiClient, QianjiError, signature, md5  # noqa: E402
from qianji_mcp.client import membership_from_userinfo  # noqa: E402
from qianji_mcp import session_store  # noqa: E402
from qianji_mcp.stats import bills_to_csv, compute_stats  # noqa: E402


def envelope(data, ec=200):
    return json.dumps({"ec": ec, "em": "", "data": data})


class FakeTransport:
    """按 path 路由的假上游；记录每次请求的 headers/body 供断言。"""

    def __init__(self):
        self.calls = []
        self.routes = {}

    def add(self, path, fn):
        self.routes[path] = fn

    def __call__(self, url, headers, body_str):
        path = url.replace("https://api.qianjiapp.com", "")
        from urllib.parse import parse_qs

        body = {k: v[0] for k, v in parse_qs(body_str).items()}
        self.calls.append({"path": path, "headers": dict(headers), "body": body})
        fn = self.routes.get(path)
        if fn is None:
            return envelope(None, ec=5)
        return fn(headers, body)


def make_client(fake):
    return QianjiClient(
        session={"uid": "", "utoken": "", "devid": "mac-0123456789abcdef"},
        fetcher=fake,
        now_ms=lambda: 1700000000000,
        sleeper=lambda s: None,  # 离线测试不真睡（9002 退避/限速）
    )


class SignatureTest(unittest.TestCase):
    def test_signature_matches_expected_formula(self):
        # 独立复算签名公式（常量在测试里重写一遍防抄错）
        ms = 1700000000000
        sig = signature("/syncv2/pull", ms)
        reqid = md5(
            "com.mutangtech.qianji"
            + str(ms + 1207 + 9081127)
            + "syncv2"
            + "pull"
            + "free20170908&x_*1127"
        )
        self.assertEqual(sig["reqidv2"], reqid)
        self.assertEqual(
            sig["tok"],
            md5(reqid + "1172020" + "syncv2" + md5(reqid + "michaeljackson") + "pull"),
        )

    def test_bad_path_rejected(self):
        with self.assertRaises(ValueError):
            signature("/a/b/c", 1)


class LoginTest(unittest.TestCase):
    def test_login_success_and_password_md5_only(self):
        fake = FakeTransport()
        seen = {}

        def login_fn(headers, body):
            seen.update(body)
            seen["headers"] = headers
            return envelope({"user": {"id": 12345, "name": "测试"}, "token": "tok-abc"})

        fake.add("/account/login", login_fn)
        client = make_client(fake)
        info = client.login("a@b.com", "plain-password", "mac-0123456789abcdef")
        self.assertEqual(info["uid"], "12345")
        self.assertEqual(seen["pwd"], md5("plain-password"))
        self.assertNotIn("plain-password", json.dumps(seen))
        self.assertEqual(client.session["utoken"], "tok-abc")
        self.assertNotIn("utoken", seen["headers"])  # 登录请求不带 utoken

    def test_login_failure_ec8888(self):
        fake = FakeTransport()
        fake.add("/account/login", lambda h, b: envelope(None, ec=8888))
        client = make_client(fake)
        with self.assertRaises(QianjiError) as ctx:
            client.login("a@b.com", "x", "mac-0")
        self.assertEqual(ctx.exception.code, "QIANJI_8888")


class SyncTest(unittest.TestCase):
    def _client_with_sync(self):
        fake = FakeTransport()
        pages = {
            0: {
                "hasmore": 1, "bookid": "-1", "pageoffset": 1, "pagesign": "s1",
                "deletes": [],
                "changes": [
                    {"id": 8100000000000000001, "bookid": -1, "cateid": 101,
                     "type": 0, "time": 1767225600, "money": "12.50", "remark": "午餐"},
                ],
                "categories": [
                    {"id": 101, "name": "餐饮", "bookid": -1, "parentid": -1, "type": 0, "level": 1},
                ],
            },
            1: {
                "hasmore": 0, "bookid": "-1", "pageoffset": 2, "pagesign": "s2",
                "deletes": [],
                "changes": [
                    {"id": 8100000000000000002, "bookid": -1, "cateid": 101,
                     "type": 1, "time": 1767312000, "money": "100.00", "remark": "工资"},
                    {"id": 8100000000000000003, "bookid": -1, "cateid": 101,
                     "type": 20, "time": 1767398400, "money": "2.50", "remark": "退款",
                     "extra": {"refundsid": "8100000000000000001"}},
                ],
                "lasttimes": {"-1": 1767398400},
            },
        }

        def pull(headers, body):
            # syncv2/pull 必须带 htoken 与 utoken
            assert headers.get("htoken") == "1", "pull 缺 htoken"
            assert headers.get("utoken") == "tok-abc", "pull 缺 utoken"
            return envelope(pages[int(body["pageoffset"])])

        fake.add("/syncv2/pull", pull)
        client = make_client(fake)
        client.session = {"uid": "12345", "utoken": "tok-abc", "devid": "mac-0"}
        return client

    def test_sync_pagination_and_big_id_lossless(self):
        client = self._client_with_sync()
        result = client.sync_pull_all("-1")
        self.assertEqual(len(result["bills"]), 3)
        ids = {b["id"] for b in result["bills"]}
        self.assertIn("8100000000000000001", ids)  # 大整数 ID 无损
        self.assertEqual(result["cursors"], {"-1": "1767398400"})

    def test_stats_with_refund_offset(self):
        client = self._client_with_sync()
        result = client.sync_pull_all("-1")
        stats = compute_stats(result["bills"], result["categories"], bookid="-1")
        self.assertEqual(stats["totals"]["expense"], "12.50")
        self.assertEqual(stats["totals"]["income"], "100.00")
        self.assertEqual(stats["totals"]["refund_offset"], "2.50")
        self.assertEqual(stats["totals"]["net_expense"], "10.00")
        cat = stats["by_category"][0]
        self.assertEqual(cat["name"], "餐饮")
        self.assertEqual(cat["expense"], "10.00")  # 12.50 - 退款 2.50


class BudgetTest(unittest.TestCase):
    def test_budget_flts_and_remaining(self):
        fake = FakeTransport()
        seen = {}

        def budget(headers, body):
            seen.update(body)
            return envelope({"list": [{"budgetid": "1", "money": "1000", "used": "125.50", "flag": 1}]})

        fake.add("/budget/list", budget)
        # 预算是会员功能、budget_list 前端先查档位：给会员档位的 init
        fake.add("/client/init", lambda h, b: envelope({
            "userinfo": {"id": "1", "name": "t", "viptype": "1",
                         "vipstart": "1700000000", "vipend": "4999999999"},
            "userconfigs": {}, "books": []}))
        client = make_client(fake)
        client.session = {"uid": "1", "utoken": "t", "devid": "mac-0"}
        out = client.budget_list(bookid="-1", kind="month", year=2026, month=1)
        self.assertEqual(json.loads(seen["flts"]), {"month": "2026,1"})
        self.assertEqual(out["list"][0]["remaining"], "874.50")

    def test_budget_row_without_used_defaults_to_zero(self):
        # 2026-12-04 会员账号实测：个别预算行不带 used 字段，此前缺 used
        # 即报 BUDGET_STRUCTURE 是客户端校验过严；缺失按 0 计。
        fake = FakeTransport()

        def budget(headers, body):
            return envelope({"list": [
                {"budgetid": "1", "money": "1000", "used": "125.50", "flag": 1},
                {"budgetid": "2", "money": "500", "flag": 1},
            ]})

        fake.add("/budget/list", budget)
        fake.add("/client/init", lambda h, b: envelope({
            "userinfo": {"id": "1", "name": "t", "viptype": "1",
                         "vipstart": "1700000000", "vipend": "4999999999"},
            "userconfigs": {}, "books": []}))
        client = make_client(fake)
        client.session = {"uid": "1", "utoken": "t", "devid": "mac-0"}
        out = client.budget_list(bookid="-1", kind="month", year=2026, month=12)
        self.assertEqual(out["list"][1]["used"], "0")
        self.assertEqual(out["list"][1]["remaining"], "500")

    def test_empty_structure_is_error_not_empty(self):
        fake = FakeTransport()
        fake.add("/book/list", lambda h, b: envelope({"unexpected": []}))
        client = make_client(fake)
        client.session = {"uid": "1", "utoken": "t", "devid": "mac-0"}
        with self.assertRaises(QianjiError):
            client.book_list()


class MembershipTierTest(unittest.TestCase):
    """档位判定（userinfo.vip*）：实测普通账号三字段均为 -1。"""

    def test_free_account_shape(self):
        m = membership_from_userinfo(
            {"viptype": "-1", "vipstart": "-1", "vipend": "-1"})
        self.assertEqual(m["tier"], "free")

    def test_missing_fields_unknown(self):
        self.assertEqual(membership_from_userinfo({})["tier"], "unknown")
        self.assertEqual(membership_from_userinfo(None)["tier"], "unknown")

    def test_member_active(self):
        m = membership_from_userinfo(
            {"viptype": "2", "vipstart": "1700000000", "vipend": "4999999999"},
            now_ts=1700000000)
        self.assertEqual(m["tier"], "member")

    def test_member_no_end_value(self):
        m = membership_from_userinfo({"viptype": "2", "vipend": "-1"},
                                     now_ts=1700000000)
        self.assertEqual(m["tier"], "member")

    def test_expired_member_is_free(self):
        m = membership_from_userinfo(
            {"viptype": "2", "vipstart": "1600000000", "vipend": "1650000000"},
            now_ts=1700000000)
        self.assertEqual(m["tier"], "free")


def _env_em(ec, em):
    return json.dumps({"ec": ec, "em": em, "data": None})


class MembershipTranslationTest(unittest.TestCase):
    """服务端码翻译（兜底层）：会员门槛的 8888 翻成 MEMBERSHIP，
    其余情形（版本门槛、9002、登录失败）保持原有报错口径。"""

    def _client(self, path, ec, em):
        fake = FakeTransport()
        fake.add(path, lambda h, b: _env_em(ec, em))
        client = make_client(fake)
        client.session = {"uid": "1", "utoken": "t", "devid": "mac-0"}
        return client

    def test_8888_member_wording_translated(self):
        client = self._client("/book/submit", 8888, "请升级会员后再使用此功能")
        with self.assertRaises(QianjiError) as ctx:
            client.call("/book/submit", {})
        self.assertEqual(ctx.exception.code, "MEMBERSHIP")
        self.assertIn("多账本", ctx.exception.message)

    def test_8888_on_gated_path_translated_without_em(self):
        client = self._client("/budget/list", 8888, "")
        with self.assertRaises(QianjiError) as ctx:
            client.call("/budget/list", {})
        self.assertEqual(ctx.exception.code, "MEMBERSHIP")
        self.assertIn("预算", ctx.exception.message)

    def test_8888_version_wording_not_translated(self):
        client = self._client("/budget/list", 8888, "当前版本太旧，请从应用市场更新")
        with self.assertRaises(QianjiError) as ctx:
            client.call("/budget/list", {})
        self.assertEqual(ctx.exception.code, "QIANJI_8888")

    def test_8888_validation_wording_on_gated_path_not_translated(self):
        # 2026-12-04 会员账号实测：门控路径上的 8888 也可能是纯参数校验
        # （请选择账本 / 此分类不存在 / 请设置开始执行日期），仅凭路径
        # 翻成「会员未开通」是误标；上游文案应原样抛出。
        for em in ("请选择账本", "参数错误：此分类不存在3- 308125",
                   "请设置开始执行日期"):
            client = self._client("/repeat_task/submit", 8888, em)
            with self.assertRaises(QianjiError) as ctx:
                client.call("/repeat_task/submit", {})
            self.assertEqual(ctx.exception.code, "QIANJI_8888")
            self.assertIn(em, ctx.exception.message)

    def test_9002_saving_family_not_translated(self):
        # 2026-12-04 结案：存钱写家族当年的 9002 真因是旧载荷方言
        # 错误（rule 缺 mode 键、startInSec 应为 start），修正载荷后
        # 会员账号全链路通过；9002 不再按「疑似会员门槛」翻译，
        # 与通用路径一样原样抛出 QIANJI_9002。
        client = self._client("/saving/deposit", 9002, "")
        with self.assertRaises(QianjiError) as ctx:
            client.call("/saving/deposit", {})
        self.assertEqual(ctx.exception.code, "QIANJI_9002")

    def test_9002_generic_path_not_translated(self):
        client = self._client("/asset/statend", 9002, "参数错误")
        with self.assertRaises(QianjiError) as ctx:
            client.call("/asset/statend", {})
        self.assertEqual(ctx.exception.code, "QIANJI_9002")


class PacingAndThrottleRetryTest(unittest.TestCase):
    """请求频率优化（2026-12-04）：相邻请求最小间隔 + 纯读路径在
    ec=9002 时退避重试、写路径绝不自动重试。"""

    def _client(self, fake, **kw):
        kw.setdefault("now_ms", lambda: 1700000000000)
        kw.setdefault("pace_key", ("test", id(self)))
        return QianjiClient(
            session={"uid": "", "utoken": "", "devid": "mac-0123456789abcdef"},
            fetcher=fake, **kw)

    def test_pacing_sleeps_deficit_between_calls(self):
        fake = FakeTransport()
        fake.add("/asset/list", lambda h, b: envelope({"list": [], "groups": []}))
        sleeps = []
        ticks = iter([100.0, 100.25, 102.0])
        client = self._client(fake, min_interval=1.0,
                              sleeper=sleeps.append,
                              clock=lambda: next(ticks))
        client.call("/asset/list")
        client.call("/asset/list")
        client.call("/asset/list")
        # 第 2 次调用时只过了 0.25s，须补 0.75s；第 3 次已过 1.25s，不睡。
        self.assertEqual(len(sleeps), 1)
        self.assertAlmostEqual(sleeps[0], 0.75)

    def test_pacing_is_shared_across_client_instances(self):
        fake = FakeTransport()
        fake.add("/asset/list", lambda h, b: envelope({"list": [], "groups": []}))
        sleeps = []
        ticks = iter([200.0, 200.25])
        key = ("test", id(self), "shared")
        client_mod._PROCESS_PACE_LAST.pop(key, None)
        try:
            c1 = self._client(fake, min_interval=1.0,
                              sleeper=sleeps.append,
                              clock=lambda: next(ticks), pace_key=key)
            c2 = self._client(fake, min_interval=1.0,
                              sleeper=sleeps.append,
                              clock=lambda: next(ticks), pace_key=key)
            c1.call("/asset/list")
            c2.call("/asset/list")
        finally:
            client_mod._PROCESS_PACE_LAST.pop(key, None)
        self.assertEqual(sleeps, [0.75])

    def test_pacing_disabled_with_zero_interval(self):
        fake = FakeTransport()
        fake.add("/asset/list", lambda h, b: envelope({"list": [], "groups": []}))
        sleeps = []
        client = self._client(fake, min_interval=0, sleeper=sleeps.append,
                              clock=lambda: 0.0)
        client.call("/asset/list")
        client.call("/asset/list")
        self.assertEqual(sleeps, [])

    def test_read_path_retries_on_9002_with_backoff(self):
        fake = FakeTransport()
        state = {"n": 0}

        def flaky(h, b):
            state["n"] += 1
            if state["n"] < 3:
                return envelope(None, ec=9002)
            return envelope({"list": [], "groups": []})

        fake.add("/asset/list", flaky)
        sleeps = []
        client = self._client(fake, min_interval=0, sleeper=sleeps.append,
                              clock=lambda: 0.0)
        out = client.call("/asset/list")
        self.assertEqual(out, {"list": [], "groups": []})
        self.assertEqual(state["n"], 3)
        self.assertEqual(sleeps, [8, 20])

    def test_read_path_gives_up_after_two_retries(self):
        fake = FakeTransport()
        fake.add("/asset/list", lambda h, b: envelope(None, ec=9002))
        client = self._client(fake, min_interval=0, sleeper=lambda s: None,
                              clock=lambda: 0.0)
        with self.assertRaises(QianjiError) as ctx:
            client.call("/asset/list")
        self.assertEqual(ctx.exception.code, "QIANJI_9002")
        self.assertEqual(len(fake.calls), 3)

    def test_asset_statend_is_write_path_and_not_retried(self):
        fake = FakeTransport()
        fake.add("/asset/statend", lambda h, b: envelope(None, ec=9002))
        client = self._client(fake, min_interval=0, sleeper=lambda s: None,
                              clock=lambda: 0.0)
        with self.assertRaises(QianjiError) as ctx:
            client.call("/asset/statend", {"did": "a1", "month": "202612"})
        self.assertEqual(ctx.exception.code, "QIANJI_9002")
        self.assertEqual(len(fake.calls), 1)

    def test_write_path_never_retries_on_9002(self):
        fake = FakeTransport()
        fake.add("/asset/submit", lambda h, b: envelope(None, ec=9002))
        client = self._client(fake, min_interval=0, sleeper=lambda s: None,
                              clock=lambda: 0.0)
        with self.assertRaises(QianjiError) as ctx:
            client.call("/asset/submit", {"v": "{}"})
        self.assertEqual(ctx.exception.code, "QIANJI_9002")
        self.assertEqual(len(fake.calls), 1)


class SessionStoreSecurityTest(unittest.TestCase):
    def test_write_json_secures_directory_and_file(self):
        with tempfile.TemporaryDirectory() as parent:
            directory = os.path.join(parent, "cfg")
            os.makedirs(directory, mode=0o755)
            path = os.path.join(directory, "session.json")
            session_store._write_json(path, {"uid": "u1"})
            self.assertEqual(stat.S_IMODE(os.stat(directory).st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)


class NormalizeBillTest(unittest.TestCase):
    def test_missing_remark_defaults_empty(self):
        from qianji_mcp.client import normalize_bill

        bill = normalize_bill({"id": "1", "bookid": "-1", "money": "4",
                               "time": "1700000000", "type": "20"})
        self.assertEqual(bill["remark"], "")
        self.assertEqual(bill["money"], "4")


class CsvExportSecurityTest(unittest.TestCase):
    def test_formula_injection_is_escaped_without_changing_money(self):
        bills = [{
            "id": "1", "bookid": "-1", "cateid": "10", "type": 0,
            "money": "-12.34", "time": 1700000000,
            "remark": "=HYPERLINK(\"https://example.invalid\")",
            "extra": {"curr": {"ss": "+CNY", "sv": "-12.34"}},
        }]
        categories = [{"id": "10", "name": "@危险分类"}]
        rows = list(csv.reader(io.StringIO(bills_to_csv(bills, categories))))
        header, row = rows[0], rows[1]
        data = dict(zip(header, row))
        self.assertEqual(data["money"], "-12.34")
        self.assertEqual(data["base_money"], "-12.34")
        self.assertEqual(data["source_money"], "-12.34")
        self.assertEqual(data["remark"], "'=HYPERLINK(\"https://example.invalid\")")
        self.assertEqual(data["category"], "'@危险分类")
        self.assertEqual(data["currency"], "'+CNY")


if __name__ == "__main__":
    unittest.main()
