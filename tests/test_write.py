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


class FakeServer:
    """模拟钱迹同步语义的最小假服务端：changelist 新增/更新、dellist 删除、pull 回拉。"""

    def __init__(self, bills=()):
        self.store = {str(b["id"]): dict(b) for b in bills}
        self.assets = {}
        self.categories = []

    def __call__(self, url, headers, body_str):
        path = url.replace("https://api.qianjiapp.com", "")
        form = urllib.parse.parse_qs(body_str)
        if path == "/bill/syncall":
            payload = json.loads(form["v"][0], parse_int=str, parse_float=str)
            bills = payload.get("bills", {})
            result = {"new_ids": [], "update_ids": [], "del_ids": [],
                      "conf_ids": [], "has_failed": 0}
            for bill in bills.get("changelist", []):
                bid = str(bill["id"])
                result["update_ids" if bid in self.store else "new_ids"].append(bid)
                self.store[bid] = dict(bill)
            for bid in bills.get("dellist", []):
                self.store.pop(str(bid), None)
                result["del_ids"].append(str(bid))
            return json.dumps({"ec": 200, "data": {"sync_result": {"bill": result}}})
        if path == "/bill/refund2":
            src = self.store[form["did"][0]]
            spec = json.loads(form["v"][0], parse_int=str, parse_float=str)
            rid = str(int(src["id"]) + 7 + len(self.store))
            self.store[rid] = {
                "id": rid, "userid": src["userid"], "bookid": src["bookid"],
                "cateid": src["cateid"], "type": "20", "money": spec["money"],
                "time": spec["time"], "remark": spec.get("remark", ""),
                "status": "1", "assetid": "-1", "fromid": "-1", "targetid": "-1",
                "createtime": spec["time"], "updatetime": spec["time"],
                "platform": "0", "images": [],
                "extra": {"refundsid": src["id"], "flag": 0, "tags": [], "transfee": 0},
            }
            return json.dumps({"ec": 200, "data": {"list": []}})
        if path == "/baoxiao/baoxiao":
            spec = json.loads(form["v"][0], parse_int=str, parse_float=str)
            for sid, alloc in spec.items():
                src = self.store[sid]
                extra = dict(src.get("extra") or {"flag": 0, "tags": [], "transfee": 0})
                extra["bxs"] = {"bx1": {"money": alloc["money"]}}
                src["extra"] = extra
            return json.dumps({"ec": 200, "data": {}})
        if path == "/baoxiao/cancelbaoxiao":
            ids = json.loads(form["v"][0], parse_int=str)
            for sid in ids:
                extra = dict(self.store[str(sid)].get("extra") or {})
                extra.pop("bxs", None)
                self.store[str(sid)]["extra"] = extra
            return json.dumps({"ec": 200, "data": {}})
        if path == "/baoxiao/upgradev2":
            return json.dumps({"ec": 200, "data": {"v": 1}})
        if path == "/currency/listv2":
            return json.dumps({"ec": 200, "data": {"list": [
                {"symbol": "CNY", "name": "人民币", "baseprice": 1},
                {"symbol": "USD", "name": "美元", "baseprice": 6.675567},
                {"symbol": "HKD", "name": "港元", "baseprice": 0.851861},
            ]}})
        if path == "/asset/submit":
            obj = json.loads(form["v"][0], parse_int=str, parse_float=str)
            aid = str(obj.get("id") or "")
            if aid and aid in self.assets:
                stored = self.assets[aid]
                stored.update({k: v for k, v in obj.items() if k != "id"})
            else:
                aid = str(1790000000000 + len(self.assets) + 1)
                stored = dict(obj)
                stored["id"] = aid
                stored["extra"] = {"initmoney": str(obj.get("money"))}
                self.assets[aid] = stored
            return json.dumps({"ec": 200, "data": {"asset": dict(stored)}})
        if path == "/asset/list":
            return json.dumps({"ec": 200, "data": {
                "list": [dict(a) for a in self.assets.values()], "groups": []}})
        if path == "/category/submit":
            cat = {
                "id": str(177000000 + len(self.categories) + 1),
                "name": form["v"][0], "type": form.get("t", ["0"])[0],
                "bookid": form.get("bookid", ["-1"])[0],
                "icon": form.get("icon", [None])[0],
                "parentid": "-1", "level": "1", "sort": "500",
                "userid": "u-test", "editable": "1",
            }
            self.categories.append(cat)
            return json.dumps({"ec": 200, "data": dict(cat)})
        if path == "/category/listv2":
            return json.dumps({"ec": 200, "data": {
                "list": [dict(c) for c in self.categories]}})
        if path == "/asset/listloan":
            return json.dumps({"ec": 200, "data": {"list": []}})
        if path == "/syncv2/pull":
            changes = []
            for b in self.store.values():
                row = dict(b)
                row["type"] = int(row["type"])
                row["time"] = int(row["time"])
                changes.append(row)
            return json.dumps({"ec": 200, "data": {
                "hasmore": 0, "bookid": "-1", "pageoffset": 0, "pagesign": "",
                "changes": changes, "deletes": [], "categories": [],
                "lasttimes": {"-1": "1"}}})
        raise AssertionError(f"unexpected path {path}")


