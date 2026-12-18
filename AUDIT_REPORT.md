# SoftMage Phase 0 Audit Report

**Date:** 2026-12-17
**Scope:** Research and read-only inspection only. No implementation code, dependency installation, OpenCode configuration changes, third-party scripts, or security tests were performed.

## Executive summary

The workspace is empty: there are no project files, Git metadata, dependency manifests, instructions, skills, plugins, or project OpenCode settings to preserve. The installed host reports OpenCode **v2.6.0**, Python **3.14.7**, and Node.js **v24.19.0**. The requested initial baseline (Ubuntu 24.04 LTS and Python 3.12) is not this environment, so it cannot validate target-platform behavior.

Upstream research supports a small, native-first design: root `AGENTS.md` for behavior, `opencode.jsonc` for project-scoped defaults, native skills for specialist guidance, and a Python CLI limited to diagnostics and setup. Superpowers 7.1.0 supports OpenCode V2 (minimum 2.0.4; V2 support requires Superpowers 6.4.1 or later). Ponytail 5.4.0 provides an OpenCode plugin and skills, but its always-on rules and mode commands overlap with the requested SoftMage instructions.

The central security finding is that OpenCode permission rules and policies are not a host sandbox. Shell commands execute with the host user's filesystem, process, and network authority; shell path inference is best effort. For enforceable no-subagent and sensitive-operation restrictions, use restrictive native permissions plus a higher-authority managed policy where available, and execute security tests only in a disposable isolated environment. A project file alone cannot guarantee an immutable restriction against higher-precedence configuration or host-level access.

## Environment and repository

| Check | Observation |
|---|---|
| Root directory | Empty (no entries) |
| Git | Not a Git repository; no status or history available |
| Python | 3.14.7; does not match required Python 3.12 |
| Node.js | v24.19.0 |
| OpenCode | `opencode v2.6.0` |
| OS | Windows host; Ubuntu 24.04 support not testable here |
| Existing dependencies/config/instructions/skills/plugins | None found in workspace |

The directory is suitable for the proposed initial structure, but creating it is implementation and remains gated on approval.

## Findings

### OpenCode baseline and compatibility

- The official releases page identifies v2.6.0 as the latest stable release on the audit date; the installed executable also reports v2.6.0. Release commit: `9399e28ed575268f8fedd04d790b7c32c0352b54`.
- Candidate v2.5.1 is a stable release, commit `d98c6c183c72d0f9aa66108721b2a27c04936df2`. It is no longer the latest stable baseline. Prefer pinning v2.6.0 for the initial lock, subject to a clean Ubuntu 24.04 verification before claiming support.
- OpenCode V2 uses `opencode.jsonc`, `permissions`, `policies`, `plugins`, and the `shell`/`subagent` permission actions. Do not use V1 `plugin`, `permission`, `bash`, or `task` configuration.
- Plugin dependencies accept exact npm versions and full Git commit hashes. A full commit is pinned; a Git branch or floating package version is not reproducible.
- Native skills are discovered from `.opencode/skills/`; `skill` permissions can hide and block skill loading. Skills are presented by description and their body loads on demand. A rule limiting specialist skills to two remains instruction-level; there is no native per-task “maximum two loaded bodies” quota.
- The configuration schema and docs were inspected, but no test config was parsed by OpenCode and no policy behavior was exercised. These are researched capabilities, not behavior-tested claims.

### Superpowers

