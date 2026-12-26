# SoftMage Project State

## Project Objective
Build a local-first, single-agent OpenCode engineering framework.

## Current Phase
Phase 1 — Secure Foundation

## Current Task
Phase 1.6 mandatory sandbox execution architecture.

## Completed Work
- Phase 0 research and audit reports completed.
- Phase 1 scope uses no third-party plugins; selected Superpowers skills are vendored locally and Ponytail guidance is adapted into project docs.
- Added project initialization, install/merge, diagnostics, validation, status, and conservative uninstall flows.
- Added project-scoped OpenCode config, pinned integration lockfile, instructions, state template, and required playbooks.
- Validator now checks JSONC, required controls/files/state, and lockfile-to-plugin commit pins.
- Installer preserves existing config values, backs up before merging, tracks managed file hashes, and avoids removing modified/user-owned files.
- Disabled third-party plugins and switched to three reviewed local Superpowers skills; retained exact Superpowers/Ponytail version, repository, commit, and MIT attribution.
- Validator checks empty plugin/integration lists, build default, disabled built-in agents, execute/subagent restrictions, ordered skill permissions, exact source pins, local skill files, complete license markers, and third-party notice provenance.
- Installer stages the skills, support Markdown, licenses, and notices; approved config merges set `build` as default and disable Plan/Explore/General. Active config/lockfile match their installer templates.
- Corrected install CLI output to reflect local skills and no active plugin fetch.
- Historical Phase 1 suite passed on Python 3.12.3 (34 tests); see current Phase 1.5/1.6 runtime results below.

## Phase 1.6 Completed Work (2026-12-22)

- Added `softmage run` CLI command: mandatory sandbox-only agent execution entry point that verifies Docker availability, stages a sanitized workspace, launches OpenCode through `SandboxManager.run_in_workspace()`, synchronizes changed files back to the host, and fails closed if isolation cannot be established.
- Added `SandboxManager.run_in_workspace()`: runs a command in a container on a caller-prepared workspace without managing workspace lifecycle; all container lifecycle (create/start/remove) handled by the manager; no host-execution fallback.
- Added `_sync_workspace()`: controlled one-directional sync from container workspace to host project; copies new/modified files, never deletes host files, skips `opencode.jsonc` and cache/temporary patterns.
- `softmage run` does not expose the Docker socket, host home, or real credentials to the agent; `--network none` default; no host environment variables forwarded.
- Closed host-mode bypass path: `softmage run` is the mandated execution route; all container lifecycle goes through `SandboxManager`; no direct Docker/host execution path from the CLI.
- Documented `softmage run` in `docs/CONTAINER_SANDBOX.md` with execution model, security properties, and fail-closed behavior.
- Added 9 new tests: `softmage run` rejects without Docker, executes through SandboxManager, syncs workspace changes; `_sync_workspace` copies changed/new files, never deletes host files, excludes `opencode.jsonc`; `run_in_workspace` executes in container, excludes staged secrets, no host escape via absolute paths.

## Files Modified
- `opencode.jsonc`, `softmage.lock.json`, `src/softmage/templates/opencode.jsonc`, `src/softmage/templates/project/softmage.lock.json`, `src/softmage/validator.py`, `src/softmage/installer.py`, `src/softmage/cli.py`, `pyproject.toml`, and validator/installer/CLI tests.
- Added `.opencode/skills/` reviewed source material, matching `src/softmage/templates/skills/` installer assets, `THIRD_PARTY_NOTICES.md`, and MIT license files under `licenses/` and project templates.
- Added `src/softmage/sandbox.py`, `tests/test_sandbox.py`, `docs/CONTAINER_SANDBOX.md`, and updated `ARCHITECTURE.md`, the Phase 1 verification report, CLI/doctor, and CLI tests.
- Phase 1.6: updated `src/softmage/cli.py` (`softmage run` command, `_sync_workspace`), `src/softmage/sandbox.py` (`SandboxManager.run_in_workspace`), `tests/test_cli.py` (9 new `run`/sync tests), `tests/test_sandbox.py` (3 new `run_in_workspace` integration tests), and `docs/CONTAINER_SANDBOX.md` (`softmage run` section).
- Updated `.softmage/state.md` and `PHASE1_VERIFICATION_REPORT.md`.

