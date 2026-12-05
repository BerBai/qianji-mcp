# Security Policy

## Supported versions

Security fixes are prioritized for the latest published release and the current
`main` branch. Older releases may receive a fix only when the issue is critical
and can be backported safely.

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

The project is unofficial and is not affiliated with the upstream service.