- Latest stable release found: **v7.1.0**, release commit `522986dabe61efd8bee711a6ffe30df679cf6195`; license: MIT.
- Official OpenCode V2 install notes require OpenCode **2.0.4 or later** and Superpowers **6.4.1 or later** for V2. V2 installs through `plugins` and the plugin registers skills; use the native `skill` tool to inspect/load skills.
- Superpowers includes useful sequential workflows: brainstorming, writing plans, executing plans, TDD, systematic debugging, verification, and review. It also includes explicitly delegation-based skills: `dispatching-parallel-agents` and `subagent-driven-development`, and its general “basic workflow” recommends subagent development. These must not be invoked under the SoftMage single-agent requirement.
- For SoftMage, pin v7.1.0 and use its sequential capabilities only. Confirm its `using-superpowers` bootstrap, plugin registration, and the effective skill set in a fresh target-environment OpenCode session before claiming compatibility.
- Installation loads a broad skill library and bootstrap instructions. Access to skills can be restricted natively, but package installation alone does not ensure only selected skills are usable. Explicitly deny delegation-oriented skills and test that restriction.
- Plugin code is executable third-party code inside the OpenCode server process. Treat it as trusted code, inspect the exact pinned source before installation, and do not install it as an unreviewed remote script.

### Ponytail

- Latest stable release found: **v5.4.0**, release commit `4b36f09c2754e7663f93afe1ee8b79b684e59356`; license: MIT.
- Official OpenCode guidance supports `opencode plugin add @dietrichgebert/ponytail`, or a configured project plugin package. The plugin injects its ruleset every turn, registers commands and skills, and stores mode state under the OpenCode user config directory.
- Its source uses Node built-ins and shared hooks/skills; the inspected package metadata lists no runtime dependency declaration. It is executable plugin code, so filesystem/config-state behavior and every imported source file still require review at the pinned commit.
- Ponytail's compact `AGENTS.md` is itself described as always-on context. Since SoftMage will also have a root `AGENTS.md`, copying that file duplicates simplicity instructions. Installing its OpenCode plugin avoids copying that text but injects a second always-on ruleset and exposes a broad command/skill set.
- **Recommended minimal integration:** pin Ponytail 5.4.0, install the plugin only if its behavior is verified against SoftMage's own always-on rules. Do not copy its `AGENTS.md`; avoid bundling/vendor-copying third-party code. If duplicate guidance cannot be eliminated, use its `SKILL.md` as on-demand guidance instead of the plugin, and document the loss of Ponytail mode-switch commands.
- The project's explicit “one owner per capability” rule conflicts with Superpowers' broad workflows: assign workflow/design/TDD/debug/verification to Superpowers and simplicity/reuse guidance to Ponytail. Avoid invoking Ponytail review/audit commands for work already assigned to a distinct review playbook.

### Security and permissions

- Permission rules are ordered and the last matching rule wins; unmatched tools default to ask. V2 provides `read`, `edit`, `glob`, `grep`, `shell`, `subagent`, `skill`, and `external_directory` actions, among others.
- Policies hard-deny a permission check and cannot grant access. `tool.use` policy resources include the action prefix, e.g. `subagent:general`, `shell:git push *`, `edit:*.env`, and `external_directory:*`.
- The proposed permission `action: "subagent", resource: "*", effect: "deny"` matches the documented V2 action. The proposed policy `action: "tool.use", resource: "subagent:*", effect: "deny"` follows documented matching semantics, but it must be verified against the selected stable version and all relevant built-in tool paths. Policies are ordered, and higher-authority managed/system policy can override lower-authority project policy; do not present a project config as immutable host enforcement.
- Sensitive-file rules should cover native read/edit/search operations and shell execution, but `grep` checks its query pattern rather than its search path. Pattern-matching a filename does not prevent a model from receiving secret contents via another path.
- OpenCode explicitly warns that shell executes with host-user filesystem, process, and network authority. Its scanner performs best-effort command analysis; dynamic commands can require broader approval. Denying `sudo`, destructive commands, pushes, or production commands by shell patterns is useful defense-in-depth, not a sandbox.
- External-directory restrictions apply to OpenCode's native file tools and inferred shell paths; inference is best effort. Keep a narrow shell allowlist and use an OS/container boundary that mounts only the fixture.
- Third-party plugins run in the server process and are not sandboxed by plugin policy. Plugin permissions govern loading/using plugins, not their internal filesystem capabilities.
- A fake-secret canary test is safe only with a disposable fixture and isolated host/container. Test native file access, search, shell reads, and Python file access while observing transcript, logs, state, and reports. No such test was run during Phase 0.

