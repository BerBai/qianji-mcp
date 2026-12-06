# Clean-Room Provenance

This branch is a clean-room baseline for `qianji-mcp`. It starts from a new root
commit and intentionally does not inherit prior Git history, tags, release
artifacts, or commit-level provenance.

## Source policy

The implementation in this branch may be informed only by:

1. protocol facts and interoperability requirements observable through
   black-box HTTP requests and responses;
2. public documentation and the upstream service's published terms;
3. user-provided test-account observations that do not include third-party
   source code;
4. public, appropriately licensed projects, with required notices preserved in
   [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

The following are not acceptable sources for contribution:

- APK contents, decompiled Java/Kotlin, smali, JADX output, or copied official
  client code;
- source from a repository that has no license or whose license is incompatible
  with this project's MIT distribution;
- embedded official binaries, images, fonts, templates, or other copyrighted
  assets without explicit permission;
- comments or tests that claim direct textual correspondence with an
  unlicensed implementation.

## Independent implementation scope

The wire-compatibility layer was rewritten independently for this branch. This
includes client profile headers, request timing, request signing calculations,
form assembly, response-envelope handling, and fallback error mapping. These
components implement interoperability facts; they are not copied expressions
from an unlicensed codebase.

The branch also removes legacy APK/decompilation references and APK-derived
error-code definitions. Remaining protocol constants are documented as
interoperability facts required to communicate with the service.

## Behavioral reference notice

`fangzhengjin/qianji-mcp` is an MIT-licensed public project that may have informed
some observed behavior. Its required copyright and MIT license notice are
reproduced in `THIRD_PARTY_NOTICES.md`.

`cloverstd/qianji-bridge` is listed only for transparent research history. It had
no detected license. This branch does not include or derive source code from that
repository. The legacy Git history in which direct correspondence was documented
is not part of this clean-room branch and is not covered by its MIT grant.

## Legacy history and releases

Commits, branches, tags, wheels, sdists, and release assets created before this
orphan root are historical and unsupported. They must not be presented as part of
the clean-room baseline, relicensed by this branch, or reused as source material.

Any future release from this branch should identify the exact clean-room commit,
include `LICENSE`, `THIRD_PARTY_NOTICES.md`, and `PROVENANCE.md`, and pass an
independent provenance review before publication.

## Contributor checklist

Before submitting code or documentation, confirm that:

- no decompiled, official-client, or unlicensed third-party source was copied;
- new protocol facts are described as observations, not copied expressions;
- any third-party code or asset has a compatible license and a notice update;
- legacy research references are not reintroduced into code, tests, or docs;
- the change does not imply that the project is affiliated with or authorized by
  Qianji.
