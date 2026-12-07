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
python -m pip install "setuptools==$(python tools/check_build_tools.py --print-version setuptools)"
python -m pip install --no-build-isolation ".[dev]"
python tools/check_build_tools.py
python -m pip check
python -m unittest discover -s tests -v
python -m compileall -q qianji_mcp
python -m build --no-isolation
python -m twine check dist/*
```

If you have `git diff --check` available, also run it. CI runs `actionlint` and
a pinned gitleaks scan as separate jobs. The release build re-runs both checks
before producing artifacts. CodeQL analyzes pull requests to `main` and `dev`, pushes to
`main` and `dev`, a weekly schedule, and manual dispatch.

CI runs the offline suite on Python 3.9, 3.10, 3.11, 3.12, 3.13, and 3.14,
builds the wheel and sdist, checks metadata, installs both distributions in
temporary environments, runs `pip check`, and smoke-tests `qianji --help` plus
MCP `initialize`. The sdist smoke test reads the exact `setuptools` pin from
`pyproject.toml` and uses `--no-build-isolation`, so it does not silently
resolve a newer build backend.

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

## Clean-room and licensing

Contributions must not include APK contents, decompiled source, official client
code, or source from an unlicensed repository. Protocol facts may be documented
from black-box observations, but implementation and tests must be independently
written. Any third-party code or asset needs a compatible license and an update
to `THIRD_PARTY_NOTICES.md`. See `PROVENANCE.md` for the full source policy.

## CLI and documentation

CLI changes should include focused tests and update the relevant README examples.
Keep command names, help text, and JSON output behavior consistent. Do not claim
that a write was verified when the implementation could only submit the request.

## Releases

Versions follow SemVer. Release is **manual-only**: a push to `dev` must not
create a tag or publish a release. `main` remains the legacy baseline. Before a release, review `PROVENANCE.md`,
`LICENSE`, and `THIRD_PARTY_NOTICES.md`, and obtain independent approval.

### Normal release through a protected branch

Do not push version changes directly to `dev` after branch protection is
enabled. Prepare one release PR that updates all four version sources together:

- `pyproject.toml` (`project.version`);
- `qianji_mcp/__init__.py` (the literal fallback `__version__`);
- `CHANGELOG.md` (`## [x.y.z]` with release notes);
- `qianji_mcp/skills/qianji/SKILL.md` (front matter `metadata.version`).

Merge that PR through the protected branch, then run **Manual release** from
`dev` with `tag` empty and `confirm_provenance_review=true`. The workflow validates
that the checkout equals `origin/dev`, runs tests and build checks, and creates
an annotated `vX.Y.Z` tag on that exact commit after the `release` environment
approval. The workflow does not commit, rewrite, or push `dev`.

As of 2026-12-06, the repository has immutable releases enabled, the `release`
environment is restricted to protected branches, `prevent_self_review=true`, and
`can_admins_bypass=false`. The environment still has only `BerBai` as a required
reviewer, so it is not yet an independent approval gate. Add a second independent
reviewer or reviewer team before relying on release approval; do not disable
self-review protection to work around the single-reviewer setup. Existing
published releases are not retroactively made immutable.

### Recovery release

Recovery is for repairing a draft release, not for changing a published
release. The supplied tag must:

- be annotated (signed tags are accepted and should be preferred);
- point to a commit that is an ancestor of `origin/dev`;
- match the versions in both `pyproject.toml` and `qianji_mcp/__init__.py`;
- be run from `dev`; recovery mode does not allow dispatching arbitrary branches.

Recovery only accepts an existing **draft** release. A published release must
never be deleted, replaced, or mutated in place. If a published artifact is
wrong, publish a new version or use a separately documented break-glass process
with security review and an audit trail.

### Artifact and checksum rules

The build job creates exactly one wheel and one sdist, generates
`SHA256SUMS`, and smoke-tests both distributions. It also creates
`BUNDLE.sha256` covering the wheel, sdist, `dist/SHA256SUMS`, `__init__.py`,
`CHANGELOG.md`, and `commit_sha`. The verification and publish jobs download
that bundle and first verify the complete manifest and commit binding, then
verify `dist/SHA256SUMS` and the wheel/sdist metadata. Artifact metadata is
compared with the checked-out commit; release notes are extracted from the
checked-out `CHANGELOG.md`, not copied from the artifact.

The exact build-tool pins live only in
`[project.optional-dependencies].dev` in `pyproject.toml` and are visible to
Dependabot. `tools/check_build_tools.py` reads that single source and checks the
installed versions; CI and release workflows do not keep a second expected-version
map. Current pins are `build==1.4.4`, `twine==6.2.0`, and `setuptools==82.0.1`.
The Dependabot-suggested patched `setuptools==84.1.0` was not installable from
PyPI as of 2026-12-05, so the two open setuptools alerts remain tracked as an
upstream-patch gap rather than being hidden with an unbuildable pin. The build
and sdist smoke use `--no-build-isolation`. This is **not** a full hash lock:
transitive dependencies can still be resolved from PyPI. A hash-locked
constraints file plus `pip install --require-hashes` remains a hardening gap and
must not be described as complete until implemented.

## Repository protection runbook

As of 2026-12-06, `main`/`dev` branch protection, the `Protect release tags` ruleset,
repository immutable releases, protected-branch deployment policy for the
`release` environment, required SHA pinning, and a restricted Actions allowlist
are applied. The commands below are kept for audit and recovery; they use
GitHub's classic branch protection API, repository rulesets API, and Actions
permissions API.

Prerequisites:

1. Add a second independent collaborator and CODEOWNER. An owner cannot approve
   their own pull request, and the current CODEOWNERS file only lists `BerBai`.
2. Resolve the second reviewer's numeric user ID and update the `release`
   environment to protected branches plus two reviewers:

   ```bash
   SECOND_REVIEWER_ID=$(gh api users/REPLACE_WITH_SECOND_REVIEWER --jq '.id')
   case "$SECOND_REVIEWER_ID" in
     ''|*[!0-9]*) echo "invalid reviewer id" >&2; exit 1 ;;
   esac
   gh api --method PUT repos/BerBai/qianji-mcp/environments/release --input - <<JSON
   {
     "wait_timer": 0,
     "prevent_self_review": true,
     "reviewers": [
       {"type": "User", "id": 35793154},
       {"type": "User", "id": ${SECOND_REVIEWER_ID}}
     ],
     "deployment_branch_policy": {
       "protected_branches": true,
       "custom_branch_policies": false
     }
   }
   JSON
   ```

3. Enable `main` branch protection with required checks:

   ```bash
   gh api --method PUT repos/BerBai/qianji-mcp/branches/main/protection --input - <<'JSON'
   {
     "required_status_checks": {
       "strict": true,
       "contexts": [
         "actionlint",
         "Secret scan",
         "Python 3.9",
         "Python 3.10",
         "Python 3.11",
         "Python 3.12",
         "Python 3.13",
         "Python 3.14",
         "Analyze Python"
       ]
     },
     "enforce_admins": true,
     "required_pull_request_reviews": {
       "dismiss_stale_reviews": true,
       "require_code_owner_reviews": false,
       "required_approving_review_count": 0,
       "require_last_push_approval": false
     },
     "restrictions": null,
     "allow_force_pushes": false,
     "allow_deletions": false,
     "required_conversation_resolution": true
   }
   JSON
   ```

4. Protect existing `v*` tags from mutation and deletion. This intentionally
   does **not** block tag creation, because the release workflow creates an
   annotated tag only after environment approval:

   ```bash
   gh api --method POST repos/BerBai/qianji-mcp/rulesets --input - <<'JSON'
   {
     "name": "Protect release tags",
     "target": "tag",
     "enforcement": "active",
     "conditions": {
       "ref_name": {
         "include": ["refs/tags/v*"],
         "exclude": []
       }
     },
     "rules": [
       {"type": "deletion"},
       {"type": "non_fast_forward"}
     ],
     "bypass_actors": []
   }
   JSON
   ```

5. Keep immutable releases and SHA-pinned/allowlisted Actions enabled:

   ```bash
   gh api --method PUT repos/BerBai/qianji-mcp/immutable-releases      --input - <<'JSON'
   {"enabled": true}
   JSON
   gh api --method PUT repos/BerBai/qianji-mcp/actions/permissions      --input - <<'JSON'
   {"enabled": true, "allowed_actions": "selected", "sha_pinning_required": true}
   JSON
   gh api --method PUT repos/BerBai/qianji-mcp/actions/permissions/selected-actions      --input - <<'JSON'
   {"github_owned_allowed": true, "verified_allowed": false,
    "patterns_allowed": ["actions/*", "github/codeql-action/*"]}
   JSON
   ```

6. Verify the results:

   ```bash
   gh api repos/BerBai/qianji-mcp/branches/main --jq '{protected:.protected}'
   gh api repos/BerBai/qianji-mcp/rulesets --jq '.[] | {name,target,enforcement}'
   gh api repos/BerBai/qianji-mcp/environments/release \
     --jq '{protection_rules:.protection_rules,deployment_branch_policy:.deployment_branch_policy}'
   gh api repos/BerBai/qianji-mcp/immutable-releases
   gh api repos/BerBai/qianji-mcp/actions/permissions
   gh api repos/BerBai/qianji-mcp/actions/permissions/selected-actions
   ```

The current branch protection deliberately uses `required_approving_review_count=0`
because there is only one collaborator; this enforces PR + checks without a
self-approval deadlock. Once a second reviewer exists, switch to at least one
approval and require CODEOWNER review. If a tag-creation restriction is added later, configure an explicit authorized
bypass for the release workflow owner and test it. Do not assume an unprotected
tag can never be created while creation is intentionally delegated to the
approved release job.

## Security reports

Do not open a public issue for a suspected vulnerability. Follow
[SECURITY.md](SECURITY.md). GitHub private vulnerability reporting is enabled;
use the private advisory form and do not include exploit details in public.

## Repository automation

- Keep Dependabot version-update configuration in `.github/dependabot.yml`.
- Dependabot security updates are enabled in repository settings; keep them
  enabled and review alerts promptly.
- CodeQL runs on pull requests targeting `main` and `dev`, pushes to `main` and `dev`, a weekly
  schedule, and manual dispatch. A `pull_request_target` checkout must not be
  introduced for untrusted fork code.
- CI and the release build run actionlint and a pinned gitleaks current-tree
  scan. Do not add a secret-scan step that uploads repository contents to an
  external service.
- GitHub Actions are pinned to commit SHAs in this repository. As of 2026-12-06,
  repository-level `sha_pinning_required` is enforced and the Actions allowlist is
  restricted to `actions/*` and `github/codeql-action/*`. Keep those settings
  enabled when adding or changing workflows.
