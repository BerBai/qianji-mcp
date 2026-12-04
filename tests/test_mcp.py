# -*- coding: utf-8 -*-
"""MCP 工具离线测试：桩客户端替换 get_client，不连真实账号。"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, __file__.rsplit("/tests/", 1)[0])
from qianji_mcp import mcp_server  # noqa: E402

TS_NOV = 1793462400  # 2026-11-01 00:00 +08 附近


class SubcatStubClient:
    """sync 只回父分类，全量目录里才有子分类「早餐」，一笔账挂在它下面。"""

    def sync_pull_all(self, bookid="-1"):
        bills = [
            {"id": "9", "bookid": "-1", "cateid": "12", "type": 0,
             "money": "8.00", "time": TS_NOV, "desc": "豆浆"},
        ]
        cats = [
            {"id": "10", "bookid": "-1", "parentid": "-1", "name": "餐饮",
             "type": 0, "level": 1},
        ]
        return {"bills": bills, "categories": cats, "deletes": [], "cursors": {}}

    def list_categories(self, bookid="-1"):
        cats = [
            {"id": "10", "bookid": "-1", "parentid": "-1", "name": "餐饮",
             "type": 0, "level": 1},
            {"id": "12", "bookid": "-1", "parentid": "10", "name": "早餐",
             "type": 0, "level": 2},
        ]
        if bookid is None:
            return cats
        return [c for c in cats if str(c["bookid"]) in (str(bookid), "-1")]

    def create_category(self, name, cate_type=0, bookid="-1", icon=None,
                        parent_id=None):
        return {"id": "99", "name": name, "type": cate_type, "bookid": bookid,
                "parentid": str(parent_id) if parent_id else "-1",
                "level": 2 if parent_id else 1, "verified": True}

    def create_categories(self, names, cate_type=0, bookid="-1",
                          parent_id=None):
        return [self.create_category(n, cate_type=cate_type, bookid=bookid,
                                     parent_id=parent_id) for n in names]


class McpCategoryTest(unittest.TestCase):
    def setUp(self):
        self._orig = mcp_server.get_client
        mcp_server.get_client = lambda: SubcatStubClient()

    def tearDown(self):
        mcp_server.get_client = self._orig

    def test_tool_categories_includes_subcategory(self):
        out = mcp_server.tool_categories({})
        self.assertEqual(out["count"], 2)
        sub = next(c for c in out["list"] if c["name"] == "早餐")
        self.assertEqual(sub["level"], 2)
        self.assertEqual(sub["parentid"], "10")
        names = [c["name"] for c in out["list"]]
        self.assertEqual(names, ["餐饮", "早餐"])  # 树序

    def test_tool_bills_resolves_subcategory_name(self):
        out = mcp_server.tool_bills({})
        self.assertEqual(out["total"], 1)
        self.assertEqual(out["list"][0]["category_name"], "早餐")

    def test_tool_stats_groups_subcategory_under_parent(self):
        out = mcp_server.tool_stats({})
        by_cat = {c["name"]: c for c in out["by_category"]}
        self.assertIn("餐饮", by_cat)
        self.assertEqual(by_cat["餐饮"]["expense"], "8.00")

    def test_tool_create_category_carries_sync_note(self):
        out = mcp_server.tool_create_category({"name": "下午茶"})
        self.assertEqual(out["category"]["name"], "下午茶")
        self.assertIn("30 分钟", out["note"])
        self.assertIn("分类管理页下拉刷新", out["note"])

    def test_tool_create_categories_carries_sync_note(self):
        out = mcp_server.tool_create_categories({"names": ["下午茶", "夜宵"]})
        self.assertEqual(len(out["categories"]), 2)
        self.assertIn("30 分钟", out["note"])


class ImportStubClient:
    def __init__(self):
        self.last_pt = None

    def import_template_file(self, csv_text, bookid="-1", assetid="-1",
                             filename="import.csv", pt=77):
        self.last_pt = pt
        return {"pack_id": "p1", "bill_ids": ["b1"], "verified": True,
                "format": "official13", "pt": 77, "platform": "模板导入"}

    def download_import_template(self):
        return {"csv_text": "时间,分类,二级分类\n", "source": "builtin",
                "url": "https://res.qianjiapp.com/Qianji_MuBan_V10.csv",
                "columns": ["时间", "分类", "二级分类"]}


class RepeatStubClient:
    def __init__(self):
        self.last_create = None

    def resolve_category(self, bookid, category, bill_type):
        return {"id": "10", "name": "餐饮", "type": bill_type}

    def create_repeat_task(self, **kwargs):
        self.last_create = kwargs
        return {"id": "rt9", "verified": True}


class McpRepeatCreateTest(unittest.TestCase):
    def setUp(self):
        self.stub = RepeatStubClient()
        self._orig = mcp_server.get_client
        mcp_server.get_client = lambda: self.stub

    def tearDown(self):
        mcp_server.get_client = self._orig

    def test_create_repeat_task_registered(self):
        tool = next(t for t in mcp_server.TOOLS
                    if t["name"] == "qianji_create_repeat_task")
        self.assertEqual(
            set(tool["inputSchema"]["required"]),
            {"money", "category", "repeat_type", "repeat_values",
             "start_date"})

    def test_create_repeat_task_handler_passes_args(self):
        out = mcp_server.tool_create_repeat_task({
            "money": "9.99", "category": "餐饮", "repeat_type": "week",
            "repeat_values": [1, 3], "start_date": "2027-01-01",
            "remark": "健身房"})
        self.assertEqual(out["id"], "rt9")
        self.assertEqual(out["category_name"], "餐饮")
        kw = self.stub.last_create
        self.assertEqual(kw["cateid"], "10")
        self.assertEqual(kw["repeat_values"], [1, 3])
        self.assertEqual(kw["start_date"], "2027-01-01")
        self.assertEqual(kw["bill_type"], 0)

    def test_create_repeat_task_missing_args(self):
        with self.assertRaises(Exception):
            mcp_server.tool_create_repeat_task({"money": "1.00"})


class V0110StubClient:
    """v0.11.0 新写工具（存钱创建/分期创建/预算写入）的桩客户端。"""

    def __init__(self):
        self.calls = {}

    def book_list(self, include_hidden=False):
        return [{"bookid": "-1", "name": "主账本"}]

    def resolve_category(self, bookid, category, bill_type):
        return {"id": "10", "name": "餐饮", "type": bill_type}

    def create_saving_plan(self, name, **kwargs):
        self.calls["saving"] = (name, kwargs)
        return {"id": "sp9", "name": name, "verified": True}

    def create_installment(self, **kwargs):
        self.calls["installment"] = kwargs
        return {"id": "in9", "verified": True, "bill_ids": ["b9"],
                "listed": False}

    def budget_set(self, **kwargs):
        self.calls["budget_set"] = kwargs
        return {"budgetid": "b9", "verified": True}

    def budget_delete(self, **kwargs):
        self.calls["budget_delete"] = kwargs
        return {"deleted": True, "verified": True}


class McpV0110WriteTest(unittest.TestCase):
    def setUp(self):
        self.stub = V0110StubClient()
        self._orig = mcp_server.get_client
        mcp_server.get_client = lambda: self.stub

    def tearDown(self):
        mcp_server.get_client = self._orig

    def test_new_tools_registered(self):
        by_name = {t["name"]: t for t in mcp_server.TOOLS}
        self.assertEqual(
            set(by_name["qianji_create_saving_plan"]
                ["inputSchema"]["required"]), {"name"})
        self.assertEqual(
            set(by_name["qianji_create_installment"]
                ["inputSchema"]["required"]),
            {"asset_id", "money", "category", "count", "start_date"})
        self.assertEqual(
            set(by_name["qianji_budget_set"]["inputSchema"]["required"]),
            {"money"})
        self.assertIn("qianji_budget_delete", by_name)

    def test_create_saving_plan_handler(self):
        out = mcp_server.tool_create_saving_plan(
            {"name": "旅行基金", "total": "3000"})
        self.assertEqual(out["id"], "sp9")
        name, kw = self.stub.calls["saving"]
        self.assertEqual(name, "旅行基金")
        self.assertEqual(kw["mode"], "custom")
        self.assertEqual(kw["total"], "3000")
        with self.assertRaises(Exception):
            mcp_server.tool_create_saving_plan({})

    def test_create_installment_handler_resolves_category(self):
        out = mcp_server.tool_create_installment({
            "asset_id": "1711", "money": "1200", "category": "餐饮",
            "count": 12, "start_date": "2027-01-01"})
        self.assertEqual(out["id"], "in9")
        self.assertEqual(out["category_name"], "餐饮")
        kw = self.stub.calls["installment"]
        self.assertEqual(kw["cateid"], "10")
        self.assertEqual(kw["total_count"], 12)
        self.assertIsInstance(kw["start_time"], int)
        with self.assertRaises(Exception):
            mcp_server.tool_create_installment({"asset_id": "1711"})

    def test_budget_set_delete_handlers(self):
        out = mcp_server.tool_budget_set(
            {"money": "500", "cateid": "10", "kind": "month",
             "year": 2027, "month": 1})
        self.assertEqual(out["budgetid"], "b9")
        self.assertEqual(self.stub.calls["budget_set"]["cateid"], "10")
        out = mcp_server.tool_budget_delete(
            {"kind": "month", "year": 2027, "month": 1})
        self.assertTrue(out["deleted"])
        self.assertIsNone(self.stub.calls["budget_delete"]["cateid"])
        with self.assertRaises(Exception):
            mcp_server.tool_budget_set({})


class McpImportUpgradeTest(unittest.TestCase):
    def setUp(self):
        self.stub = ImportStubClient()
        self._orig = mcp_server.get_client
        mcp_server.get_client = lambda: self.stub

    def tearDown(self):
        mcp_server.get_client = self._orig

    def test_import_template_tool_registered_and_works(self):
        names = [t["name"] for t in mcp_server.TOOLS]
        self.assertIn("qianji_import_template", names)
        out = mcp_server.tool_import_template({})
        self.assertEqual(out["source"], "builtin")
        self.assertIn("时间", out["csv_text"])

    def test_import_file_passes_platform_name_through(self):
        # pt 传平台名（字符串）时不能被 int() 强转打死，应原样交给 client 解析
        mcp_server.tool_import_file({"csv_text": "x", "pt": "模板导入"})
        self.assertEqual(self.stub.last_pt, "模板导入")
        mcp_server.tool_import_file({"csv_text": "x", "pt": 66})
        self.assertEqual(self.stub.last_pt, 66)

    def test_import_file_schema_allows_string_pt(self):
        tool = next(t for t in mcp_server.TOOLS if t["name"] == "qianji_import_file")
        self.assertEqual(tool["inputSchema"]["properties"]["pt"]["type"],
                         ["integer", "string"])

    def test_delete_pack_description_warns(self):
        tool = next(t for t in mcp_server.TOOLS
                    if t["name"] == "qianji_import_delete_pack")
        self.assertIn("连带删除", tool["description"])
        self.assertIn("不可恢复", tool["description"])


class McpAccessControlTest(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {}, clear=False)
        self.env.start()
        os.environ.pop("QIANJI_MCP_READ_ONLY", None)
        os.environ.pop("QIANJI_MCP_TOOLSET", None)

    def tearDown(self):
        self.env.stop()

    @staticmethod
    def _call(name, arguments=None):
        return mcp_server.handle({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        })

    @staticmethod
    def _error_text(response):
        return response["result"]["content"][0]["text"]

    def test_default_is_core_read_only(self):
        response = mcp_server.handle({
            "jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        tools = response["result"]["tools"]
        names = {tool["name"] for tool in tools}
        self.assertEqual(names, mcp_server.CORE_TOOLS & mcp_server.READ_ONLY_TOOLS)
        self.assertIn("qianji_bills", names)
        self.assertNotIn("qianji_add_bill", names)
        self.assertNotIn("qianji_user_cards", names)
        for tool in tools:
            self.assertTrue(tool["annotations"]["readOnlyHint"])
            self.assertFalse(tool["annotations"]["destructiveHint"])

    def test_core_write_tools_visible_when_enabled(self):
        with mock.patch.dict(os.environ, {"QIANJI_MCP_READ_ONLY": "0"}):
            response = mcp_server.handle({
                "jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        tools = {tool["name"]: tool for tool in response["result"]["tools"]}
        self.assertEqual(set(tools), mcp_server.CORE_TOOLS)
        self.assertIn("qianji_add_bill", tools)
        self.assertFalse(tools["qianji_add_bill"]["annotations"]["readOnlyHint"])
        self.assertFalse(tools["qianji_add_bill"]["annotations"]["destructiveHint"])
        self.assertTrue(tools["qianji_delete_bill"]["annotations"]["destructiveHint"])
        self.assertIn(
            "confirm",
            tools["qianji_delete_bill"]["inputSchema"]["properties"],
        )

    def test_full_toolset_read_only(self):
        with mock.patch.dict(os.environ, {"QIANJI_MCP_TOOLSET": "full"}):
            response = mcp_server.handle({
                "jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        names = {tool["name"] for tool in response["result"]["tools"]}
        self.assertEqual(names, mcp_server.READ_ONLY_TOOLS)

    def test_full_toolset_write_visible(self):
        with mock.patch.dict(os.environ, {
                "QIANJI_MCP_TOOLSET": "full", "QIANJI_MCP_READ_ONLY": "0"}):
            response = mcp_server.handle({
                "jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        names = {tool["name"] for tool in response["result"]["tools"]}
        self.assertEqual(names, {tool["name"] for tool in mcp_server.TOOLS})

    def test_non_core_tool_rejected_by_toolset(self):
        with mock.patch.dict(os.environ, {"QIANJI_MCP_READ_ONLY": "0"}):
            with mock.patch.object(
                    mcp_server, "get_client",
                    side_effect=AssertionError("toolset gate must run first")):
                response = self._call("qianji_create_asset", {"name": "测试"})
        self.assertTrue(response["result"]["isError"])
        self.assertIn("[TOOLSET]", self._error_text(response))

    def test_write_tool_rejected_in_read_only_mode(self):
        with mock.patch.object(
                mcp_server, "get_client",
                side_effect=AssertionError("read-only gate must run first")):
            response = self._call("qianji_add_bill", {
                "money": "1.00", "category": "餐饮"})
        self.assertTrue(response["result"]["isError"])
        self.assertIn("[READ_ONLY]", self._error_text(response))

    def test_destructive_tool_requires_confirm(self):
        with mock.patch.dict(os.environ, {"QIANJI_MCP_READ_ONLY": "0"}):
            with mock.patch.object(
                    mcp_server, "get_client",
                    side_effect=AssertionError("confirm gate must run first")):
                response = self._call("qianji_delete_bill", {"id": "b1"})
        self.assertTrue(response["result"]["isError"])
        self.assertIn("[CONFIRM_REQUIRED]", self._error_text(response))

    def test_destructive_tool_runs_with_confirm(self):
        class Stub:
            def delete_bill(self, bill_id):
                return {"id": bill_id, "deleted": True}

        with mock.patch.dict(os.environ, {"QIANJI_MCP_READ_ONLY": "0"}):
            with mock.patch.object(mcp_server, "get_client", lambda: Stub()):
                response = self._call(
                    "qianji_delete_bill", {"id": "b1", "confirm": True})
        self.assertFalse(response["result"]["isError"])
        self.assertIn('"deleted": true', self._error_text(response))


class AmbiguousBookAssetStub:
    def book_list(self, include_hidden=False):
        return [
            {"bookid": "b1", "name": "同名账本"},
            {"bookid": "b2", "name": "同名账本"},
            {"bookid": "42", "name": "另一个账本"},
            {"bookid": "99", "name": "42"},
        ]

    def list_assets(self, include_hidden=False):
        return [
            {"id": "a1", "name": "同名资产"},
            {"id": "a2", "name": "同名资产"},
            {"id": "42", "name": "另一个资产"},
            {"id": "99", "name": "42"},
        ]


class DuplicateDebtStub:
    def list_assets(self, include_hidden=False):
        return []

    def list_debts(self):
        return [
            {"id": "d1", "name": "同名借贷"},
            {"id": "d2", "name": "同名借贷"},
        ]

    def delete_asset(self, asset_id):
        raise AssertionError("ambiguous debt must not be deleted")


class McpTargetResolutionTest(unittest.TestCase):
    def test_book_name_ambiguity_rejected_and_id_wins(self):
        client = AmbiguousBookAssetStub()
        self.assertEqual(mcp_server._resolve_book_id(client, "42"), "42")
        with self.assertRaises(mcp_server.QianjiError) as ctx:
            mcp_server._resolve_book_id(client, "同名账本")
        self.assertEqual(ctx.exception.code, "BOOK_AMBIGUOUS")

    def test_asset_name_ambiguity_rejected_and_id_wins(self):
        client = AmbiguousBookAssetStub()
        self.assertEqual(mcp_server._asset_by_ref(client, "42")["id"], "42")
        with self.assertRaises(mcp_server.QianjiError) as ctx:
            mcp_server._asset_by_ref(client, "同名资产")
        self.assertEqual(ctx.exception.code, "ASSET_AMBIGUOUS")

    def test_delete_asset_debt_fallback_rejects_ambiguity(self):
        with mock.patch.object(
                mcp_server, "get_client", lambda: DuplicateDebtStub()):
            with self.assertRaises(mcp_server.QianjiError) as ctx:
                mcp_server.tool_delete_asset({"asset": "同名借贷"})
        self.assertEqual(ctx.exception.code, "ASSET_AMBIGUOUS")


class CardSensitiveStub:
    def __init__(self):
        self.calls = []

    def list_user_cards(self, include_sensitive=False):
        self.calls.append(("list", include_sensitive))
        return [{"id": "c1", "cardno": "**** 1234"}]

    def create_user_card(self, cardno, card_type=0, bank="", owner="",
                         remark="", include_sensitive=False):
        self.calls.append(("create", include_sensitive))
        return {"id": "c1", "cardno": cardno}

    def update_user_card(self, card_id, cardno=None, card_type=None,
                         bank=None, owner=None, remark=None,
                         include_sensitive=False):
        self.calls.append(("update", include_sensitive))
        return {"id": card_id, "cardno": cardno or "**** 1234"}


class McpCardSensitiveTest(unittest.TestCase):
    def setUp(self):
        self.stub = CardSensitiveStub()
        self._orig = mcp_server.get_client
        mcp_server.get_client = lambda: self.stub

    def tearDown(self):
        mcp_server.get_client = self._orig

    def test_include_sensitive_passed_to_all_card_methods(self):
        mcp_server.tool_user_cards({"include_sensitive": True})
        mcp_server.tool_create_user_card({
            "cardno": "6222000011112222", "include_sensitive": True})
        mcp_server.tool_update_user_card({
            "id": "c1", "remark": "测试", "include_sensitive": True})
        self.assertEqual(self.stub.calls, [
            ("list", True),
            ("create", True),
            ("update", True),
        ])

    def test_include_sensitive_defaults_to_false_and_schema_exposes_it(self):
        mcp_server.tool_user_cards({})
        self.assertEqual(self.stub.calls, [("list", False)])
        for name in ("qianji_user_cards", "qianji_create_user_card",
                     "qianji_update_user_card"):
            tool = next(t for t in mcp_server.TOOLS if t["name"] == name)
            self.assertIn(
                "include_sensitive",
                tool["inputSchema"]["properties"],
            )


if __name__ == "__main__":
    unittest.main()
