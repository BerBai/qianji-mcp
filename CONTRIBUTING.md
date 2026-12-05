# Contributing

Thanks for helping improve `qianji-mcp`. Please keep changes small, auditable,
and safe for users who run this project against a real account.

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
```

If you have `git diff --check` available, also run it.

CI runs the offline suite on Python 3.9, 3.12, and 3.13, builds the wheel and
sdist, checks metadata, installs the wheel in a temporary environment, and
smoke-tests `qianji --help` plus MCP `initialize`.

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

Versions follow SemVer. A release workflow reads the version from
`pyproject.toml`; do not reuse an existing tag or move a published tag. Release
notes should call out removed tools, changed defaults, and security-sensitive
behavior.

## Security reports

Do not open a public issue for a suspected vulnerability. Follow
[SECURITY.md](SECURITY.md) and use GitHub private vulnerability reporting.
