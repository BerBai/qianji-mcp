# -*- coding: utf-8 -*-
"""MCP 工具离线测试：桩客户端替换 get_client，不连真实账号。"""
import os
import io
import json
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

    def test_toggle_repeat_task_description_points_to_create_tool(self):
        tool = next(t for t in mcp_server.TOOLS
                    if t["name"] == "qianji_toggle_repeat_task")
        self.assertIn("qianji_create_repeat_task", tool["description"])
        self.assertNotIn("须先在 App 里创建", tool["description"])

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


class McpImportRemovedTest(unittest.TestCase):
    def test_import_tools_are_cli_only(self):
        names = {t["name"] for t in mcp_server.TOOLS}
        removed = {
            "qianji_import_file",
            "qianji_import_template",
            "qianji_import_delete_pack",
            "qianji_import_platforms",
            "qianji_import_packs",
            "qianji_import_pack_bills",
        }
        self.assertTrue(removed.isdisjoint(names))
        self.assertTrue(removed.issubset(mcp_server.CLI_ONLY_TOOLS))
        self.assertTrue(removed.isdisjoint(mcp_server.READ_ONLY_TOOLS))
        self.assertTrue(removed.isdisjoint(mcp_server.DESTRUCTIVE_TOOLS))


class McpCliOnlyTest(unittest.TestCase):
    def test_cli_only_tools_are_disjoint_from_mcp_sets(self):
        self.assertTrue(mcp_server.CLI_ONLY_TOOLS.isdisjoint(mcp_server.CORE_TOOLS))
        self.assertTrue(mcp_server.CLI_ONLY_TOOLS.isdisjoint(mcp_server.READ_ONLY_TOOLS))
        self.assertTrue(mcp_server.CLI_ONLY_TOOLS.isdisjoint(mcp_server.DESTRUCTIVE_TOOLS))
        self.assertTrue({
            "qianji_delete_bill",
            "qianji_finish_loan",
            "qianji_batch_delete_bills",
            "qianji_user_cards",
            "qianji_login_records",
            "qianji_user_profile",
            "qianji_book_members",
            "qianji_book_invite_code",
            "qianji_export_bills_csv",
            "qianji_prepay_installment",
            "qianji_category_icons",
            "qianji_asset_types",
            "qianji_banks",
            "qianji_book_types",
            "qianji_category_delete_check",
            "qianji_asset_delete_check",
        }.issubset(mcp_server.CLI_ONLY_TOOLS))

    def test_cli_only_tools_are_never_listed_or_called(self):
        with mock.patch.dict(os.environ, {
                "QIANJI_MCP_TOOLSET": "full", "QIANJI_MCP_READ_ONLY": "0"}):
            listed = mcp_server.handle({
                "jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        names = {tool["name"] for tool in listed["result"]["tools"]}
        self.assertTrue(names.isdisjoint(mcp_server.CLI_ONLY_TOOLS))
        with mock.patch.dict(os.environ, {
                "QIANJI_MCP_TOOLSET": "full", "QIANJI_MCP_READ_ONLY": "0"}):
            with mock.patch.object(
                    mcp_server, "get_client",
                    side_effect=AssertionError("CLI_ONLY gate must run first")):
                for name in mcp_server.CLI_ONLY_TOOLS:
                    response = mcp_server.handle({
                        "jsonrpc": "2.0", "id": name, "method": "tools/call",
                        "params": {"name": name, "arguments": {}},
                    })
                    self.assertTrue(response["result"]["isError"], name)
                    self.assertIn(
                        "[CLI_ONLY]",
                        response["result"]["content"][0]["text"],
                        name,
                    )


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
            "params": {
                "name": name,
                "arguments": {} if arguments is None else arguments,
            },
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
        self.assertNotIn("qianji_delete_bill", tools)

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
        tools = response["result"]["tools"]
        names = {tool["name"] for tool in tools}
        self.assertEqual(names, {tool["name"] for tool in mcp_server.MCP_TOOLS})
        self.assertEqual(len(tools), len(mcp_server.MCP_TOOLS))
        self.assertTrue(names.isdisjoint(mcp_server.CLI_ONLY_TOOLS))
        for tool in tools:
            self.assertFalse(tool["annotations"]["destructiveHint"])
            self.assertEqual(
                tool["annotations"]["readOnlyHint"],
                tool["name"] in mcp_server.READ_ONLY_TOOLS,
            )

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

    def test_destructive_tool_is_rejected_as_cli_only(self):
        with mock.patch.dict(os.environ, {"QIANJI_MCP_READ_ONLY": "0"}):
            with mock.patch.object(
                    mcp_server, "get_client",
                    side_effect=AssertionError("CLI_ONLY gate must run first")):
                response = self._call("qianji_delete_bill", {"id": "b1"})
        self.assertTrue(response["result"]["isError"])
        self.assertIn("[CLI_ONLY]", self._error_text(response))


class McpValidationTest(unittest.TestCase):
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
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {
                "name": name,
                "arguments": {} if arguments is None else arguments,
            },
        })

    @staticmethod
    def _error_text(response):
        return response["result"]["content"][0]["text"]

    def test_boolean_strings_and_numbers_are_rejected(self):
        with mock.patch.object(
                mcp_server, "get_client",
                side_effect=AssertionError("validation must run first")):
            for value in ("false", 0, 1):
                response = self._call("qianji_books", {"include_hidden": value})
                self.assertTrue(response["result"]["isError"], value)
                self.assertIn("[PARAM]", self._error_text(response))

    def test_integer_and_limit_bounds_are_enforced(self):
        with mock.patch.object(
                mcp_server, "get_client",
                side_effect=AssertionError("validation must run first")):
            for value in ("200", True, 1.5, 0, 5001):
                response = self._call("qianji_bills", {"limit": value})
                self.assertTrue(response["result"]["isError"], value)
                self.assertIn("[PARAM]", self._error_text(response))

    def test_required_and_nested_types_are_enforced(self):
        with mock.patch.object(
                mcp_server, "get_client",
                side_effect=AssertionError("validation must run first")):
            response = self._call("qianji_search_bills", {})
            self.assertIn("keyword", self._error_text(response))
        with mock.patch.dict(os.environ, {"QIANJI_MCP_READ_ONLY": "0"}):
            with mock.patch.object(
                    mcp_server, "get_client",
                    side_effect=AssertionError("validation must run first")):
                response = self._call("qianji_add_bills", {
                    "bills": [{"money": 1, "category": "餐饮"}],
                })
        self.assertTrue(response["result"]["isError"])
        self.assertIn("arguments.bills[0].money", self._error_text(response))

    def test_array_size_is_capped(self):
        bills = [{"money": "1", "category": "餐饮"}] * 1001
        with mock.patch.dict(os.environ, {"QIANJI_MCP_READ_ONLY": "0"}):
            with mock.patch.object(
                    mcp_server, "get_client",
                    side_effect=AssertionError("validation must run first")):
                response = self._call("qianji_add_bills", {"bills": bills})
        self.assertTrue(response["result"]["isError"])
        self.assertIn("最多允许 1000 项", self._error_text(response))

    def test_number_and_string_types_are_strict(self):
        base = {
            "name": "测试卡", "money": "1", "statedate": 5,
            "paydate": "5", "statein": 0,
        }
        with mock.patch.dict(os.environ, {
                "QIANJI_MCP_TOOLSET": "full", "QIANJI_MCP_READ_ONLY": "0"}):
            with mock.patch.object(
                    mcp_server, "get_client",
                    side_effect=AssertionError("validation must run first")):
                for limit in (True, "100"):
                    response = self._call(
                        "qianji_create_credit_asset",
                        dict(base, limit=limit),
                    )
                    self.assertTrue(response["result"]["isError"], limit)
                    self.assertIn("[PARAM]", self._error_text(response))
                response = self._call("qianji_search_bills", {"keyword": 123})
        self.assertTrue(response["result"]["isError"])
        self.assertIn("keyword 必须是字符串", self._error_text(response))

    def test_arguments_must_be_object(self):
        response = self._call("qianji_books", [])
        self.assertTrue(response["result"]["isError"])
        self.assertIn("arguments 必须是对象", self._error_text(response))


