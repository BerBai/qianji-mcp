# Security Policy

## Supported versions

Security fixes are prioritized for the latest published release and the current
`main` branch. Older releases may receive a fix only when the issue is critical
and can be backported safely.

Older tags, wheels, and sdists are **historical/unsupported**. They may contain
pre-fix code, internal research references, or unresolved source/licensing
issues. Maintainers should mark old releases as historical/unsupported and
review whether their assets should be removed or replaced; users should prefer
the latest reviewed release or a reviewed commit.

## Release approval and source gate

The `release` environment already exists and currently has a required-reviewer
rule, but it must be hardened before it is used: self-review is still allowed
(`prevent_self_review=false`) and admin bypass is enabled
(`can_admins_bypass=true`). Configure:

- `prevent_self_review=true`
- `can_admins_bypass=false`

The release workflow is manual-only while the source/licensing P0 is unresolved.
It also requires the operator to set `confirm_source_review=true`. This is an
engineering gate to prevent an accidental release without a source/license
review; **it is not a legal conclusion or a substitute for legal advice**.

## Report a vulnerability privately

Please **do not open a public issue** for a vulnerability that could expose
credentials, account data, local files, or allow destructive actions.

### Private vulnerability reporting

GitHub private vulnerability reporting is **enabled** for this repository. Send
the full report through:

<https://github.com/BerBai/qianji-mcp/security/advisories/new>

If you cannot access that endpoint, open a public issue titled **“Security
contact request”** containing only a request for a private channel. Do not
include exploit details, credentials, account data, or reproduction steps.

Please include, when possible:

- affected version or commit;
- Python version and operating system;
- installation method (`pipx`, `uv`, source checkout, wheel);
- a minimal reproduction using fake data;
- impact and whether the issue requires a logged-in account;
- whether the issue affects the CLI, the MCP server, or both.

## Never send sensitive data

Do not attach or paste any of the following into an issue, pull request, log, or
chat:

- `session.json`, `device.json`, `utoken`, cookies, passwords, or MD5 password
  digests;
- real bill exports, account balances, card numbers, login records, IP
  addresses, or shared-book invite codes;
- proxy credentials, private keys, environment files, or shell history;
- unredacted MCP transcripts or application logs that may contain the above.

Redact identifiers and replace real data with synthetic examples. If a token or
session file may have been exposed, remove the local session with `qianji logout`
and change the upstream account password. Deleting the local session file does
not necessarily revoke a token already issued by the upstream service.

## Scope

In scope:

- credential or session leakage caused by this project;
- local file disclosure, command injection, unsafe uploads, or path traversal;
- unintended write or destructive actions exposed through MCP or CLI;
- dependency or release-pipeline compromise affecting this repository;
- incorrect authorization checks in this project's client-side safeguards.

Out of scope for this security process:

- the upstream service's terms, account restrictions, or availability;
- reverse-engineering or protocol-compliance disputes;
- requests for upstream API access or account recovery.

## Repository automation

Dependabot version updates are configured in `.github/dependabot.yml`.
Dependabot **security updates** are a repository setting and must be enabled
separately through GitHub settings or the API by a maintainer.

CodeQL runs on `main` pushes, pull requests, a weekly schedule, and manual
dispatch. CI also runs a pinned gitleaks scan against the checked-out tree; it
does not send repository contents to an external service.

The project is unofficial and is not affiliated with the upstream service.
