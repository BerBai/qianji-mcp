#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线测试：假传输层，不连真实钱迹、不碰真实账号。
运行：python3 -m unittest discover -s tests -v"""
import json
import sys
import os
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from qianji_mcp.client import QianjiClient, QianjiError, signature, md5  # noqa: E402
from qianji_mcp.stats import compute_stats  # noqa: E402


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
    )


class SignatureTest(unittest.TestCase):
    def test_signature_matches_reference_formula(self):
        # 与 bridge client.ts 逐字对照的独立复算（常量在测试里重写一遍防抄错）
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
        client = make_client(fake)
        client.session = {"uid": "1", "utoken": "t", "devid": "mac-0"}
        out = client.budget_list(bookid="-1", kind="month", year=2026, month=1)
        self.assertEqual(json.loads(seen["flts"]), {"month": "2026,1"})
        self.assertEqual(out["list"][0]["remaining"], "874.50")

    def test_empty_structure_is_error_not_empty(self):
        fake = FakeTransport()
        fake.add("/book/list", lambda h, b: envelope({"unexpected": []}))
        client = make_client(fake)
        client.session = {"uid": "1", "utoken": "t", "devid": "mac-0"}
        with self.assertRaises(QianjiError):
            client.book_list()


class NormalizeBillTest(unittest.TestCase):
    def test_missing_remark_defaults_empty(self):
        from qianji_mcp.client import normalize_bill

        bill = normalize_bill({"id": "1", "bookid": "-1", "money": "4",
                               "time": "1700000000", "type": "20"})
        self.assertEqual(bill["remark"], "")
        self.assertEqual(bill["money"], "4")


if __name__ == "__main__":
    unittest.main()
