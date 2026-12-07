#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate installed build tools against the single source in pyproject.toml.

The exact pins live only in ``[project.optional-dependencies].dev``. CI and
release workflows call this script instead of keeping a second expected-version
map that can drift after a Dependabot update.
"""

import argparse
import ast
import re
import sys
from importlib import metadata
from pathlib import Path

try:  # Python 3.11+
    import tomllib
except ImportError:  # Python 3.9/3.10: fallback parser below
    tomllib = None


BUILD_TOOLS = ("build", "twine", "setuptools")
_REQUIREMENT = re.compile(
    r"^\s*(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)"
    r"(?:\[[^\]]+\])?\s*==\s*(?P<version>[^;\s]+)\s*(?:;\s*.+)?$"
)


class BuildToolError(RuntimeError):
    """Raised when build-tool pins or installed versions are invalid."""


def _normalize(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def _fallback_dev_requirements(path):
    """Parse the simple dev string-list used by this repository without TOML deps."""

    text = path.read_text(encoding="utf-8")
    section = re.search(
        r"(?ms)^\[project\.optional-dependencies\]\s*$\n(.*?)(?=^\[|\Z)",
        text,
    )
    if section is None:
        raise BuildToolError(f"cannot find [project.optional-dependencies] in {path}")
    dev = re.search(r"(?ms)^dev\s*=\s*\[(.*?)\]", section.group(1))
    if dev is None:
        raise BuildToolError(f"cannot find dev dependency list in {path}")
    requirements = []
    for raw_line in dev.group(1).splitlines():
        line = raw_line.split("#", 1)[0].strip().rstrip(",").strip()
        if not line:
            continue
        try:
            value = ast.literal_eval(line)
        except (SyntaxError, ValueError) as exc:
            raise BuildToolError(f"invalid dev dependency line in {path}: {raw_line!r}") from exc
        if not isinstance(value, str):
            raise BuildToolError(f"dev dependency must be a string in {path}: {raw_line!r}")
        requirements.append(value)
    return requirements


def load_pinned_versions(pyproject_path):
    """Return the exact build-tool pins from the dev dependency group."""

    path = Path(pyproject_path)
    try:
        if tomllib is None:
            requirements = _fallback_dev_requirements(path)
        else:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
            requirements = data["project"]["optional-dependencies"]["dev"]
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise BuildToolError(f"cannot read dev dependencies from {path}: {exc}") from exc

    wanted = {_normalize(name) for name in BUILD_TOOLS}
    pins = {}
    for requirement in requirements:
        match = _REQUIREMENT.fullmatch(str(requirement))
        if match is None:
            continue
        name = _normalize(match.group("name"))
        if name not in wanted:
            continue
        version = match.group("version")
        if name in pins:
            raise BuildToolError(f"duplicate build-tool pin for {name}")
        if not version or "*" in version:
            raise BuildToolError(f"{name} must use one exact version, got {requirement!r}")
        pins[name] = version

    missing = sorted(wanted - set(pins))
    if missing:
        raise BuildToolError(
            "missing exact build-tool pins in [project.optional-dependencies].dev: "
            + ", ".join(missing)
        )
    return pins


def check_installed(pyproject_path, version_lookup=None):
    """Return pins after verifying that every installed version matches."""

    pins = load_pinned_versions(pyproject_path)
    lookup = version_lookup or metadata.version
    mismatches = []
    for name in BUILD_TOOLS:
        expected = pins[name]
        try:
            installed = lookup(name)
        except metadata.PackageNotFoundError:
            mismatches.append(f"{name}: expected {expected}, not installed")
            continue
        if installed != expected:
            mismatches.append(f"{name}: expected {expected}, installed {installed}")
    if mismatches:
        raise BuildToolError("build-tool version mismatch:\n  " + "\n  ".join(mismatches))
    return pins


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pyproject",
        default=str(Path(__file__).resolve().parents[1] / "pyproject.toml"),
        help="path to pyproject.toml (default: repository pyproject.toml)",
    )
    parser.add_argument(
        "--print-version",
        metavar="PACKAGE",
        choices=BUILD_TOOLS,
        help="print one pinned version without checking the current environment",
    )
    args = parser.parse_args(argv)

    try:
        if args.print_version:
            pins = load_pinned_versions(args.pyproject)
            print(pins[_normalize(args.print_version)])
            return 0
        pins = check_installed(args.pyproject)
    except BuildToolError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    for name in BUILD_TOOLS:
        print(f"{name}=={pins[name]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
