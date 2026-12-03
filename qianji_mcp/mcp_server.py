#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
钱迹 MCP：纯 Python 标准库实现 MCP stdio（JSON-RPC），零第三方依赖。
工具：
  qianji_status     登录态 + 账本列表 + 主币种（/client/init）
  qianji_books      账本列表与成员（/book/list）
  qianji_bills      按账本+日期范围拉账单（/syncv2/pull 全量分页后本地过滤）
  qianji_categories 分类层级（同步结果）
  qianji_budget     月/年预算与剩余（/budget/list）
  qianji_stats      本地统计（不对上游发统计请求，上游无此 API）
  qianji_add_bill   记一笔普通账单（唯一写工具；写入后回拉核验才算成功）

会话来自同目录 session.json（由 login.py 生成，0600）。未登录时工具返回明确错误，
不会假装空数据。
"""
import json
import sys

from .client import QianjiClient, QianjiError
from .session_store import load_session
from .stats import compute_stats, bill_date

PROTOCOL_VERSION = "2024-11-05"
from . import __version__  # noqa: E402

SERVER_INFO = {"name": "qianji", "version": __version__}


def get_client():
    session = load_session()
    if session is None:
        raise QianjiError(
            "NOT_LOGGED_IN",
            "尚未登录：请先运行 qianji login 完成一次登录（密码只在本机输入）",
        )
    return QianjiClient(session=session)


def tool_status(_args):
    client = get_client()
    init = client.client_init()
    user = init.get("userinfo") or {}
    configs = init.get("userconfigs") or {}
    books = [
        {"bookid": str(b.get("bookid")), "name": b.get("name")}
        for b in init.get("books", [])
        if isinstance(b, dict)
    ]
    return {
        "logged_in": True,
        "uid": str(user.get("id")),
        "user_name": user.get("name"),
        "main_currency": configs.get("mcurrency"),
        "books": books,
        "book_count": len(books),
    }


def tool_books(args):
    client = get_client()
    include_hidden = bool(args.get("include_hidden", False))
    books = client.book_list(include_hidden=include_hidden)
    init = client.client_init()
    members_by_book = {}
    for b in init.get("books", []):
        if isinstance(b, dict):
            members_by_book[str(b.get("bookid"))] = b.get("members")
    out = []
    for b in books:
        item = dict(b)
        item["bookid"] = str(b.get("bookid"))
        if members_by_book.get(item["bookid"]) is not None:
            item.setdefault("members", members_by_book[item["bookid"]])
        out.append(item)
    return {"list": out, "count": len(out), "include_hidden": include_hidden}


def _fetch_bills(client, bookid):
    return client.sync_pull_all(bookid=str(bookid))


def tool_bills(args):
    client = get_client()
    bookid = str(args.get("bookid", "-1"))
    date_from = args.get("from")
    date_to = args.get("to")
    limit = int(args.get("limit", 200))
    result = _fetch_bills(client, bookid)
    bills = []
    for b in result["bills"]:
        d = bill_date(b["time"])
        if date_from and d < date_from:
            continue
        if date_to and d > date_to:
            continue
        item = dict(b)
        item["date"] = d
        bills.append(item)
    bills.sort(key=lambda x: (x["time"], x["id"]))
    total = len(bills)
    return {
        "total": total,
        "returned": min(total, limit),
        "truncated": total > limit,
        "list": bills[:limit],
        "range": {"from": date_from, "to": date_to, "bookid": bookid},
        "note": "total 为该范围内全量条数；truncated=true 时 list 只是前 limit 条，不能据此做全量统计，请用 qianji_stats",
    }


def tool_categories(args):
    client = get_client()
    bookid = str(args.get("bookid", "-1"))
    result = _fetch_bills(client, bookid)
    cats = [
        c for c in result["categories"]
        if str(c.get("bookid")) in (bookid, "-1")
    ]
    cats.sort(key=lambda c: (c.get("level") or 1, str(c.get("id"))))
    return {"list": cats, "count": len(cats), "bookid": bookid}


def tool_budget(args):
    client = get_client()
    kind = args.get("kind", "month")
    result = client.budget_list(
        bookid=str(args.get("bookid", "-1")),
        kind=kind,
        year=args.get("year"),
        month=args.get("month"),
    )
    return result


def _resolve_book_id(client, book_arg):
    if not book_arg:
        return "-1"
    books = client.book_list(include_hidden=True)
    for b in books:
        if str(b.get("bookid")) == str(book_arg):
            return str(book_arg)
    for b in books:
        if b.get("name") == book_arg:
            return str(b.get("bookid"))
    raise QianjiError("BOOK_NOT_FOUND", f"找不到账本「{book_arg}」")


def _when_from_date(date_str):
    if not date_str:
        return None
    import datetime

    tz = datetime.timezone(datetime.timedelta(hours=8))
    try:
        d = datetime.datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        raise QianjiError("PERIOD", f"日期格式应为 YYYY-MM-DD：{date_str}")
    return int(d.replace(hour=12, tzinfo=tz).timestamp())


def tool_add_bill(args):
    client = get_client()
    money = args.get("money")
    category = args.get("category")
    if money in (None, "") or category in (None, ""):
        raise QianjiError("PARAM", "记账需要 money（金额）与 category（分类名或 ID）")
    bill_type = int(args.get("type", 0))
    bookid = _resolve_book_id(client, args.get("bookid") or args.get("book"))
    cate = client.resolve_category(bookid, str(category), bill_type)
    created = client.create_bill(
        bookid=bookid,
        cateid=str(cate["id"]),
        money=str(money),
        bill_type=bill_type,
        remark=str(args.get("remark", "")),
        when=_when_from_date(args.get("date")),
        currency=args.get("currency"),
        base_money=args.get("base_money"),
    )
    created["category_name"] = cate.get("name")
    created["bookid"] = bookid
    return created


def tool_add_bills(args):
    client = get_client()
    items = args.get("bills")
    if not isinstance(items, list) or not items:
        raise QianjiError("PARAM", "批量记账需要 bills 数组（至少一笔）")
    specs = []
    for item in items:
        if not isinstance(item, dict):
            raise QianjiError("PARAM", "bills 的每一项必须是对象")
        money = item.get("money")
        category = item.get("category")
        if money in (None, "") or category in (None, ""):
            raise QianjiError("PARAM", "每笔需要 money 与 category")
        bill_type = int(item.get("type", 0))
        bookid = _resolve_book_id(client, item.get("bookid") or item.get("book"))
        cate = client.resolve_category(bookid, str(category), bill_type)
        specs.append({
            "bookid": bookid, "cateid": str(cate["id"]), "money": str(money),
            "bill_type": bill_type, "remark": str(item.get("remark", "")),
            "when": _when_from_date(item.get("date")),
            "currency": item.get("currency"),
            "base_money": item.get("base_money"),
        })
    created = client.create_bills(specs)
    return {"bills": created, "count": len(created)}


def tool_currencies(args):
    client = get_client()
    return {"base": client.base_currency(), "currencies": client.currencies()}


def tool_update_bill(args):
    client = get_client()
    bill_id = args.get("id")
    if not bill_id:
        raise QianjiError("PARAM", "改账需要账单 id")
    bill_type = args.get("type")
    bill_type = int(bill_type) if bill_type is not None else None
    cateid = None
    if args.get("category"):
        # 先定位账单所在账本与最终类型，再解析分类
        raw = client._find_raw_bill(str(bill_id))
        final_type = bill_type if bill_type is not None else int(raw.get("type", 0))
        cate = client.resolve_category(str(raw.get("bookid")), str(args["category"]), final_type)
        cateid = str(cate["id"])
    return client.update_bill(
        str(bill_id),
        money=str(args["money"]) if args.get("money") is not None else None,
        cateid=cateid,
        bill_type=bill_type,
        remark=str(args["remark"]) if args.get("remark") is not None else None,
        when=_when_from_date(args.get("date")),
    )


def tool_delete_bill(args):
    client = get_client()
    bill_id = args.get("id")
    if not bill_id:
        raise QianjiError("PARAM", "删账需要账单 id")
    return client.delete_bill(str(bill_id))


def tool_assets(args):
    return {"assets": get_client().list_assets(include_hidden=bool(args.get("include_hidden")))}


def tool_debts(args):
    return {"debts": get_client().list_debts()}


def tool_create_asset(args):
    return {"asset": get_client().submit_asset(
        name=args.get("name"), money=args.get("money"),
        asset_type=int(args.get("type", 1)), currency=args.get("currency"),
        icon=args.get("icon"), color=args.get("color"),
        remark=args.get("remark"))}


def tool_update_asset(args):
    return {"asset": get_client().submit_asset(
        asset_id=args.get("id"), name=args.get("name"),
        money=args.get("money"), currency=args.get("currency"),
        icon=args.get("icon"), color=args.get("color"),
        remark=args.get("remark"))}


def tool_create_category(args):
    client = get_client()
    bookid = _resolve_book_id(client, args.get("book"))
    cate_type = int(args.get("type", 0))
    parent_id = None
    if args.get("parent"):
        parent_id = str(client.resolve_category(bookid, str(args["parent"]), cate_type)["id"])
    return {"category": client.create_category(
        name=args.get("name"), cate_type=cate_type,
        bookid=bookid, icon=args.get("icon"), parent_id=parent_id)}


def tool_update_category(args):
    if not args.get("id"):
        raise QianjiError("PARAM", "改分类需要分类 id")
    return {"category": get_client().update_category(
        str(args["id"]), name=args.get("name"), icon=args.get("icon"))}


def tool_delete_category(args):
    if not args.get("id"):
        raise QianjiError("PARAM", "删分类需要分类 id")
    return get_client().delete_category(str(args["id"]))


def _asset_by_ref(client, ref):
    for a in client.list_assets(include_hidden=True):
        if a["id"] == str(ref) or a.get("name") == ref:
            return a
    raise QianjiError("ASSET_NOT_FOUND", f"找不到资产「{ref}」")


def _do_transfer_tool(args, credit):
    client = get_client()
    bookid = _resolve_book_id(client, args.get("book"))
    src = _asset_by_ref(client, args.get("from_asset"))
    dst = _asset_by_ref(client, args.get("to_asset"))
    return {"transfer": client.create_transfer(
        bookid=bookid, from_id=src["id"], target_id=dst["id"],
        money=args.get("money"), fee=args.get("fee") or 0,
        discount=args.get("discount") or 0,
        remark=args.get("remark") or "", credit=credit)}


def tool_transfer(args):
    return _do_transfer_tool(args, credit=False)


def tool_repayment(args):
    return _do_transfer_tool(args, credit=True)


def tool_delete_asset(args):
    if not args.get("asset"):
        raise QianjiError("PARAM", "删资产需要资产名称或 id")
    client = get_client()
    asset = _asset_by_ref(client, str(args["asset"]))
    return client.delete_asset(asset["id"])


def tool_batch_modify(args):
    client = get_client()
    category_id = None
    if args.get("category"):
        bookid = _resolve_book_id(client, args.get("book"))
        cate = client.resolve_category(bookid, str(args["category"]),
                                       1 if args.get("income") else 0)
        category_id = str(cate["id"])
    bookid = None
    if args.get("book"):
        bookid = _resolve_book_id(client, args.get("book"))
    return client.batch_modify_bills(
        [str(x) for x in args.get("ids") or []],
        category_id=category_id, remark=args.get("remark"),
        when=_when_from_date(args.get("date")), bookid=bookid)


def tool_batch_delete(args):
    return get_client().batch_delete_bills([str(x) for x in args.get("ids") or []])


def tool_set_asset_hidden(args):
    if not args.get("asset"):
        raise QianjiError("PARAM", "需要资产名称或 id")
    client = get_client()
    asset = _asset_by_ref(client, str(args["asset"]))
    return client.set_asset_hidden(asset["id"], bool(args.get("hidden")))


def tool_saving_plans(args):
    return {"plans": get_client().list_saving_plans()}


def tool_repeat_tasks(args):
    return {"tasks": get_client().list_repeat_tasks()}


def tool_installments(args):
    return {"plans": get_client().list_installments()}


def tool_tags(args):
    return {"groups": get_client().list_tags()}


def tool_create_tag_group(args):
    return {"group": get_client().create_tag_group(args.get("name"))}


def tool_update_tag_group(args):
    return {"group": get_client().update_tag_group(
        str(args.get("id")), args.get("name"))}


def tool_delete_tag_group(args):
    return get_client().delete_tag_group(str(args.get("id")))


def _group_by_ref(client, ref):
    for g in client.list_tags():
        if str(g.get("id")) == str(ref) or g.get("name") == ref:
            return g
    raise QianjiError("TAG", f"找不到标签组「{ref}」")


def tool_create_tag(args):
    client = get_client()
    group = _group_by_ref(client, args.get("group"))
    return {"tag": client.create_tag(
        args.get("name"), group["id"], color=args.get("color") or "#3B82F6")}


def tool_update_tag(args):
    if not args.get("id"):
        raise QianjiError("PARAM", "改标签需要标签 id")
    client = get_client()
    group_id = None
    if args.get("group"):
        group_id = _group_by_ref(client, args["group"])["id"]
    return {"tag": client.update_tag(
        str(args["id"]), name=args.get("name"), color=args.get("color"),
        group_id=group_id)}


def tool_delete_tag(args):
    return get_client().delete_tag(str(args.get("id")))


def tool_archive_tag(args):
    return get_client().archive_tag(str(args.get("id")))


def tool_create_refund(args):
    if not args.get("id") or args.get("money") in (None, ""):
        raise QianjiError("PARAM", "退款需要原账单 id 与 money")
    return get_client().create_refund(
        str(args["id"]), str(args["money"]),
        remark=str(args["remark"]) if args.get("remark") else None,
        when=_when_from_date(args.get("date")),
    )


def tool_reimburse_bill(args):
    if not args.get("id") or args.get("money") in (None, ""):
        raise QianjiError("PARAM", "报销需要账单 id 与 money")
    return get_client().reimburse(
        str(args["id"]), str(args["money"]),
        remark=str(args["remark"]) if args.get("remark") else None,
        when=_when_from_date(args.get("date")),
    )


def tool_upgrade_reimbursement(args):
    return get_client().upgrade_reimbursement()


def tool_cancel_reimbursement(args):
    if not args.get("id"):
        raise QianjiError("PARAM", "取消报销需要账单 id")
    return get_client().cancel_reimburse(str(args["id"]))


def tool_stats(args):
    client = get_client()
    # 口径与 CLI/验收一致：不传 bookid = 全部账本合计；传了（含 "-1" 主账本）才按账本过滤。
    bookid_arg = args.get("bookid")
    result = _fetch_bills(client, str(bookid_arg) if bookid_arg is not None else "-1")
    return compute_stats(
        result["bills"],
        result["categories"],
        date_from=args.get("from"),
        date_to=args.get("to"),
        bookid=str(bookid_arg) if bookid_arg is not None else None,
    )


TOOLS = [
    {
        "name": "qianji_status",
        "description": "查看钱迹登录态、主币种与账本列表（只读）",
        "inputSchema": {"type": "object", "properties": {}},
        "handler": tool_status,
    },
    {
        "name": "qianji_books",
        "description": "列出账本及成员（只读）。include_hidden=true 时含隐藏账本",
        "inputSchema": {
            "type": "object",
            "properties": {"include_hidden": {"type": "boolean"}},
        },
        "handler": tool_books,
    },
    {
        "name": "qianji_bills",
        "description": "按账本与日期范围查询账单（只读）。from/to 为 YYYY-MM-DD（含两端），日期按 Asia/Shanghai。返回 total 全量条数，list 受 limit 截断",
        "inputSchema": {
            "type": "object",
            "properties": {
                "bookid": {"type": "string"},
                "from": {"type": "string"},
                "to": {"type": "string"},
                "limit": {"type": "integer"},
            },
        },
        "handler": tool_bills,
    },
    {
        "name": "qianji_categories",
        "description": "列出指定账本的分类层级（只读，来自同步结果）",
        "inputSchema": {
            "type": "object",
            "properties": {"bookid": {"type": "string"}},
        },
        "handler": tool_categories,
    },
    {
        "name": "qianji_budget",
        "description": "查询月/年预算、已用与剩余（只读）。kind=month 需 year+month，kind=year 需 year",
        "inputSchema": {
            "type": "object",
            "properties": {
                "bookid": {"type": "string"},
                "kind": {"type": "string", "enum": ["month", "year"]},
                "year": {"type": "integer"},
                "month": {"type": "integer"},
            },
        },
        "handler": tool_budget,
    },
    {
        "name": "qianji_add_bill",
        "description": "记一笔普通账单（写入）。money 金额（最多两位小数），category 分类名或 ID，type 0=支出（默认）/1=收入，bookid/book 可填账本名或 ID（缺省主账本），remark 备注，date 可选 YYYY-MM-DD（缺省今天）。currency 给出原币币种（如 USD）时 money 为原币金额，自动按币种表汇率折本位币并记录原币；base_money 可显式指定实际本位币金额覆盖折算。写入后自动回拉核验，核验通过才返回成功",
        "inputSchema": {
            "type": "object",
            "properties": {
                "money": {"type": "string"},
                "category": {"type": "string"},
                "type": {"type": "integer", "enum": [0, 1, 5]},
                "bookid": {"type": "string"},
                "book": {"type": "string"},
                "remark": {"type": "string"},
                "date": {"type": "string"},
                "currency": {"type": "string"},
                "base_money": {"type": "string"},
            },
            "required": ["money", "category"],
        },
        "handler": tool_add_bill,
    },
    {
        "name": "qianji_add_bills",
        "description": "批量记账（写入）：bills 数组一次提交，每项字段同 qianji_add_bill（money/category 必填）。全部校验通过才提交，逐笔回拉核验",
        "inputSchema": {
            "type": "object",
            "properties": {
                "bills": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "money": {"type": "string"},
                            "category": {"type": "string"},
                            "type": {"type": "integer", "enum": [0, 1, 5]},
                            "bookid": {"type": "string"},
                            "book": {"type": "string"},
                            "remark": {"type": "string"},
                            "date": {"type": "string"},
                            "currency": {"type": "string"},
                            "base_money": {"type": "string"},
                        },
                        "required": ["money", "category"],
                    },
                },
            },
            "required": ["bills"],
        },
        "handler": tool_add_bills,
    },
    {
        "name": "qianji_currencies",
        "description": "币种表：本位币与各币种 baseprice（1 单位折合本位币的价格）",
        "inputSchema": {"type": "object", "properties": {}},
        "handler": tool_currencies,
    },
    {
        "name": "qianji_update_bill",
        "description": "修改一笔普通账单（写入）。id 必填；money/category/type/remark/date 均为可选，只改给出的项；改 type 时必须同时给 category。带资产关联/图片/外币/标签或已关联退款报销的账单会拒绝。写入后回拉核验",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "money": {"type": "string"},
                "category": {"type": "string"},
                "type": {"type": "integer", "enum": [0, 1, 5]},
                "remark": {"type": "string"},
                "date": {"type": "string"},
            },
            "required": ["id"],
        },
        "handler": tool_update_bill,
    },
    {
        "name": "qianji_delete_bill",
        "description": "删除一笔账单（写入，不可恢复）。id 必填；已关联退款或报销的账单会拒绝。删除后回拉确认不存在才返回成功",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}},
            "required": ["id"],
        },
        "handler": tool_delete_bill,
    },
    {
        "name": "qianji_assets",
        "description": "资产账户列表（现金/银行卡/信用卡等及余额、分组）。include_hidden 可选",
        "inputSchema": {
            "type": "object",
            "properties": {"include_hidden": {"type": "boolean"}},
        },
        "handler": tool_assets,
    },
    {
        "name": "qianji_debts",
        "description": "借入/借出记录列表（钱迹的借贷账户，含方向与状态）",
        "inputSchema": {"type": "object", "properties": {}},
        "handler": tool_debts,
    },
    {
        "name": "qianji_create_asset",
        "description": "新建资产账户（写入）。name 名称、money 初始余额必填；type 缺省 1（现金类），currency 缺省 CNY，icon 缺省 cash，color 缺省 #3B82F6。写入后回拉核验",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "money": {"type": "string"},
                "type": {"type": "integer"},
                "currency": {"type": "string"},
                "icon": {"type": "string"},
                "color": {"type": "string"},
                "remark": {"type": "string"},
            },
            "required": ["name", "money"],
        },
        "handler": tool_create_asset,
    },
    {
        "name": "qianji_update_asset",
        "description": "修改资产账户（写入）：按 id 修改名称/余额/币种/图标/颜色/备注，至少给一项。写入后回拉核验",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "name": {"type": "string"},
                "money": {"type": "string"},
                "currency": {"type": "string"},
                "icon": {"type": "string"},
                "color": {"type": "string"},
                "remark": {"type": "string"},
            },
            "required": ["id"],
        },
        "handler": tool_update_asset,
    },
    {
        "name": "qianji_create_category",
        "description": "新建分类（写入）。name 必填；type 0 支出（缺省）/ 1 收入；book 账本名或 ID（缺省默认账本）；icon 图标名可选；parent 为父分类名或 ID 时建子分类（类型须与父分类一致）。写入后回拉核验",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "type": {"type": "integer"},
                "book": {"type": "string"},
                "icon": {"type": "string"},
                "parent": {"type": "string"},
            },
            "required": ["name"],
        },
        "handler": tool_create_category,
    },
    {
        "name": "qianji_update_category",
        "description": "修改分类名称或图标（写入）。id 必填，name/icon 至少给一项。写入后回拉核验",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "name": {"type": "string"},
                "icon": {"type": "string"},
            },
            "required": ["id"],
        },
        "handler": tool_update_category,
    },
    {
        "name": "qianji_delete_category",
        "description": "删除分类（写入）。写入后回拉核验确实消失",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}},
            "required": ["id"],
        },
        "handler": tool_delete_category,
    },
    {
        "name": "qianji_transfer",
        "description": "资产间转账（写入）。from_asset/to_asset 为资产名称或 ID；money 为来源总出账；fee/discount 二选一，账单金额 = 出账 − |手续费或优惠| 即目标实际入账。成功标准含两资产余额变动核验",
        "inputSchema": {
            "type": "object",
            "properties": {
                "from_asset": {"type": "string"},
                "to_asset": {"type": "string"},
                "money": {"type": "string"},
                "fee": {"type": "string"},
                "discount": {"type": "string"},
                "remark": {"type": "string"},
                "book": {"type": "string"},
            },
            "required": ["from_asset", "to_asset", "money"],
        },
        "handler": tool_transfer,
    },
    {
        "name": "qianji_repayment",
        "description": "信用卡还款（写入，资产间划转）。参数与转账相同",
        "inputSchema": {
            "type": "object",
            "properties": {
                "from_asset": {"type": "string"},
                "to_asset": {"type": "string"},
                "money": {"type": "string"},
                "fee": {"type": "string"},
                "discount": {"type": "string"},
                "remark": {"type": "string"},
                "book": {"type": "string"},
            },
            "required": ["from_asset", "to_asset", "money"],
        },
        "handler": tool_repayment,
    },
    {
        "name": "qianji_delete_asset",
        "description": "删除资产（写入）。asset 为资产名称或 ID。写入后回拉核验确实消失",
        "inputSchema": {
            "type": "object",
            "properties": {"asset": {"type": "string"}},
            "required": ["asset"],
        },
        "handler": tool_delete_asset,
    },
    {
        "name": "qianji_batch_modify_bills",
        "description": "批量改账（写入）：对多笔普通账单统一改分类/备注/日期/账本。ids 为账单 ID 数组；带退款/报销关联或资产关联的账单会被整体拒绝。写入后逐笔回拉核验",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ids": {"type": "array", "items": {"type": "string"}},
                "category": {"type": "string"},
                "income": {"type": "boolean"},
                "remark": {"type": "string"},
                "date": {"type": "string"},
                "book": {"type": "string"},
            },
            "required": ["ids"],
        },
        "handler": tool_batch_modify,
    },
    {
        "name": "qianji_batch_delete_bills",
        "description": "批量删账（写入，不可恢复）：ids 为账单 ID 数组；带关联的账单会被整体拒绝。写入后逐笔回拉核验",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ids": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["ids"],
        },
        "handler": tool_batch_delete,
    },
    {
        "name": "qianji_set_asset_hidden",
        "description": "隐藏或恢复显示资产（写入）。asset 为资产名称或 ID，hidden=true 隐藏、false 显示。已是目标状态时直接返回",
        "inputSchema": {
            "type": "object",
            "properties": {
                "asset": {"type": "string"},
                "hidden": {"type": "boolean"},
            },
            "required": ["asset", "hidden"],
        },
        "handler": tool_set_asset_hidden,
    },
    {
        "name": "qianji_saving_plans",
        "description": "存钱计划列表（只读；在 App 内创建的计划可在此查看，接口创建尚未研究通）",
        "inputSchema": {"type": "object", "properties": {}},
        "handler": tool_saving_plans,
    },
    {
        "name": "qianji_repeat_tasks",
        "description": "周期记账任务列表（只读）",
        "inputSchema": {"type": "object", "properties": {}},
        "handler": tool_repeat_tasks,
    },
    {
        "name": "qianji_installments",
        "description": "分期计划列表（只读）",
        "inputSchema": {"type": "object", "properties": {}},
        "handler": tool_installments,
    },
    {
        "name": "qianji_tags",
        "description": "标签组与标签列表（只读）",
        "inputSchema": {"type": "object", "properties": {}},
        "handler": tool_tags,
    },
    {
        "name": "qianji_create_tag_group",
        "description": "新建标签组（写入）。写入后回拉核验",
        "inputSchema": {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
        },
        "handler": tool_create_tag_group,
    },
    {
        "name": "qianji_update_tag_group",
        "description": "修改标签组名（写入）。写入后回拉核验",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}, "name": {"type": "string"}},
            "required": ["id", "name"],
        },
        "handler": tool_update_tag_group,
    },
    {
        "name": "qianji_delete_tag_group",
        "description": "删除标签组（写入）。写入后回拉核验确实消失",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}},
            "required": ["id"],
        },
        "handler": tool_delete_tag_group,
    },
    {
        "name": "qianji_create_tag",
        "description": "新建标签（写入）。group 为标签组名称或 ID；color 缺省 #3B82F6。写入后回拉核验",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "group": {"type": "string"},
                "color": {"type": "string"},
            },
            "required": ["name", "group"],
        },
        "handler": tool_create_tag,
    },
    {
        "name": "qianji_update_tag",
        "description": "修改标签（写入）：改名、改色或移动到另一标签组。写入后回拉核验",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "name": {"type": "string"},
                "color": {"type": "string"},
                "group": {"type": "string"},
            },
            "required": ["id"],
        },
        "handler": tool_update_tag,
    },
    {
        "name": "qianji_delete_tag",
        "description": "删除标签（写入）。写入后回拉核验确实消失",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}},
            "required": ["id"],
        },
        "handler": tool_delete_tag,
    },
    {
        "name": "qianji_archive_tag",
        "description": "归档标签（写入）：归档后不再出现在活动标签列表。写入后回拉核验",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}},
            "required": ["id"],
        },
        "handler": tool_archive_tag,
    },
    {
        "name": "qianji_create_refund",
        "description": "对一笔普通支出退款（写入）。id 为原支出账单，money 退款金额（可部分退，累计不超过原支出）。写入后回拉核验",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "money": {"type": "string"},
                "remark": {"type": "string"},
                "date": {"type": "string"},
            },
            "required": ["id", "money"],
        },
        "handler": tool_create_refund,
    },
    {
        "name": "qianji_reimburse_bill",
        "description": "报销一笔待报销（type=5）账单（写入）。money 报销金额，不超过原账单。写入后回拉核验",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "money": {"type": "string"},
                "remark": {"type": "string"},
                "date": {"type": "string"},
            },
            "required": ["id", "money"],
        },
        "handler": tool_reimburse_bill,
    },
    {
        "name": "qianji_upgrade_reimbursement",
        "description": "一次性账号迁移：启用新版报销。账号级不可逆操作，只在用户明确要求时调用；未启用时报销会报 REIMBURSE_UPGRADE_REQUIRED",
        "inputSchema": {"type": "object", "properties": {}},
        "handler": tool_upgrade_reimbursement,
    },
    {
        "name": "qianji_cancel_reimbursement",
        "description": "取消一笔待报销账单的报销关系（写入）。写入后回拉核验",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}},
            "required": ["id"],
        },
        "handler": tool_cancel_reimbursement,
    },
    {
        "name": "qianji_stats",
        "description": "本地统计指定范围的收支、分类汇总与月度趋势（只读，基于全量拉取后本地计算；退款在发生期抵扣原分类支出，转账/还款/报销单列）。不传 bookid = 全部账本合计；传 bookid 只统计该账本",
        "inputSchema": {
            "type": "object",
            "properties": {
                "bookid": {"type": "string"},
                "from": {"type": "string"},
                "to": {"type": "string"},
            },
        },
        "handler": tool_stats,
    },
]

TOOL_MAP = {t["name"]: t for t in TOOLS}


def make_result(payload):
    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(payload, ensure_ascii=False, indent=2),
            }
        ],
        "isError": False,
    }


def make_error(message):
    return {"content": [{"type": "text", "text": message}], "isError": True}


def handle(request):
    method = request.get("method")
    rid = request.get("id")
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rid, "result": {}}
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {k: t[k] for k in ("name", "description", "inputSchema")}
                    for t in TOOLS
                ]
            },
        }
    if method == "tools/call":
        params = request.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        tool = TOOL_MAP.get(name)
        if tool is None:
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": make_error(f"未知工具：{name}"),
            }
        try:
            payload = tool["handler"](args)
            return {"jsonrpc": "2.0", "id": rid, "result": make_result(payload)}
        except QianjiError as e:
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": make_error(f"[{e.code}] {e.message}"),
            }
        except Exception as e:  # 不吞未知错误，如实报出类型
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": make_error(f"[INTERNAL] {type(e).__name__}: {e}"),
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            continue
        response = handle(request)
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