## Important Decisions
- Candidate pins: OpenCode 2.6.0, Superpowers 7.1.0, Ponytail 5.4.0.
- Superpowers 7.1.0 and Ponytail 5.4.0 source commits remain recorded for attribution; neither source is installed as an OpenCode plugin.
- Work is on Git branch `phase1/security-validator`; the repository has existing uncommitted changes which were preserved.

## Tests Executed
- `python3.12 -m unittest discover -s tests -p 'test_*.py' -v`
- `PYTHONPATH=src python3.12 -m softmage.cli validate`
- `git diff --check`
- `python3.12 -m compileall -q src tests`
- Read-only OpenCode 2.6.0 `debug config` and `debug agents` inspection.
- Checked active config/lockfile against templates and compared vendored skills/licenses/notices with their installer source assets.
- Rebuilt and installed the wheel in a fresh disposable Python 3.12 venv; all 15 template assets were present and `softmage --help` ran.
- Exercised isolated OpenCode v2.6.0 mock-provider canaries: allowed local skill load, unknown-skill rejection, and execute positive control; candidate execute denial omitted the tool from the advertised tool list.
- Completed the requested isolated subagent and fake-secret canaries; see the Phase 1 verification report for actual responses and marker exposure.
- Created `.softmage/reports/PHASE1_VERIFICATION_REPORT.md` with an evidence-based NOT READY recommendation.
- Added fail-closed container staging/execution manager, CLI command, runtime diagnostic, unit tests, gated container integration canaries, and `docs/CONTAINER_SANDBOX.md`.
- Host-mode OpenCode config and installer template now hard-deny `grep`, `glob`, and project-root directory reads; project validation requires these denies. The model-driven container canary now checks their runtime denials.
- Built and inspected an AMD64 OpenCode v2.6.0 + Python 3.12.13 test image from digest-pinned official inputs; local image digest `sha256:9e0349f6e6b3fdbf64bdb310da072a2b0a31adbb5dc0d2fba0b6fbf6cdba36c4`.
- Ran the model-driven OpenCode canary through `SandboxManager` with a loopback-only mock, synthetic API key, isolated HOME/XDG locations, and container networking disabled. Captured 3 local mock requests and 10 tool results; verified an in-container `/workspace` shell marker, no host-marker creation, staged-secret exclusion, and subagent denial.
- Today (2026-12-22), Docker connectivity restored in WSL Ubuntu: Docker socket `/var/run/docker.sock`, active context `default`, Docker Engine 29.9.3, normal user access without `sudo`; this shell has the `docker` supplementary group (gid 1001).
- Latest full suite with both digest-pinned image variables (`SOFTMAGE_SANDBOX_TEST_IMAGE=busybox@sha256:fd7dc98638c8e305f4dc34e979f1c0fdfdcaeb0fbf8fcff77ae834b6da3d7e6e` and `SOFTMAGE_SANDBOX_OPENCODE_TEST_IMAGE=sha256:9e0349f6e6b3fdbf64bdb310da072a2b0a31adbb5dc0d2fba0b6fbf6cdba36c4`, `softmage/opencode-canary:2.6.0-20261221`): 70 tests passed, no skips, including all five `SandboxIntegrationTests` container integration tests and 12 new `softmage run`/sync/security tests.
- After adding host-mode discovery denials, the current full suite passed 53 tests with the Docker/OpenCode integration class skipped because this shell could not reach Docker; project validation, compilation, and whitespace checks passed.

## Test Results
- Latest full suite: 70 tests passed, including 5 container integration tests and 12 new `softmage run`/sync/security tests; no skips.
- `python3.12 -m unittest discover -s tests -p 'test_*.py' -v`: 70 tests passed, no skips (with both digest-pinned image variables and Docker Engine 29.9.3 reachable).
- `PYTHONPATH=src python3.12 -m softmage.cli validate`: PASS
- `python3.12 -m compileall -q src tests`: PASS
- `git diff --check`: PASS
- `softmage sandbox --check`: PASS — reports Docker runtime available
- `softmage doctor --json`: PASS — all six checks PASS

### Adversarial security review (2026-12-23)