PLAIN_BILL = {
    "id": "1700000000000100001", "userid": "u-test", "bookid": "-1",
    "cateid": "10", "type": "0", "money": "20.00", "time": "1700000000",
    "remark": "原备注", "status": "2", "assetid": "-1", "fromid": "-1",
    "targetid": "-1", "createtime": "1700000000", "updatetime": "1700000000",
    "platform": "0", "images": [],
}


def server_client(bills=()):
    server = FakeServer(bills)
    client = QianjiClient(
        session={"uid": "u-test", "utoken": "t", "devid": "d"}, fetcher=server
    )
    return client, server


class EditDeleteTest(unittest.TestCase):
    def test_delete_bill(self):
        client, server = server_client([PLAIN_BILL])
        out = client.delete_bill(PLAIN_BILL["id"])
        self.assertTrue(out["verified"])
        self.assertEqual(out["money"], "20.00")
        self.assertNotIn(PLAIN_BILL["id"], server.store)

    def test_delete_missing_bill(self):
        client, _ = server_client([])
        with self.assertRaises(QianjiError) as ctx:
            client.delete_bill("123")
        self.assertEqual(ctx.exception.code, "BILL_NOT_FOUND")

    def test_delete_related_bill_refused(self):
        bill = dict(PLAIN_BILL, extra={"rfds": {"1": {}}, "flag": 0, "tags": [], "transfee": 0})
        client, server = server_client([bill])
        with self.assertRaises(QianjiError) as ctx:
            client.delete_bill(bill["id"])
        self.assertEqual(ctx.exception.code, "RELATED_BILL")
        self.assertIn(bill["id"], server.store)

    def test_update_money_and_remark(self):
        client, server = server_client([PLAIN_BILL])
        out = client.update_bill(PLAIN_BILL["id"], money="25.50", remark="新备注")
        self.assertTrue(out["verified"])
        self.assertEqual(server.store[PLAIN_BILL["id"]]["money"], "25.50")
        self.assertEqual(server.store[PLAIN_BILL["id"]]["remark"], "新备注")
        # 未改字段原样保留
        self.assertEqual(server.store[PLAIN_BILL["id"]]["cateid"], "10")

    def test_update_type_requires_category(self):
        client, _ = server_client([PLAIN_BILL])
        with self.assertRaises(QianjiError) as ctx:
            client.update_bill(PLAIN_BILL["id"], bill_type=1)
        self.assertEqual(ctx.exception.code, "PARAM")

    def test_update_asset_bill_refused(self):
        bill = dict(PLAIN_BILL, assetid="777")
        client, _ = server_client([bill])
        with self.assertRaises(QianjiError) as ctx:
            client.update_bill(bill["id"], money="1.00")
        self.assertEqual(ctx.exception.code, "WRITE_SCENARIO")


