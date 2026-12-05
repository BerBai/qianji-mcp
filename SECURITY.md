# Security Policy

## Supported versions

Security fixes are prioritized for the latest published release and the current
`main` branch. Older releases may receive a fix only when the issue is critical
and can be backported safely.

Older tags, wheels, and sdists are **historical/unsupported**. They may contain
pre-fix code, internal research references, or unresolved source/licensing
issues. Published release assets are immutable: do not delete or replace assets
under an existing published tag. Mark old releases as historical/unsupported in
release notes or documentation; publish a new version when content must change.
A break-glass replacement requires a separately documented security decision,
audit trail, and explicit maintainer approval.

## Release approval and source gate

As of 2026-12-05, the `release` environment has:

- `prevent_self_review=true`;
- `can_admins_bypass=false`;
- only one required reviewer, **BerBai**;
- no deployment branch policy (`deployment_branch_policy=null`).

Because the only reviewer is also the normal workflow initiator, the current
environment cannot provide an independent approval for a release started by
that account. Before using the release workflow, add a second independent
reviewer or a reviewer team, and restrict the environment to protected branches
(`main`). Do not weaken `prevent_self_review` or re-enable admin bypass to work
around the single-reviewer limitation.

The release workflow is manual-only while the source/licensing P0 is unresolved.
It also requires the operator to set `confirm_source_review=true`. This is an
engineering gate to prevent an accidental release without a source/license
review; **it is not a legal conclusion or a substitute for legal advice**.

## Repository governance baseline

Current GitHub settings and remaining gaps:

| Control | Current state | Required status |
|---|---|---|
| `main` branch protection | enabled: PR + required checks, admin enforcement, no force push/deletion, linear history | Keep enabled; add independent approval when a second collaborator exists |
| Repository rulesets | `Protect release tags` active for `refs/tags/v*`; deletion and non-fast-forward mutation blocked | Keep enabled; creation remains allowed for approved releases |
| Release environment reviewer | only `BerBai` | Add an independent reviewer/team |
| Dependabot security updates | enabled | Keep enabled |
| Secret scanning / push protection | enabled | Keep enabled |
| Secret scanning non-provider patterns | disabled | Recommended hardening |
| Secret scanning validity checks | disabled | Recommended hardening |
| CodeQL trigger | PR to `main`, push to `main`, weekly, manual | Configured in `.github/workflows/codeql.yml` |
| Required CodeQL/CI checks | enforced: `Analyze Python`, `actionlint`, `Secret scan`, and every `Python 3.x` job | Keep all checks required |
| Actions allowed policy | `all`; `sha_pinning_required=false` | Restrict to approved actions and enforce SHA pinning |
| Build tools | exact `build`/`twine`/`setuptools` pins; no hash lock | Add hash-locked constraints; sdist smoke already uses `--no-build-isolation` |

`main` currently enforces PR + required checks but does **not** require an
independent human approval because the repository has only one collaborator.
Add a second independent reviewer/team before treating the release approval
gate as usable. The exact `gh api` commands for auditing or re-applying branch
and tag protection are maintained in
[`CONTRIBUTING.md`](CONTRIBUTING.md#repository-protection-runbook). They are
operational guidance only; this repository does not apply GitHub organization or
repository settings from code.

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
Dependabot **security updates** are enabled in the repository settings.
`pyproject.toml` contains the exact `build`, `twine`, and `setuptools` pins in a
Dependabot-visible optional dependency group.

CodeQL runs on pull requests targeting `main`, pushes to `main`, a weekly
schedule, and manual dispatch. The workflow uses `pull_request`, not
`pull_request_target`, so fork pull requests do not receive a privileged
checkout or repository secrets. CodeQL is not an effective merge gate until the
`Analyze Python` check is required by branch protection.

CI also runs a pinned gitleaks scan against the checked-out tree; it does not
send repository contents to an external service. The release build re-runs both
actionlint and gitleaks before producing artifacts. Gitleaks uses a current-tree
scan, not a full Git-history scan. Secret-scanning push protection is enabled on
GitHub.

Release artifacts are built from a checked-out commit, hashed with
`SHA256SUMS`, downloaded into the release job, re-verified with `sha256sum -c SHA256SUMS` inside `dist`,
checked for the exact wheel/sdist file set, and checked for distribution
metadata version. Recovery mode only accepts an annotated tag that is an
ancestor of `origin/main` and only repairs a draft release. A published release
must never be deleted, replaced, or mutated in place.

Build tools are exact-version pinned, but this is **not** a full hash lock.
Transitive build dependencies can still be resolved from PyPI; adding a
hash-locked constraints file and `pip install --require-hashes` remains a
release-hardening gap.

The project is unofficial and is not affiliated with the upstream service.
