#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线测试：qianji_mcp.__version__ 必须与 pyproject.toml 的 version 一致，
防止 __version__ 字面量再次与发行版本漂移。
运行：python3 -m unittest discover -s tests -v"""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import qianji_mcp  # noqa: E402


def _pyproject_version():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "..", "pyproject.toml")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = re.search(r'(?ms)^\[project\]\s*$.*?^version\s*=\s*"([^"]+)"', text)
    assert m, "pyproject.toml 未找到 [project] version"
    return m.group(1)


class VersionSyncTest(unittest.TestCase):
    def test_version_matches_pyproject(self):
        self.assertEqual(qianji_mcp.__version__, _pyproject_version())


if __name__ == "__main__":
    unittest.main()
