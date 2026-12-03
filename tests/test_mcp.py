# -*- coding: utf-8 -*-
"""MCP 工具离线测试：桩客户端替换 get_client，不连真实账号。"""
import sys
import unittest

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


if __name__ == "__main__":
    unittest.main()
