# SoftMage Compatibility Report (Phase 0)

**Date:** 2026-12-17

## Environment observations

| Component | Required/target | Observed | Result |
|---|---|---|---|
| OS | Ubuntu 24.04 LTS | Windows host | Not target-tested |
| Python | 3.12 | 3.14.7 | Mismatch; CLI compatibility not established |
| OpenCode | V2, exact stable pin | v2.6.0 | Version observed; runtime behavior not tested |
| Node.js | Runtime used by OpenCode/plugin | v24.19.0 | Present; Ubuntu target version not established |
| Git | Required | Not checked separately (repo check reports no Git repository) | Installation prerequisite unverified |
| Workspace | Project repository | Empty directory, no `.git` | No project conventions/config to inspect |

## Candidate compatibility matrix

| Integration | Candidate | Upstream compatibility statement | Phase 0 result |
|---|---|---|---|
| OpenCode | v2.6.0 | Current official stable release as of audit date; V2 config/docs reviewed | Installed version matches; schema/policy behavior not exercised |
| Superpowers | v7.1.0 | OpenCode V2 minimum 2.0.4; V2 requires Superpowers 6.4.1+ | Version requirements include candidate OpenCode; not installed or runtime-tested |
| Ponytail | v5.4.0 | Current install guide documents OpenCode package plugin and V2 config | Plugin source and package metadata inspected; not installed/runtime-tested |
| Python CLI | Python 3.12 | Ubuntu 24.04 target | No 3.12 interpreter or Ubuntu target environment here; unsupported until tested |

## Version pin recommendation

Candidate release pins for approval:

- OpenCode v2.6.0, commit `9399e28ed575268f8fedd04d790b7c32c0352b54`.
- Superpowers v7.1.0, commit `522986dabe61efd8bee711a6ffe30df679cf6195`.
- Ponytail v5.4.0, commit `4b36f09c2754e7663f93afe1ee8b79b684e59356`.

These are researched candidate pins, **not tested compatibility claims**. Before declaring v0.1 supported, verify the exact OpenCode release, Python 3.12 CLI, plugins/skills, permissions and policies on a clean Ubuntu 24.04 machine.

## Required target verification

1. Clean Ubuntu 24.04 VM/container, Python 3.12 venv, Git, Node runtime, OpenCode 2.6.0.
2. Validate pinned plugin installation without invoking unreviewed scripts.
3. Inspect discovered skill IDs and test native skill permission denial.
4. Test permission/policy resource matching and no-subagent denial.
5. Run project-scoped install, doctor, validate, dry-run uninstall, and backup/restore checks.
6. Run fresh-session state continuation.
7. Run fake-secret canary through native file, search, shell, and Python paths in an isolated fixture.

## Sources

- https://github.com/anomalyco/opencode/releases
- https://github.com/obra/superpowers/blob/v7.1.0/.opencode/INSTALL.md
- https://github.com/obra/superpowers/blob/v7.1.0/docs/README.opencode.md
- https://github.com/DietrichGebert/ponytail/blob/v5.4.0/INSTALL.md
- https://github.com/DietrichGebert/ponytail/blob/v5.4.0/docs/agent-portability.md
- https://opencode.ai/docs/config/
- https://opencode.ai/docs/permissions/
- https://opencode.ai/docs/policies/