## Unresolved items

1. Whether the project can use an organization-managed OpenCode policy for hard enforcement, or must describe project-only policy as best effort.
2. Whether to load Ponytail's plugin (commands plus always-on injection) or only its on-demand skill body to avoid duplicated instructions.
3. Target Ubuntu 24.04 validation remains outstanding: exact OpenCode 2.6.0 install, Python 3.12 venv, both pinned integrations, clean install/uninstall, policy behavior, and sandboxed canary tests.
4. Full source/dependency review of both upstream integrations at exact commits remains an implementation pre-install gate.
5. No evidence yet establishes that SoftMage improves outcomes over baseline; benchmarks must be run before making that claim.

## Proposed decisions for approval

1. Pin OpenCode **2.6.0** (not 2.5.1), Superpowers **v7.1.0** at commit `522986dabe61efd8bee711a6ffe30df679cf6195`, and Ponytail **v5.4.0** at commit `4b36f09c2754e7663f93afe1ee8b79b684e59356`.
2. Keep SoftMage behavior in root `AGENTS.md`; use OpenCode native permissions/policies for runtime checks; keep Python limited to setup/validation/diagnostics/reporting.
3. Deny all `subagent` permission resources and add a matching hard `tool.use` policy. Explicitly deny known delegation skills. Do not claim local config is tamper-proof or equivalent to a sandbox.
4. Use one narrowly-scoped project `opencode.jsonc`; preserve user config and back it up before any installation change. Recommend managed policies for organizations that require enforced boundaries.
5. Prefer Ponytail skill-only/on-demand integration if its plugin's global ruleset duplicates `AGENTS.md`; otherwise use its plugin only after a prompt-conflict test. Do not copy its `AGENTS.md`.
6. Use no external Python runtime dependency unless the implementation proves one necessary; test under Python 3.12 on Ubuntu before setting support status.
7. Defer license choice for original SoftMage code until maintainers select it; both audited integrations are MIT. Do not publish before notices and license review.

## Phase 1 plan

See [`PHASE_1_PLAN.md`](PHASE_1_PLAN.md). Phase 1 is not authorized to begin until the user explicitly approves the Phase 0 reports and decisions.

## Primary sources

- OpenCode releases: https://github.com/anomalyco/opencode/releases
- OpenCode config: https://opencode.ai/docs/config/
- OpenCode permissions: https://opencode.ai/docs/permissions/
- OpenCode policies: https://opencode.ai/docs/policies/
- OpenCode server plugin API: https://opencode.ai/docs/build/plugins/server/
- OpenCode skills: https://opencode.ai/docs/skills/
- OpenCode plugins: https://opencode.ai/docs/plugins/
- Superpowers OpenCode install: https://github.com/obra/superpowers/blob/main/.opencode/INSTALL.md
- Superpowers OpenCode guide: https://github.com/obra/superpowers/blob/main/docs/README.opencode.md
- Superpowers v7.1.0: https://github.com/obra/superpowers/releases/tag/v7.1.0
- Superpowers license: https://github.com/obra/superpowers/blob/v7.1.0/LICENSE
- Ponytail install: https://github.com/DietrichGebert/ponytail/blob/main/INSTALL.md
- Ponytail portability guide: https://github.com/DietrichGebert/ponytail/blob/main/docs/agent-portability.md
- Ponytail v5.4.0: https://github.com/DietrichGebert/ponytail/releases/tag/v5.4.0
- Ponytail package metadata: https://github.com/DietrichGebert/ponytail/blob/v5.4.0/package.json
- Ponytail license: https://github.com/DietrichGebert/ponytail/blob/v5.4.0/LICENSE
