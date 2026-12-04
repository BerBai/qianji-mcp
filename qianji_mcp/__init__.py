# -*- coding: utf-8 -*-
"""钱迹只读 CLI / MCP：纯 Python 标准库，零第三方依赖。"""
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _dist_version

try:
    # 已安装时以发行元数据为准（源头是 pyproject 的 version），不再手写字面量。
    __version__ = _dist_version("qianji-mcp")
except PackageNotFoundError:
    # 未安装（源码直跑 / 离线测试）：回退到与 pyproject 一致的字面量，
    # 由 tests/test_version.py 守护两者同步。
    __version__ = "0.11.1"
