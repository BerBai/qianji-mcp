# -*- coding: utf-8 -*-
"""写入（新建账单）离线测试：假传输层捕获载荷，不连真实账号。"""
import json
import sys
import unittest
import urllib.parse

sys.path.insert(0, __file__.rsplit("/tests/", 1)[0])
from qianji_mcp.client import QianjiClient, QianjiError  # noqa: E402


def make_client(behavior):
    captured = {}

    def fetcher(url, headers, body_str):
        path = url.replace("https://api.qianjiapp.com", "")
        form = urllib.parse.parse_qs(body_str)
        if path == "/bill/syncall":
            captured["v"] = form["v"][0]
            payload = json.loads(form["v"][0], parse_int=str, parse_float=str)
            bill = payload["bills"]["changelist"][0]
            captured["bill"] = bill
            return json.dumps(behavior["syncall"](bill))
        if path == "/syncv2/pull":
            return json.dumps(behavior["pull"](captured.get("bill")))
        raise AssertionError(f"unexpected path {path}")

    client = QianjiClient(
        session={"uid": "u-test", "utoken": "t", "devid": "d"}, fetcher=fetcher
    )
    return client, captured


def ok_syncall(bill):
    return {"ec": 200, "data": {"sync_result": {"bill": {
        "new_ids": [bill["id"]], "conf_ids": [], "has_failed": 0}}}}


def pull_with(bill):
    def _pull(sent):
        changes = []
        if bill is not None:
            changes = [{
                "id": sent["id"], "bookid": sent["bookid"],
                "cateid": sent["cateid"], "type": int(sent["type"]),
                "money": sent["money"], "time": int(sent["time"]),
                "remark": sent.get("remark", ""),
            }]
        return {"ec": 200, "data": {
            "hasmore": 0, "bookid": "-1", "pageoffset": 0, "pagesign": "",
            "changes": changes, "deletes": [], "categories": [],
            "lasttimes": {"-1": "1"}}}
    return _pull


class CreateBillTest(unittest.TestCase):
    def test_payload_shape_and_numbers(self):
        client, captured = make_client(
            {"syncall": ok_syncall, "pull": pull_with(True)})
        created = client.create_bill("-1", "10", "12.50", 0, "午餐")
        self.assertTrue(created["verified"])
        v = captured["v"]
        # 金额与长 ID 必须是 JSON 数字 token，不能带引号、不能丢精度
        self.assertIn('"money":12.50', v)
        bill = captured["bill"]
        self.assertEqual(bill["money"], "12.50")
        self.assertEqual(len(bill["id"]), 19)
        self.assertEqual(bill["status"], "2")
        self.assertEqual(bill["assetid"], "-1")
        self.assertEqual(bill["userid"], "u-test")
        self.assertEqual(bill["images"], [])

    def test_rejected_when_new_ids_missing(self):
        def bad_syncall(bill):
            return {"ec": 200, "data": {"sync_result": {"bill": {
                "new_ids": [], "conf_ids": [], "has_failed": 0}}}}
        client, _ = make_client({"syncall": bad_syncall, "pull": pull_with(True)})
        with self.assertRaises(QianjiError) as ctx:
            client.create_bill("-1", "10", "1.00", 0)
        self.assertEqual(ctx.exception.code, "WRITE_REJECTED")

    def test_unconfirmed_when_pull_missing(self):
        client, _ = make_client(
            {"syncall": ok_syncall, "pull": pull_with(None)})
        with self.assertRaises(QianjiError) as ctx:
            client.create_bill("-1", "10", "1.00", 0)
        self.assertEqual(ctx.exception.code, "WRITE_UNCONFIRMED")

    def test_money_validation(self):
        client, _ = make_client({"syncall": ok_syncall, "pull": pull_with(True)})
        for bad in ("0", "-1", "1.005", "abc", "1000000000"):
            with self.assertRaises(QianjiError):
                client.create_bill("-1", "10", bad, 0)

    def test_bill_id_format(self):
        bid = QianjiClient.new_bill_id(1700000000000)
        self.assertTrue(bid.startswith("1700000000000"))
        self.assertEqual(len(bid), 19)
        self.assertTrue(100000 <= int(bid[-6:]) < 200000)


if __name__ == "__main__":
    unittest.main()
