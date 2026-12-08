# -*- coding: utf-8 -*-
"""离线测试：随包 skill 的定位、打印与安装，不访问上游。"""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from qianji_mcp import cli  # noqa: E402


def _run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class SkillCommandTest(unittest.TestCase):
    def test_skill_path_points_to_bundled_file(self):
        code, out, _ = _run(["skill", "path"])
        self.assertEqual(code, 0)
        path = Path(out.strip())
        self.assertTrue(path.is_file())
        self.assertEqual(path, ROOT / "qianji_mcp" / "skills" / "qianji" / "SKILL.md")

    def test_skill_print_outputs_front_matter(self):
        code, out, _ = _run(["skill", "print"])
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("---"))
        self.assertIn("name: qianji", out)
        self.assertIn("metadata:", out)

    def test_skill_install_and_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, _ = _run(["skill", "install", "--target", tmp])
            self.assertEqual(code, 0)
            dest = Path(tmp) / "qianji" / "SKILL.md"
            self.assertTrue(dest.is_file())
            self.assertEqual(dest.read_text(encoding="utf-8"),
                             (ROOT / "qianji_mcp" / "skills" / "qianji" / "SKILL.md")
                             .read_text(encoding="utf-8"))

            # 已存在且未指定 --force 时拒绝覆盖
            code, _, err = _run(["skill", "install", "--target", tmp])
            self.assertNotEqual(code, 0)
            self.assertIn("SKILL_EXISTS", err)

            code, _, _ = _run(["skill", "install", "--target", tmp, "--force"])
            self.assertEqual(code, 0)

    def test_skill_install_respects_codex_home(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ, {"CODEX_HOME": tmp}):
            code, out, _ = _run(["skill", "install"])
            self.assertEqual(code, 0)
            dest = Path(tmp) / "skills" / "qianji" / "SKILL.md"
            self.assertTrue(dest.is_file())

    def test_skill_install_target_overrides_codex_home(self):
        with tempfile.TemporaryDirectory() as home, \
                tempfile.TemporaryDirectory() as target, \
                mock.patch.dict(os.environ, {"CODEX_HOME": home}):
            code, _, _ = _run(["skill", "install", "--target", target])
            self.assertEqual(code, 0)
            self.assertTrue((Path(target) / "qianji" / "SKILL.md").is_file())
            self.assertFalse((Path(home) / "skills").exists())

    def test_skill_ships_with_package(self):
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn("[tool.setuptools.package-data]", pyproject)
        self.assertIn('qianji_mcp = ["skills/**/*.md"]', pyproject)


if __name__ == "__main__":
    unittest.main()
