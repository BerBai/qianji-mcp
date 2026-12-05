#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline checks for release workflow and build-tool version consistency."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import check_build_tools  # noqa: E402


class BuildToolPinTest(unittest.TestCase):
    def test_repository_has_one_exact_source_for_build_tools(self):
        pins = check_build_tools.load_pinned_versions(ROOT / "pyproject.toml")
        self.assertEqual(set(pins), {"build", "twine", "setuptools"})
        self.assertEqual(pins["build"], "1.4.4")
        self.assertEqual(pins["twine"], "6.2.0")
        self.assertEqual(pins["setuptools"], "82.0.1")

        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertNotIn('requires = ["setuptools==', pyproject)
        self.assertNotIn('"setuptools==82.0.1"', pyproject.split("[project.optional-dependencies]", 1)[0])

    def test_check_installed_uses_same_pins(self):
        pins = check_build_tools.load_pinned_versions(ROOT / "pyproject.toml")
        installed = {name: pins[name] for name in check_build_tools.BUILD_TOOLS}
        self.assertEqual(
            check_build_tools.check_installed(
                ROOT / "pyproject.toml", version_lookup=installed.__getitem__
            ),
            pins,
        )

    def test_mismatch_is_an_error(self):
        with self.assertRaises(check_build_tools.BuildToolError) as caught:
            check_build_tools.check_installed(
                ROOT / "pyproject.toml",
                version_lookup=lambda name: "999" if name == "build" else "0",
            )
        self.assertIn("build: expected", str(caught.exception))

    def test_missing_and_duplicate_pins_fail_closed(self):
        template = """\
[project.optional-dependencies]
dev = [
  \"build==1.0\",
  \"twine==2.0\",
  \"setuptools==3.0\",
]
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pyproject.toml"
            path.write_text(template.replace('  "twine==2.0",\n', ""), encoding="utf-8")
            with self.assertRaisesRegex(check_build_tools.BuildToolError, "twine"):
                check_build_tools.load_pinned_versions(path)

            path.write_text(
                template.replace('  "setuptools==3.0",\n', '  "setuptools==3.0",\n  "setuptools==4.0",\n'),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(check_build_tools.BuildToolError, "duplicate"):
                check_build_tools.load_pinned_versions(path)


class WorkflowVersionSourceTest(unittest.TestCase):
    def test_ci_does_not_keep_a_second_expected_version_map(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertNotIn("expected = {", workflow)
        self.assertIn("tools/check_build_tools.py --print-version setuptools", workflow)
        self.assertIn("python tools/check_build_tools.py", workflow)
        self.assertNotRegex(workflow, r'"(?:build|twine|setuptools)==\d')

    def test_release_workflow_runs_only_from_main_for_all_modes(self):
        workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertIn(
            "if: github.ref_type == 'branch' && github.ref_name == 'main'", workflow
        )
        self.assertIn(
            "release workflow 必须从 main 分支触发；恢复模式也必须从 main 运行", workflow
        )

        recovery_block = workflow.split("if recovery:", 1)[1]
        self.assertIn("annotated tag", recovery_block)
        self.assertIn("origin/main 的祖先提交", recovery_block)
        self.assertIn("Published release", workflow)
        self.assertIn("--json isDraft", workflow)


if __name__ == "__main__":
    unittest.main()