**Reviewed:** `_sync_workspace()`, `_file_differs()`, `prepare_workspace()`, `SandboxManager.run_in_workspace()`, `build_create_command()`, `softmage run` CLI.

**Weaknesses found and fixed:**

1. **Host symlink at sync destination followed.** `shutil.copy2(source, destination)` opens the destination for writing; if `destination` is a pre-existing host symlink pointing outside the project, the write traverses the symlink. **Fixed:** `destination.is_symlink()` causes the entry to be skipped. Verified by `test_sync_workspace_skips_host_symlink_destination`.

2. **FIFO/special files could block sync.** `shutil.copyfile` opening a FIFO for reading blocks indefinitely; `read_bytes()` on a device file could read unexpected content. **Fixed:** `source.is_file()` (after symlink skip) skips non-regular files. Verified by `test_sync_workspace_skips_fifo`.

**Verified security properties:**
- Digest-pinned image validation is strict (full sha256, `--pull=never`).
- Network is `none` by default; bridge is explicit opt-in.
- Resource limits validated by `SandboxConfig.__post_init__`; cannot be silently removed.
- Non-root execution enforced (`uid=0` rejected; `--user uid:gid`).
- No Docker socket, host home, credentials, or host env vars mounted/forwarded.
- No host-execution fallback; `SandboxUnavailableError` refuses to start.
- Docker Engine 29.9.3 (Docker Desktop 4.99.0 per environment report) is reachable through the existing `docker` group without `sudo` or `sg`; this shell has the `docker` supplementary group. A process lacking that group still fails closed.
- Live canary verified non-root UID, zero effective capabilities, no-new-privileges, read-only root, writable staged workspace and `/tmp`, 2 GiB memory/0 swap/128 PIDs/1 CPU, no Docker socket or host-home mount, loopback-only networking, and synthetic-secret/outside-sentinel inaccessibility.
- An unavailable digest-pinned image failed container creation without host execution. A runtime-inaccessible process failed closed before execution. Workspace-staging and create-failure cleanup paths are covered by unit tests.
- A live timeout test started a long-running command, received the manager timeout, and verified no `softmage-*` container remained.
- Existing seven containers remained stopped and unchanged; image inventory was unchanged; manager-created test containers were removed. No images were pulled or built.
- `softmage sandbox --check` and `softmage doctor --json` pass with Docker group membership. Project validation, compilation, and whitespace checks were rerun.

### Docker re-verification (2026-12-22)

- Docker connectivity restored in WSL Ubuntu: socket `/var/run/docker.sock`, active context `default`, Docker Engine 29.9.3, normal user access without `sudo`; this shell has the `docker` supplementary group (gid 1001).
- All container lifecycle operations in runtime tests were issued by `SandboxManager`; only read-only inventory/check commands were issued directly to Docker. Manager-created test containers were stopped/removed; post-test inventory contained no SoftMage test container. No images were pulled or built (`--pull=never`).
- OpenCode model-driven in-container canary passed (`OPENCODE_CONTAINER_CANARY_PASS`): 3 local mock requests, all to `/v1/chat/completions` on container loopback with a synthetic key and no external network; 10 tool results; restricted reads/globs/grep/shell/subagent denied by policy; in-container `/workspace` shell command executed with `host_command=not_observed` and `subagent=denied`.
- OpenCode 2.6.0 read the project config and reported the project config source; agent inspection listed `build` as default and omitted the disabled Plan/Explore/General agents.
- Active config/lockfile comparisons passed. Skill and license contents match installer sources; the template tree also contains an empty, untracked directory from setup that has no installed files.
- Host observed as Ubuntu 24.04.5 LTS, Python 3.12.3, OpenCode v2.6.0; disposable wheel install and CLI smoke check passed.
- Runtime skill canaries loaded the allowed local skill and rejected an unknown ID. Execute was callable in an allow-config positive control and absent from the model tool list under the candidate deny config.
- Before Docker group access was refreshed, the agent shell could not access Docker's socket; `softmage sandbox --check` correctly failed closed. With `sg docker`, Docker Engine 29.9.3 is available.
- OpenCode credential sources were checked without reading credential contents: provider docs describe `/connect` and environment/config keys; `auth --help` warns that export prints secrets; `debug paths` reports the data directory.