class McpProtocolTest(unittest.TestCase):
    def test_handle_rejects_invalid_request_shapes(self):
        for request in ([], None, "ping"):
            response = mcp_server.handle(request)
            self.assertEqual(response["error"]["code"], -32600)
        response = mcp_server.handle({"jsonrpc": "2.0", "id": 1, "method": 1})
        self.assertEqual(response["error"]["code"], -32600)
        response = mcp_server.handle({
            "jsonrpc": "2.0", "id": 1, "method": "ping", "params": []})
        self.assertEqual(response["error"]["code"], -32602)

    def test_tools_call_name_must_be_string(self):
        response = mcp_server.handle({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": 123, "arguments": {}},
        })
        self.assertTrue(response["result"]["isError"])
        self.assertIn("name 必须是字符串", response["result"]["content"][0]["text"])

    def test_main_reports_parse_and_invalid_request_and_continues(self):
        stdin = io.StringIO(
            '{bad json\n'
            '[]\n'
            '{"jsonrpc":"2.0","id":3,"method":"ping"}\n'
        )
        stdout = io.StringIO()
        with mock.patch.object(sys, "stdin", stdin):
            with mock.patch.object(sys, "stdout", stdout):
                mcp_server.main()
        responses = [json.loads(line) for line in stdout.getvalue().splitlines()]
        self.assertEqual(len(responses), 3)
        self.assertEqual(responses[0]["error"]["code"], -32700)
        self.assertEqual(responses[1]["error"]["code"], -32600)
        self.assertEqual(responses[2]["result"], {})

    def test_main_catches_handler_exception(self):
        stdin = io.StringIO('{"jsonrpc":"2.0","id":9,"method":"ping"}\n')
        stdout = io.StringIO()
        with mock.patch.object(sys, "stdin", stdin):
            with mock.patch.object(sys, "stdout", stdout):
                with mock.patch.object(
                        mcp_server, "handle", side_effect=RuntimeError("boom")):
                    mcp_server.main()
        response = json.loads(stdout.getvalue())
        self.assertEqual(response["id"], 9)
        self.assertEqual(response["error"]["code"], -32603)

    def test_main_rejects_oversized_line_and_continues(self):
        oversized = '{"x":"' + ("a" * mcp_server._MAX_REQUEST_BYTES) + '"}\n'
        stdin = io.StringIO(
            oversized + '{"jsonrpc":"2.0","id":2,"method":"ping"}\n')
        stdout = io.StringIO()
        with mock.patch.object(sys, "stdin", stdin):
            with mock.patch.object(sys, "stdout", stdout):
                mcp_server.main()
        responses = [json.loads(line) for line in stdout.getvalue().splitlines()]
        self.assertEqual(len(responses), 2)
        self.assertEqual(responses[0]["error"]["code"], -32600)
        self.assertIn("1 MiB", responses[0]["error"]["message"])
        self.assertEqual(responses[1]["result"], {})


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


class AmbiguousLoanStub:
    def __init__(self):
        self.finished = []

    def list_debts(self):
        return [
            {"id": "cash", "name": "现金"},
            {"id": "L1", "name": "同名借贷"},
            {"id": "L2", "name": "同名借贷"},
            {"id": "L3", "name": "cash"},
        ]

    def finish_loan(self, loan_id):
        self.finished.append(loan_id)
        return {"id": loan_id, "loan_status": "1"}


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

    def test_finish_loan_id_wins_and_name_ambiguity_rejected(self):
        stub = AmbiguousLoanStub()
        with mock.patch.object(mcp_server, "get_client", lambda: stub):
            out = mcp_server.tool_finish_loan({"loan": "cash"})
            self.assertEqual(out["id"], "cash")
            with self.assertRaises(mcp_server.QianjiError) as ctx:
                mcp_server.tool_finish_loan({"loan": "同名借贷"})
        self.assertEqual(ctx.exception.code, "LOAN_AMBIGUOUS")
        self.assertEqual(stub.finished, ["cash"])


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
