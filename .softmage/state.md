# SoftMage Project State

## Project Objective
Build a local-first, single-agent OpenCode engineering framework.

## Current Phase
Phase 1 — Secure Foundation

## Current Task
Complete Phase 1 CLI validation and safely report target-environment gaps.

## Completed Work
- Phase 0 research and audit reports completed.
- Phase 1 approved with Ponytail plugin integration.
- Added project initialization, install/merge, diagnostics, validation, status, and conservative uninstall flows.
- Added project-scoped OpenCode config, pinned integration lockfile, instructions, state template, and required playbooks.
- Validator now checks JSONC, required controls/files/state, and lockfile-to-plugin commit pins.
- Installer preserves existing config values, backs up before merging, tracks managed file hashes, and avoids removing modified/user-owned files.
- Full unittest suite passes on Python 3.14.7 (16 tests).

## Files Modified
- Phase 0 audit reports, instructions/config/lock, CLI modules and templates, scripts, playbooks, tests, and packaging metadata.

## Important Decisions
- Candidate pins: OpenCode 2.6.0, Superpowers 7.1.0, Ponytail 5.4.0.
- Ponytail plugin selected; instruction duplication requires runtime review.
- Workspace is not a Git repository; implementation is in place.

## Tests Executed
- `python -m unittest discover -s tests -p 'test_*.py' -v`
- `python -m unittest discover -s tests -p 'test_installer.py' -v`

## Test Results
- 16 tests passed on Python 3.14.7. Python 3.12 and Ubuntu 24.04 are not available here.

## Known Issues
- No OpenCode plugin or policy behavior has been runtime-tested.
- Project-level policy is not a host sandbox or managed-policy boundary.
- Full pinned-source review has not been completed; integrations must not be represented as security-reviewed.
- JSONC merging preserves parsed values and creates a backup, but rewrites formatting/comments in the active config.
- `doctor` provides basic host/project diagnostics; exact plugin discovery and skill inventory are not runtime-checked.
- Installer wrapper lacks a dry-run mode.

## Pending Tasks
- Add user-facing Ubuntu prerequisite/install/uninstall documentation and installer dry-run if required by the approved plan.
- Verify plugin sources and V2 configuration on Ubuntu 24.04/Python 3.12.
- Run sandboxed canary and no-subagent tests.

## Next Recommended Action
Complete exact-pin source review and validate OpenCode V2 configuration/policies in a disposable Ubuntu 24.04/Python 3.12 environment before enabling integrations.

## Last Updated
2026-12-17
