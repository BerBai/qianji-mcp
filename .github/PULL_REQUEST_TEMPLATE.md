## Summary

Describe the problem and the smallest change that fixes it.

## Type of change

- [ ] Bug fix
- [ ] New feature
- [ ] Documentation or CI
- [ ] Security hardening
- [ ] Breaking change

## Verification

- [ ] `python -m unittest discover -s tests -v`
- [ ] `python -m compileall -q qianji_mcp`
- [ ] `python -m build`
- [ ] `python -m twine check dist/*`
- [ ] Wheel installed and `qianji --help` checked
- [ ] MCP `initialize` smoke test checked

List any additional manual verification, using synthetic data only.

## Security and privacy

- [ ] No `session.json`, `device.json`, tokens, passwords, real bills, card
      numbers, login records, or unredacted logs are included.
- [ ] New or changed MCP tools update `TOOLS`, read-only/destructive metadata,
      README, and tests.
- [ ] Destructive operations require explicit confirmation and do not treat a
      model-provided argument as human approval.
- [ ] Ambiguous name-based writes are rejected; IDs are preferred.

## Release impact

- [ ] No version bump needed
- [ ] Version bumped according to SemVer
- [ ] Removed or renamed public MCP tools are documented as breaking changes
