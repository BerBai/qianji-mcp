# Contributing

Thanks for helping improve `qianji-mcp`. Please keep changes small, auditable,
and safe for users who run this project against a real account. By participating,
you agree to follow [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Development setup

- Python 3.9 or newer.
- Runtime code uses only the Python standard library.
- Do not run tests against a real account unless you are explicitly doing a
  separate, manually controlled integration check with a dedicated test account.

## Required checks

Run these from the repository root before opening a pull request:

```bash
python -m unittest discover -s tests -v
python -m compileall -q qianji_mcp
python -m build
python -m twine check dist/*
python -m pip check
```

If you have `git diff --check` available, also run it. CI also runs
`actionlint` on workflow changes.

CI runs the offline suite on Python 3.9, 3.10, 3.11, 3.12, 3.13, and 3.14,
builds the wheel and sdist, checks metadata, installs both distributions in
temporary environments, runs `pip check`, and smoke-tests `qianji --help` plus
MCP `initialize`.

## Never commit or paste sensitive data

Do not commit, upload, or include in CI logs:

- `session.json`, `device.json`, tokens, cookies, passwords, or MD5 digests;
- real bill CSVs, account balances, card numbers, login records, IP addresses,
  or shared-book invite codes;
- proxy credentials, private keys, `.env` files, or unredacted logs;
- screenshots or MCP transcripts containing any of the above.

Use fake fixtures such as `tok-abc`, `fake-qiniu-token`, and synthetic account
data. Real-account integration tests must be opt-in through environment
variables, use a dedicated test account, and must never run in the default CI
workflow.

## MCP tool changes

MCP is a security-sensitive surface. When adding, removing, or changing a tool:

- update `TOOLS`, `READ_ONLY_TOOLS`, and `DESTRUCTIVE_TOOLS` as appropriate;
- keep the default read-only posture; write access must remain explicit;
- require `confirm=true` for destructive operations and do not treat a model
  argument as human approval;
- avoid returning passwords, tokens, full card numbers, login records, or full
  bill exports to the model by default;
- update the README tool table and the MCP tests;
- add tests for type validation, ambiguous target names, ownership checks, and
  read-only/write-mode behavior.

Name-based write targeting should be ID-first. Reject ambiguous names instead
of silently selecting the first match.

## CLI and documentation

CLI changes should include focused tests and update the relevant README examples.
Keep command names, help text, and JSON output behavior consistent. Do not claim
that a write was verified when the implementation could only submit the request.

## Releases

Versions follow SemVer. Release is **manual-only** while the source/licensing
P0 is unresolved: a push to `main` must not create a tag or publish a release.
The workflow requires `confirm_source_review=true`; this is an engineering gate,
not a legal conclusion. The `release` environment already exists and currently
has a required-reviewer rule, but it must be hardened from
`prevent_self_review=false` / `can_admins_bypass=true` to
`prevent_self_review=true` / `can_admins_bypass=false`.

The release workflow reads the version from `pyproject.toml`; do not reuse an
existing tag or move a published tag. Release notes are taken from the matching
`## [version]` section in `CHANGELOG.md`, and `[Unreleased]` is promoted to that
section during a normal release. The workflow must build and verify wheel, sdist,
and `SHA256SUMS` before publishing a draft release. Recovery mode compares
assets by SHA256 and may replace a mismatched asset after deleting the old one.

Older tags, wheels, and sdists are historical/unsupported. They may contain
pre-fix code or unresolved source/licensing issues. Maintainers should mark old
releases as historical/unsupported and review whether to remove or replace
their assets; do not present them as current supported artifacts.

Build tools are pinned in CI and the release workflow: `build==1.3.0`,
`twine==6.1.0`, and `setuptools==82.0.0`. The build runs with
`--no-isolation` after exact-version verification so the pinned setuptools is
actually used. This is an exact-version policy, not a full hash lock.

## Security reports

Do not open a public issue for a suspected vulnerability. Follow
[SECURITY.md](SECURITY.md). GitHub private vulnerability reporting is enabled;
use the private advisory form and do not include exploit details in public.

## Repository automation

- Keep Dependabot version-update configuration in `.github/dependabot.yml`.
- A maintainer must enable Dependabot security updates through GitHub settings
  or the API; the YAML file alone does not enable them.
- CodeQL runs on `main` pushes, pull requests, a weekly schedule, and manual
  dispatch.
- CI runs actionlint and a pinned gitleaks scan. Do not add a secret-scan step
  that uploads repository contents to an external service.
