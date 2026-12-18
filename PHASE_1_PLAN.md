# Phase 1 — Secure Foundation Plan

**Status:** Proposed; blocked pending explicit approval of the Phase 0 audit.
**Execution constraint:** One agent, sequential milestones only; no subagents, parallel AI workers, or GSD.
**Target:** Ubuntu 24.04 LTS, Python 3.12, OpenCode V2 exact version pin.

## Milestone 1: Freeze compatibility and integration choices

- Adopt candidate pins: OpenCode 2.6.0 (`9399e28ed575268f8fedd04d790b7c32c0352b54`), Superpowers 7.1.0 (`522986dabe61efd8bee711a6ffe30df679cf6195`), Ponytail 5.4.0 (`4b36f09c2754e7663f93afe1ee8b79b684e59356`).
- Review complete source trees, package manifests, transitive dependencies, licenses, update/install effects, and plugin capabilities at those exact commits before enabling either integration.
- Resolve whether Ponytail is installed as an OpenCode plugin or as an on-demand skill to prevent duplicate always-on rules.
- Verify clean Ubuntu 24.04 / Python 3.12 / OpenCode baseline before representing it as supported.

**Exit check:** Pins and licenses have evidence; plugin choice documented; the clean supported baseline is reproducible.

## Milestone 2: Define instructions, state, and playbooks

Create only these defined files:

- `AGENTS.md`: purpose, strict priority hierarchy, single-agent rule, QUICK/DEVELOPMENT/FULL modes, sequential milestones, bounded skill selection, simplicity, context and continuation, final verification.
- `.softmage/state.md` and `templates/state.md`: the specified compact state headings, no secrets.
- `playbooks/bug-fix/PLAYBOOK.md`: reproduce, root cause, minimal fix, regression checks, honest result.
- `playbooks/security-review/PLAYBOOK.md`: scoped review, data flows, auth, input validation, secrets, dependency risks, findings with Critical/High/Medium/Low/Informational severity, limitations.

**Exit check:** Required instruction priority is exact; workflows do not rely on delegation; state and playbooks have validation criteria.

## Milestone 3: Add project OpenCode configuration and lock

Create `opencode.jsonc` and `softmage.lock.json`.

- Use V2 schema/field names only.
- Set conservative shell defaults and explicit approvals/denials.
- Deny all subagent permission resources and add matching `tool.use` policy.
- Protect sensitive native read/edit paths and external-directory access as far as native APIs support.
- Deny identified delegation-dependent Superpowers skill IDs; allow only intended skills where verified.
- Include exact releases, commits, source URLs, install method, license and compatibility status in lockfile.
- Keep restrictions project-scoped unless the user/org supplies a managed-policy mechanism; state enforcement limits.

**Exit check:** OpenCode parses configuration; permissions/policies are behavior-tested against pinned V2; no unsupported configuration keys are claimed.

## Milestone 4: Implement the minimal Python CLI

Use Python 3.12 and standard library first. Create `pyproject.toml` plus focused modules only as behavior requires:

- `init`: create only missing files/directories; preserve existing content.
- `install`: prerequisites, source verification, backup, project-scoped setup, no unreviewed remote scripts.
- `doctor` and `doctor --json`: OS/Python/Git/OpenCode/config/skills/lock/policy/state checks with PASS/WARNING/FAIL/NOT CONFIGURED.
- `validate`: config syntax/schema compatibility, required files, pin/license data, priority text, policy and state/playbook shape.
- `status`: installed versions, state summary, health and issues.
- `benchmark`: orchestration/reporting only; no model routing.
- `uninstall --dry-run`: enumerate only SoftMage-managed changes; safe backups; preserve third-party/user content.

Likely files: `src/softmage/{__init__,cli,installer,doctor,validator,lockfile,report}.py`; add only if each has a clear responsibility. Use a venv; never alter system Python.

**Exit check:** Unit tests cover existing-file preservation, malformed config, missing prerequisites, idempotent init, backup behavior, path safety, and dry-run uninstall.

## Milestone 5: Install scripts and documentation needed by Phase 1

- Add `scripts/install.sh`, `scripts/doctor.sh`, and `scripts/uninstall.sh` as thin Python entry-point wrappers, not duplicate implementations.
- Document Ubuntu prerequisites, project-scoped config, security boundary and manual approval points.
- Make installer idempotent, dry-run capable, and backup-first.
- Do not create placeholder documentation or future adapter folders.

**Exit check:** Shell wrappers delegate to the CLI and fail clearly; clean install/uninstall rehearsal preserves user files.

## Milestone 6: Sequential integration verification

- Install exact pinned integrations only after the source review and on a disposable clean target environment.
- Confirm actual skill discovery and plugin logs; compare injected rules for duplication/conflict.
- Exercise no-subagent denial and skill denial; verify no child session was created.
- Test config precedence assumptions and document when a managed policy is necessary.
- Record evidence, untested paths, and compatibility status. Update `.softmage/state.md`.

**Exit check:** No claims of hard enforcement exceed tested boundary; remaining security and platform issues are visible.

## Explicitly deferred

Phase 2 security canary suite and ten-task benchmark; Phase 3 public-release materials and publishing; TypeScript plugin unless a missing native capability is demonstrated; all future integrations/platform adapters.

## Source spec

`SoftMage Master Development Prompt`, version 0.1, Sections 4–17. Research citations and assumptions are recorded in `AUDIT_REPORT.md`, `ARCHITECTURE.md`, `SECURITY_AUDIT.md`, `DEPENDENCY_AUDIT.md`, `COMPATIBILITY_REPORT.md`, and `BENCHMARK_PLAN.md`.
