#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline checks for release workflow and build-tool version consistency."""

import io
import sys
import tarfile
import tempfile
import unittest
from unittest import mock
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import check_build_tools, release_bundle  # noqa: E402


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

    def test_python39_bootstrap_fallback_does_not_require_tomli(self):
        with mock.patch.object(check_build_tools, "tomllib", None):
            pins = check_build_tools.load_pinned_versions(ROOT / "pyproject.toml")
        self.assertEqual(pins["setuptools"], "82.0.1")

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


class ReleaseBundleTest(unittest.TestCase):
    version = "1.2.3"
    commit = "a" * 40

    def _make_bundle(self, root):
        bundle = root / "bundle"
        dist = bundle / "dist"
        dist.mkdir(parents=True)
        wheel = dist / "qianji_mcp-1.2.3-py3-none-any.whl"
        with zipfile.ZipFile(wheel, "w") as archive:
            archive.writestr(
                "qianji_mcp-1.2.3.dist-info/METADATA",
                "Name: qianji-mcp\nVersion: 1.2.3\n",
            )
        sdist = dist / "qianji_mcp-1.2.3.tar.gz"
        payload = b"Name: qianji-mcp\nVersion: 1.2.3\n"
        with tarfile.open(sdist, "w:gz") as archive:
            info = tarfile.TarInfo("qianji_mcp-1.2.3/PKG-INFO")
            info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload))
        (dist / "SHA256SUMS").write_text(
            f"{release_bundle.sha256(wheel)}  {wheel.name}\n"
            f"{release_bundle.sha256(sdist)}  {sdist.name}\n",
            encoding="utf-8",
        )

        source = root / "source"
        (source / "qianji_mcp").mkdir(parents=True)
        init_text = '__version__ = "1.2.3"\n'
        changelog = "## [1.2.3]\n\n- fixture\n"
        (source / "qianji_mcp/__init__.py").write_text(init_text, encoding="utf-8")
        (source / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
        (source / "pyproject.toml").write_text(
            '[project]\nname = "qianji-mcp"\nversion = "1.2.3"\n', encoding="utf-8"
        )
        (bundle / "__init__.py").write_text(init_text, encoding="utf-8")
        (bundle / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
        release_bundle.create(bundle, self.commit)
        return bundle, source

    def test_complete_bundle_verifies_against_commit_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle, source = self._make_bundle(Path(tmp))
            release_bundle.verify(bundle, self.commit, self.version, source)
            manifest = (bundle / "BUNDLE.sha256").read_text(encoding="utf-8")
            self.assertIn("commit_sha", manifest)
            self.assertIn("__init__.py", manifest)
            self.assertIn("CHANGELOG.md", manifest)
            self.assertIn("dist/SHA256SUMS", manifest)
            self.assertIn(".whl", manifest)
            self.assertIn(".tar.gz", manifest)

    def test_dist_directories_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle, source = self._make_bundle(root)
            (bundle / "dist" / "nested").mkdir()
            with self.assertRaisesRegex(release_bundle.BundleError, "regular files"):
                release_bundle.verify(bundle, self.commit, self.version, source)

    def test_tampering_and_extra_files_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle, source = self._make_bundle(Path(tmp))
            (bundle / "CHANGELOG.md").write_text("tampered\n", encoding="utf-8")
            with self.assertRaisesRegex(release_bundle.BundleError, "hash mismatch"):
                release_bundle.verify(bundle, self.commit, self.version, source)

            (bundle / "CHANGELOG.md").write_text(
                "## [1.2.3]\n\n- fixture\n", encoding="utf-8"
            )
            release_bundle.create(bundle, self.commit)
            (bundle / "extra.txt").write_text("unexpected", encoding="utf-8")
            with self.assertRaisesRegex(release_bundle.BundleError, "file set mismatch"):
                release_bundle.verify(bundle, self.commit, self.version, source)

    def test_commit_binding_and_source_metadata_are_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle, source = self._make_bundle(Path(tmp))
            with self.assertRaisesRegex(release_bundle.BundleError, "commit mismatch"):
                release_bundle.verify(bundle, "b" * 40, self.version, source)

            (source / "CHANGELOG.md").write_text("different\n", encoding="utf-8")
            with self.assertRaisesRegex(release_bundle.BundleError, "commit source"):
                release_bundle.verify(bundle, self.commit, self.version, source)


class WorkflowVersionSourceTest(unittest.TestCase):
    def test_ci_does_not_keep_a_second_expected_version_map(self):
        workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertNotIn("expected = {", workflow)
        self.assertIn("tools/check_build_tools.py --print-version setuptools", workflow)
        self.assertIn("python tools/check_build_tools.py", workflow)
        self.assertNotRegex(workflow, r'"(?:build|twine|setuptools)==\d')

    def test_release_uses_complete_commit_bound_bundle_manifest(self):
        workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertNotIn("expected = {", workflow)
        self.assertIn("tools/check_build_tools.py", workflow)
        self.assertIn(
            'check_build_tools.py --pyproject "$GITHUB_WORKSPACE/pyproject.toml"',
            workflow,
        )
        self.assertIn("release_bundle.py create", workflow)
        self.assertIn("release_bundle.py verify", workflow)
        self.assertIn("--source-root .", workflow)
        self.assertIn("commit_sha", workflow)
        self.assertIn("BUNDLE.sha256", (ROOT / "tools/release_bundle.py").read_text(encoding="utf-8"))
        self.assertNotIn("cp release-artifacts/__init__.py qianji_mcp/__init__.py", workflow)
        self.assertNotIn("cp release-artifacts/CHANGELOG.md CHANGELOG.md", workflow)

    def test_security_docs_describe_applied_controls_and_remaining_gap(self):
        contributing = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        security = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for text in (contributing, security, readme):
            self.assertIn("immutable releases", text.lower())
            self.assertIn("hash", text.lower())
        self.assertIn("sha_pinning_required", contributing)
        self.assertIn("single source", contributing)
        self.assertNotIn("sha_pinning_required` 尚未强制", readme)
        self.assertIn("BUNDLE.sha256", security)

    def test_release_verification_and_write_jobs_are_separated(self):
        workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        verify = workflow.split("  verify:\n", 1)[1].split("  publish:\n", 1)[0]
        publish = workflow.split("  publish:\n", 1)[1]
        self.assertIn("permissions:\n      contents: read", verify)
        self.assertIn("permissions:\n      contents: write", publish)
        self.assertIn("environment: release", publish)
        self.assertNotIn("environment: release", verify)
        self.assertIn("persist-credentials: false", verify)
        self.assertIn("persist-credentials: false", publish)
        self.assertNotIn("    env:\n      GH_TOKEN:", publish)
        self.assertEqual(publish.count("GH_TOKEN:"), 4)
        for step in (
            "Create and push annotated tag",
            "Create draft release or verify existing draft",
            "Upload or verify release assets by SHA256",
            "Publish draft release",
        ):
            step_block = publish.split(f"      - name: {step}\n", 1)[1]
            next_step = step_block.find("      - name: ", 1)
            if next_step >= 0:
                step_block = step_block[:next_step]
            self.assertIn("GH_TOKEN:", step_block)

    def test_release_workflow_runs_only_from_dev_for_all_modes(self):
        workflow = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertIn(
            "if: github.ref_type == 'branch' && github.ref_name == 'dev'", workflow
        )
        self.assertIn(
            "release workflow 必须从 dev 分支触发；恢复模式也必须从 dev 运行", workflow
        )

        recovery_block = workflow.split("if recovery:", 1)[1]
        self.assertIn("annotated tag", recovery_block)
        self.assertIn("origin/dev 的祖先提交", recovery_block)
        self.assertIn("Published release", workflow)
        self.assertIn("--json isDraft", workflow)


if __name__ == "__main__":
    unittest.main()
