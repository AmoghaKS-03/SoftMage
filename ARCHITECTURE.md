# SoftMage Architecture (Phase 0 proposal)

**Status:** Proposed; implementation is gated on user approval.
**Date:** 2026-12-17

## Goals

Provide a lightweight, local-first engineering framework for one OpenCode V2 agent. Agent behavior belongs in `AGENTS.md`; runtime access rules belong in OpenCode permissions/policies; specialist procedures belong in native skills/playbooks; Python manages installation, validation, diagnostics, and reports only.

## Component boundaries

| Component | Role | Must not do |
|---|---|---|
| Root `AGENTS.md` | Task modes, priorities, sequential workflow, skill guidance, project continuation | Claim to enforce host security; implement model reasoning in Python |
| Project `opencode.jsonc` | Project-level OpenCode permissions, policies, and pinned plugin configuration | Replace global/user configuration or claim organization-level authority |
| Native skills | On-demand specialist guidance | Load the complete Superpowers library automatically |
| `playbooks/` | Two project-specific workflows: bug fix and security review | Duplicate Ponytail's general simplicity rules |
| `softmage.lock.json` | Exact OpenCode and integration versions, commits, license and compatibility metadata | Float to latest |
| Python CLI | `init`, installation, diagnostics, validation, status, benchmark orchestration, safe uninstall, and fail-closed container launch | Route tasks, classify prompts, select skills, or reason for the agent |
| `.softmage/state.md` | Compact verified continuation state | Store secrets or transcript dumps |
| OpenCode plugin(s) | Use upstream features only where needed | Implement a custom TypeScript plugin absent a proven capability gap |

## Data and control flow

```text
User request
    │
    ├─ OpenCode runtime permissions / policy checks
    ├─ AGENTS.md classifies task and guides sequential behavior
    ├─ Agent loads relevant skill/playbook bodies on demand
    ├─ Agent inspects, plans, edits, and verifies project files
    └─ Agent updates .softmage/state.md when warranted

softmage CLI ── checks/configures installation and reports health
             └─ does not participate in the model's reasoning path
```

## Integration proposal

- Superpowers v7.1.0: sequential brainstorming, planning, TDD, debugging, and verification workflows. Explicitly prohibit delegation-dependent workflows; runtime skill denial should complement the instruction.
- Ponytail v5.4.0: simplicity/reuse guidance only. Prefer its on-demand skill over a plugin if always-on injection duplicates `AGENTS.md`; if the plugin is chosen, verify that instructions do not conflict.
- Use the OpenCode V2 config and native skill discovery/permissions. Avoid adapters, bundled upstream source, custom orchestration, and a custom plugin unless later evidence shows native features are insufficient.

## Security boundary

OpenCode permissions and policies gate tools, not arbitrary process behavior. A project-level config is not a trusted administrator boundary; higher-precedence configuration can change effective policy. Shell and plugins inherit host-user authority. A container/OS sandbox is therefore required for adversarial security testing and recommended for untrusted repositories.

### Container-first execution (Phase 1.5)

`softmage sandbox` runs an explicit command in a disposable container from a
digest-pinned, already-local image. It stages a copy of the project, excludes
known credential paths and symlinks, rejects inline credentials in
`opencode.json`/`opencode.jsonc`, and mounts only that copy. The container uses
a non-root user, read-only root, dropped capabilities, no-new-privileges,
resource limits, and no network by default. There is no host execution
fallback, host OpenCode auth mount, Docker socket mount, or provider environment
forwarding.

This adapter is implemented but has not been integration-tested against a
working engine in the current WSL2 environment. Container use does not make
OpenCode hosted-provider credentials safe to pass through to project code;
credential brokering remains out of scope. See
[`docs/CONTAINER_SANDBOX.md`](docs/CONTAINER_SANDBOX.md) for its threat model,
runtime prerequisites, and canary status.

## Target structure

The empty workspace can use the requested canonical `src/softmage`, `.softmage`, `playbooks`, `templates`, `scripts`, `docs`, and `tests` structure. Create only files with defined v0.1 behavior; defer future adapters and empty placeholder directories.

## Constraints

- Initial declared support: Ubuntu 24.04 LTS, Python 3.12, OpenCode V2 exact pin.
- One AI agent; no subagents or AI parallel workers.
- Python standard library first; isolated virtual environment; never alter system Python.
- Preserve existing user configuration and files; project-scoped setup by default.
- No mandatory paid memory or external service.
- Do not claim security enforcement, compatibility, or benchmark improvement without test evidence.

## Sources

- https://opencode.ai/docs/config/
- https://opencode.ai/docs/permissions/
- https://opencode.ai/docs/policies/
- https://opencode.ai/docs/skills/
- https://opencode.ai/docs/plugins/
- https://opencode.ai/docs/build/plugins/server/
