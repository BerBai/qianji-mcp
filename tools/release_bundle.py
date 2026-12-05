#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Create and verify a complete, commit-bound release bundle."""

import argparse
import email.parser
import hashlib
import io
import re
import sys
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

MANIFEST_NAME = "BUNDLE.sha256"
COMMIT_NAME = "commit_sha"
ROOT_FILES = {"__init__.py", "CHANGELOG.md", COMMIT_NAME}
DIST_FILES = {"SHA256SUMS"}


class BundleError(RuntimeError):
    """Raised when a release bundle is incomplete or has been altered."""


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _bundle_files(bundle):
    bundle = Path(bundle)
    if not bundle.is_dir() or bundle.is_symlink():
        raise BundleError(f"bundle is not a real directory: {bundle}")
    files = {}
    for path in sorted(bundle.rglob("*")):
        if path.is_symlink():
            raise BundleError(f"symlinks are not allowed in the bundle: {path}")
        if path.is_file():
            files[path.relative_to(bundle).as_posix()] = path
    return files


def _parse_sums(path, base):
    entries = {}
    for line_number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split(None, 1)
        if len(parts) != 2 or not re.fullmatch(r"[0-9a-f]{64}", parts[0]):
            raise BundleError(f"invalid checksum line {line_number} in {path}")
        name = parts[1].strip()
        if name.startswith("*"):
            name = name[1:]
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or "." in relative.parts:
            raise BundleError(f"unsafe bundle path in {path}: {name!r}")
        if name in entries:
            raise BundleError(f"duplicate bundle path in {path}: {name}")
        entries[name] = (parts[0], base / Path(*relative.parts))
    return entries


