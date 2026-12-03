#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
本地统计（无独立统计 API）：口径与 qianji-bridge docs/03 数据模型一致。
- type 0 支出 / 1 收入计入普通收支
- type 20 退款：按退款发生期间抵扣原账单分类支出（找不到原单时单列为未关联退款）
- type 2 转账 / 3 信用卡还款 / 5 报销 / 其他：单列，不计入普通收支
- 分类汇总跟随父分类归并到一级分类
金额用 Decimal，字符串进出，绝不用 float。
"""
from decimal import Decimal
import datetime

TZ = datetime.timezone(datetime.timedelta(hours=8))  # Asia/Shanghai

TYPE_LABELS = {0: "支出", 1: "收入", 2: "转账", 3: "信用卡还款", 5: "报销相关", 20: "退款"}


def bill_date(ts_seconds: int) -> str:
    return datetime.datetime.fromtimestamp(int(ts_seconds), tz=TZ).strftime("%Y-%m-%d")


def _root_category(bill, categories_by_key, bills_by_id):
    source = bill
    if bill.get("type") == 20:
        ref = (bill.get("extra") or {}).get("refundsid") if isinstance(bill.get("extra"), dict) else None
        if ref is not None and str(ref) in bills_by_id:
            source = bills_by_id[str(ref)]
    cate = categories_by_key.get((str(source.get("bookid")), str(source.get("cateid")))) \
        or categories_by_key.get(("*", str(source.get("cateid"))))
    visited = set()
    while cate and str(cate.get("parentid")) != "-1" and cate["id"] not in visited:
        visited.add(cate["id"])
        parent = categories_by_key.get((str(cate.get("bookid")), str(cate.get("parentid")))) \
            or categories_by_key.get(("*", str(cate.get("parentid"))))
        if not parent:
            break
        cate = parent
    if cate:
        return {"id": str(cate["id"]), "name": cate.get("name", "未分类")}
    return {"id": str(source.get("cateid", "-1")), "name": "未分类"}


def compute_stats(bills, categories, date_from=None, date_to=None, bookid=None):
    """date_from/date_to 为 YYYY-MM-DD（含两端），按账单发生日期过滤。"""
    cats_by_key = {}
    for c in categories:
        cats_by_key[(str(c.get("bookid")), str(c.get("id")))] = c
        cats_by_key.setdefault(("*", str(c.get("id"))), c)
    bills_by_id = {str(b["id"]): b for b in bills}

    total_expense = Decimal("0")
    total_income = Decimal("0")
    refund_offset = Decimal("0")
    by_category = {}
    by_month = {}
    other = {}  # type -> {"count": int, "money": Decimal}

    selected = []
    for b in bills:
        if bookid is not None and str(b.get("bookid")) != str(bookid):
            continue
        d = bill_date(b["time"])
        if date_from and d < date_from:
            continue
        if date_to and d > date_to:
            continue
        selected.append(b)

    for b in selected:
        money = Decimal(str(b["money"]))
        t = b.get("type")
        month = bill_date(b["time"])[:7]
        m = by_month.setdefault(month, {"expense": Decimal("0"), "income": Decimal("0"), "refund_offset": Decimal("0")})
        if t == 0:
            total_expense += money
            m["expense"] += money
            root = _root_category(b, cats_by_key, bills_by_id)
            c = by_category.setdefault(root["id"], {"id": root["id"], "name": root["name"], "expense": Decimal("0"), "income": Decimal("0")})
            c["expense"] += money
        elif t == 1:
            total_income += money
            m["income"] += money
            root = _root_category(b, cats_by_key, bills_by_id)
            c = by_category.setdefault(root["id"], {"id": root["id"], "name": root["name"], "expense": Decimal("0"), "income": Decimal("0")})
            c["income"] += money
        elif t == 20:
            refund_offset += money
            m["refund_offset"] += money
            root = _root_category(b, cats_by_key, bills_by_id)
            c = by_category.setdefault(root["id"], {"id": root["id"], "name": root["name"], "expense": Decimal("0"), "income": Decimal("0")})
            c["expense"] -= money
        else:
            o = other.setdefault(str(t), {"type": t, "label": TYPE_LABELS.get(t, "未确认类型"), "count": 0, "money": Decimal("0")})
            o["count"] += 1
            o["money"] += money

    def dec(x):
        return format(x, "f")

    return {
        "count": len(selected),
        "totals": {
            "expense": dec(total_expense),
            "income": dec(total_income),
            "refund_offset": dec(refund_offset),
            "net_expense": dec(total_expense - refund_offset),
            "balance": dec(total_income - (total_expense - refund_offset)),
        },
        "by_month": [
            {"month": k, "expense": dec(v["expense"]), "income": dec(v["income"]), "refund_offset": dec(v["refund_offset"])}
            for k, v in sorted(by_month.items())
        ],
        "by_category": [
            {"id": v["id"], "name": v["name"], "expense": dec(v["expense"]), "income": dec(v["income"])}
            for v in sorted(by_category.values(), key=lambda x: -x["expense"])
        ],
        "other_types": [
            {"type": v["type"], "label": v["label"], "count": v["count"], "money": dec(v["money"])}
            for v in other.values()
        ],
        "range": {"from": date_from, "to": date_to, "bookid": bookid},
    }