## Known Issues
- The OpenCode model-driven canary passed for the tested tools and synthetic fixtures. This does not establish general tool safety or container escape resistance.
- Hosted-provider credentials are deliberately not forwarded/mounted; containerized OpenCode model calls need a separately reviewed credential broker.
- The new `grep`, `glob`, and project-root read restrictions are confirmed in the container by the live OpenCode model-driven canary (read/glob/grep/shell/subagent denied by policy; `OPENCODE_CONTAINER_CANARY_PASS`). Project-level settings are not a managed-policy boundary, and command execution still must be routed through the container manager.
- The sanitizer excludes known secret patterns and rejects inline keys in OpenCode JSON/JSONC, but is not a general secret scanner.
- Subagent denial filtered the valid test child operation; the positive control ran it. Native direct reads and targeted globs were denied, but broad glob/directory listing disclosed file names; `grep` exposed all markers without approval and shell exposed them when auto-approved.
- Execute denial was observed as tool omission from the advertised tool list, not as an attempted-call denial.
- Shell's default ask did not execute in noninteractive mode; `--auto` then executed it, proving a prompt/approval is not a hard denial.
- Project-level policy is not a host sandbox or managed-policy boundary.
- Exact pins are checked by the validator, but full upstream source-tree provenance has not been independently re-fetched during this task.
- JSONC merging preserves parsed values and creates a backup, but rewrites formatting/comments in the active config.
- `doctor` provides basic host/project diagnostics; exact plugin discovery and skill inventory are not runtime-checked.
- Installer wrapper lacks a dry-run mode.
- No formatter is configured or available in this environment; `git diff --check` and Python compilation were run instead.

## Release Preparation Completed (2026-12-23)

- Created `README.md` with prominent security warning banner ("SoftMage security
  guarantees apply only when using `softmage run`"), key features, architecture
  diagram, installation instructions, requirements, basic `softmage run` usage,
  Docker sandbox architecture, example development workflow, security positioning,
  known limitations, and roadmap.
- Added security warning epilog to `softmage run --help` CLI output.
- Added startup warning on stderr when `softmage run` is invoked.
- Created `.softmage/reports/V0.1_ALPHA_RELEASE_CHECKLIST.md` — release assessment
  with READY recommendation (user accepted documented host-mode limitations;
  security boundary clearly communicated).
- Created `.softmage/reports/V0.1_ALPHA_RELEASE_NOTES.md` — final release notes.
- Package rebuilt (`sdist` + `wheel`) with latest CLI changes; all template assets
  present in wheel.
- Fresh virtual-environment installation succeeded; CLI smoke tests pass
  (`softmage --help`, `softmage run --help` with security epilog).
- Repository review complete: no secrets/credentials found; MIT license notices and
  third-party provenance verified; installer templates and packaged assets complete;
  build artifacts gitignored; no temp/unnecessary files.

## Repository Presentation Redesign (2026-12-26)

- Created `assets/images/logo.svg` — original SoftMage logo (mage hat + code brackets, deep navy/violet/electric cyan).
- Created `assets/images/banner.svg` — wide GitHub README banner with dark futuristic gradient.
- Created `assets/icons/favicon.svg` — 32x32 SoftMage favicon.
- Created `docs/architecture.mmd` — Mermaid architecture diagram.
- Rewrote `README.md` with premium structure: branded hero, feature showcase,
  Mermaid architecture, execution workflow, installation/quick-start, CLI examples,
  Docker sandbox & security architecture, technology stack, roadmap, contributing,
  MIT license.
- All security warnings preserved and prominently displayed.

## Pending Tasks
- Add user-facing Ubuntu prerequisite/install/uninstall documentation and installer dry-run if required by the approved plan.
- Mitigate host-mode grep/path discovery and approved-shell exposures; keep untrusted operations on the manager path.
- Independently re-fetch/review exact pinned source trees; Superpowers release tag is annotated but unsigned.
- Cut the v0.1 Alpha GitHub release (branch, tag, release notes, wheel asset).

## Next Recommended Action
Create the v0.1 Alpha release branch from `phase1/security-validator`, tag `v0.1-alpha`,
publish the wheel as a release asset, and add prominent Alpha warnings. Do not start
Phase 2.

## Last Updated
2026-12-26