def _verify_dist_files(bundle):
    dist = Path(bundle) / "dist"
    if not dist.is_dir() or dist.is_symlink():
        raise BundleError("bundle/dist must be a real directory")
    entries = list(dist.iterdir())
    if any(not path.is_file() or path.is_symlink() for path in entries):
        raise BundleError(f"dist may contain only regular files: {[p.name for p in entries]}")
    direct = {path.name: path for path in entries}
    wheels = sorted(name for name in direct if name.endswith(".whl"))
    sdists = sorted(name for name in direct if name.endswith(".tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        raise BundleError(f"dist must contain exactly one wheel and one sdist: {sorted(direct)}")
    expected = set(wheels + sdists + ["SHA256SUMS"])
    if set(direct) != expected:
        raise BundleError(f"dist contains unexpected files: {sorted(set(direct) - expected)}")
    return dist, wheels[0], sdists[0]


def _metadata_version(text):
    message = email.parser.Parser().parsestr(text)
    if message.get("Name", "").lower() != "qianji-mcp":
        raise BundleError(f"unexpected distribution Name: {message.get('Name')!r}")
    version = message.get("Version")
    if not version:
        raise BundleError("distribution metadata has no Version")
    return version


def _verify_metadata(dist, wheel_name, sdist_name, version):
    wheel = dist / wheel_name
    with zipfile.ZipFile(wheel) as archive:
        metadata = [n for n in archive.namelist() if n.endswith(".dist-info/METADATA")]
        if len(metadata) != 1:
            raise BundleError(f"wheel metadata count is not 1: {metadata!r}")
        wheel_version = _metadata_version(archive.read(metadata[0]).decode("utf-8"))

    sdist = dist / sdist_name
    with tarfile.open(sdist, "r:gz") as archive:
        metadata = [
            member
            for member in archive.getmembers()
            if re.fullmatch(r"[^/]+/PKG-INFO", member.name) and member.isfile()
        ]
        if len(metadata) != 1:
            raise BundleError(f"sdist metadata count is not 1: {[m.name for m in metadata]!r}")
        extracted = archive.extractfile(metadata[0])
        if extracted is None:
            raise BundleError("sdist PKG-INFO is not readable")
        sdist_version = _metadata_version(extracted.read().decode("utf-8"))

    if wheel_version != version or sdist_version != version:
        raise BundleError(
            "distribution metadata version mismatch: "
            f"expected={version!r} wheel={wheel_version!r} sdist={sdist_version!r}"
        )


def create(bundle, commit_sha):
    """Create commit_sha and BUNDLE.sha256 around an already built dist tree."""

    bundle = Path(bundle)
    if not bundle.is_dir():
        raise BundleError(f"bundle directory does not exist: {bundle}")
    if not re.fullmatch(r"[0-9a-f]{40}", commit_sha):
        raise BundleError("commit_sha must be a full 40-character hexadecimal SHA")
    _verify_dist_files(bundle)

    commit_path = bundle / COMMIT_NAME
    commit_path.write_text(commit_sha + "\n", encoding="ascii")

    files = _bundle_files(bundle)
    files.pop(MANIFEST_NAME, None)
    (bundle / MANIFEST_NAME).write_text(
        "".join(f"{sha256(files[name])}  {name}\n" for name in sorted(files)),
        encoding="utf-8",
    )
    return bundle / MANIFEST_NAME


def _verify_source_files(bundle, source_root, version):
    source_root = Path(source_root)
    checks = {
        "qianji_mcp/__init__.py": Path(bundle) / "__init__.py",
        "CHANGELOG.md": Path(bundle) / "CHANGELOG.md",
    }
    for source_name, bundle_path in checks.items():
        source_path = source_root / source_name
        if not source_path.is_file():
            raise BundleError(f"checked-out source file is missing: {source_path}")
        if sha256(source_path) != sha256(bundle_path):
            raise BundleError(f"bundle metadata file does not match commit source: {source_name}")

    pyproject = source_root / "pyproject.toml"
    init_text = (source_root / "qianji_mcp/__init__.py").read_text(encoding="utf-8")
    init_matches = re.findall(r'(?m)^[ \t]*__version__\s*=\s*"([^"]+)"$', init_text)
    if init_matches != [version]:
        raise BundleError(f"source __version__ mismatch: expected={version!r} got={init_matches!r}")
    pyproject_text = pyproject.read_text(encoding="utf-8")
    project_matches = re.findall(r'(?ms)^\[project\]\s*$.*?^version\s*=\s*"([^"]+)"', pyproject_text)
    if project_matches != [version]:
        raise BundleError(f"source project.version mismatch: expected={version!r} got={project_matches!r}")


def verify(bundle, expected_commit_sha, version, source_root=None):
    """Verify every file in a bundle, its commit binding, and dist metadata."""

    bundle = Path(bundle)
    files = _bundle_files(bundle)
    manifest_path = bundle / MANIFEST_NAME
    if not manifest_path.is_file():
        raise BundleError(f"missing bundle manifest: {manifest_path}")

    commit_path = bundle / COMMIT_NAME
    if not commit_path.is_file():
        raise BundleError(f"missing commit binding: {commit_path}")
    bound_commit = commit_path.read_text(encoding="ascii").strip()
    if bound_commit != expected_commit_sha:
        raise BundleError(
            f"bundle commit mismatch: expected={expected_commit_sha!r} got={bound_commit!r}"
        )

    manifest = _parse_sums(manifest_path, bundle)
    actual = set(files) - {MANIFEST_NAME}
    if actual != set(manifest):
        raise BundleError(
            f"bundle file set mismatch: unlisted={sorted(actual - set(manifest))} "
            f"missing={sorted(set(manifest) - actual)}"
        )
    for name, (expected, path) in manifest.items():
        if not path.is_file():
            raise BundleError(f"manifest entry is not a file: {name}")
        actual_hash = sha256(path)
        if actual_hash != expected:
            raise BundleError(f"bundle hash mismatch for {name}: {actual_hash} != {expected}")

    dist, wheel_name, sdist_name = _verify_dist_files(bundle)
    dist_sums = _parse_sums(dist / "SHA256SUMS", dist)
    expected_dist_files = {wheel_name, sdist_name}
    if set(dist_sums) != expected_dist_files:
        raise BundleError(f"dist SHA256SUMS file set mismatch: {sorted(dist_sums)}")
    for name, (expected, path) in dist_sums.items():
        if sha256(path) != expected:
            raise BundleError(f"dist SHA256SUMS mismatch for {name}")
    _verify_metadata(dist, wheel_name, sdist_name, version)

    if source_root is not None:
        _verify_source_files(bundle, source_root, version)
    print(
        f"Verified release bundle commit={expected_commit_sha} version={version} "
        f"files={len(manifest)}"
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    create_parser = subparsers.add_parser("create", help="create commit_sha and BUNDLE.sha256")
    create_parser.add_argument("--bundle", required=True)
    create_parser.add_argument("--commit-sha", required=True)
    verify_parser = subparsers.add_parser("verify", help="verify a complete bundle")
    verify_parser.add_argument("--bundle", required=True)
    verify_parser.add_argument("--commit-sha", required=True)
    verify_parser.add_argument("--version", required=True)
    verify_parser.add_argument("--source-root")
    args = parser.parse_args(argv)

    try:
        if args.command == "create":
            print(create(args.bundle, args.commit_sha))
        else:
            verify(args.bundle, args.commit_sha, args.version, args.source_root)
    except (BundleError, OSError, tarfile.TarError, zipfile.BadZipFile) as exc:
        print(f"release bundle error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