class RefundReimburseTest(unittest.TestCase):
    def test_refund_partial_and_limit(self):
        client, server = server_client([PLAIN_BILL])
        out = client.create_refund(PLAIN_BILL["id"], "5.00")
        self.assertTrue(out["verified"])
        self.assertEqual(out["type"], 20)
        with self.assertRaises(QianjiError) as ctx:
            client.create_refund(PLAIN_BILL["id"], "15.01")
        self.assertEqual(ctx.exception.code, "REFUND_AMOUNT")
        out2 = client.create_refund(PLAIN_BILL["id"], "15.00")
        self.assertTrue(out2["verified"])

    def test_refund_income_refused(self):
        bill = dict(PLAIN_BILL, type="1")
        client, _ = server_client([bill])
        with self.assertRaises(QianjiError) as ctx:
            client.create_refund(bill["id"], "1.00")
        self.assertEqual(ctx.exception.code, "REFUND_TYPE")

    def test_reimburse_and_cancel(self):
        bill = dict(PLAIN_BILL, type="5")
        client, server = server_client([bill])
        out = client.reimburse(bill["id"], "20.00")
        self.assertTrue(out["verified"])
        with self.assertRaises(QianjiError) as ctx:
            client.reimburse(bill["id"], "1.00")
        self.assertEqual(ctx.exception.code, "REIMBURSE_RELATION")
        out2 = client.cancel_reimburse(bill["id"])
        self.assertTrue(out2["verified"])

    def test_upgrade_reimbursement(self):
        client, _ = server_client([])
        self.assertEqual(client.upgrade_reimbursement(), {"upgraded": True})

    def test_assets_debts_empty_ok(self):
        client, _ = server_client([])
        self.assertEqual(client.list_assets(), [])
        self.assertEqual(client.list_debts(), [])


class SubmitCreateTest(unittest.TestCase):
    def test_create_asset_verified(self):
        client, server = server_client([])
        out = client.submit_asset(name="现金钱包", money="100")
        self.assertTrue(out["verified"])
        self.assertEqual(out["name"], "现金钱包")
        self.assertEqual(out["money"], "100")
        self.assertEqual(len(server.assets), 1)

    def test_edit_asset_money(self):
        client, _ = server_client([])
        created = client.submit_asset(name="卡", money="10")
        updated = client.submit_asset(asset_id=created["id"], money="250.5")
        self.assertTrue(updated["verified"])
        self.assertEqual(updated["money"], "250.5")
        self.assertEqual(updated["name"], "卡")

    def test_asset_negative_money_refused(self):
        client, _ = server_client([])
        with self.assertRaises(QianjiError):
            client.submit_asset(name="坏资产", money="-5")

    def test_create_category(self):
        client, _ = server_client([])
        out = client.create_category("探针分类", cate_type=0)
        self.assertTrue(out["verified"])
        self.assertEqual(out["type"], "0")
        inc = client.create_category("工资外", cate_type=1)
        self.assertEqual(inc["type"], "1")

    def test_resolve_category_falls_back_to_listv2(self):
        # 同步拉取的分类快照为空时，仍能从全量目录解析到刚建的分类
        client, _ = server_client([])
        created = client.create_category("目录分类", cate_type=0)
        found = client.resolve_category("-1", "目录分类", 0)
        self.assertEqual(str(found["id"]), str(created["id"]))


class CurrencyBatchTest(unittest.TestCase):
    def test_base_currency(self):
        client, _ = server_client([])
        self.assertEqual(client.base_currency(), "CNY")

    def test_currency_conversion(self):
        client, server = server_client([])
        out = client.create_bill(bookid="-1", cateid="10", money="100",
                                 currency="USD")
        self.assertTrue(out["verified"])
        self.assertEqual(out["money"], "667.56")
        self.assertEqual(out["currency"], "USD")
        self.assertEqual(out["source_money"], "100")
        stored = server.store[out["id"]]
        self.assertEqual(str(stored["extra"]["curr"]["sv"]), "100")
        self.assertEqual(str(stored["extra"]["curr"]["bv"]), "667.56")

    def test_currency_base_money_override(self):
        client, _ = server_client([])
        out = client.create_bill(bookid="-1", cateid="10", money="100",
                                 currency="USD", base_money="660")
        self.assertEqual(out["money"], "660")

    def test_batch_create(self):
        client, server = server_client([])
        created = client.create_bills([
            {"bookid": "-1", "cateid": "10", "money": "12.50"},
            {"bookid": "-1", "cateid": "10", "money": "100", "currency": "HKD"},
        ])
        self.assertEqual(len(created), 2)
        self.assertTrue(all(b["verified"] for b in created))
        self.assertEqual(created[1]["money"], "85.19")
        self.assertEqual(len(server.store), 2)


if __name__ == "__main__":
    unittest.main()
