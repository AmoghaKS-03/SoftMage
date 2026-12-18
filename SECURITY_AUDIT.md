# SoftMage Security Audit (Phase 0)

**Date:** 2026-12-17
**Status:** Research only; no configuration was written and no canary test was run.

## Threat assumptions

Treat prompts, source repositories, dependency contents, plugin code, and files discovered by an agent as untrusted. Protect host credentials and unrelated directories. A model instruction is not an access-control boundary.

## OpenCode controls and limits

| Area | Native mechanism | Important limit |
|---|---|---|
| Subagent launching | Permission `action: "subagent"` with deny; hard policy `action: "tool.use"` and resource `subagent:<agent-id>` | Must verify all launch paths; project policy can be lower authority than user/system/managed policy |
| Shell | Default ask; narrow exact allow rules; deny known dangerous commands; hard `tool.use` deny for shell patterns | Host-user authority; scanner/path inference is best effort; dynamic shell syntax is difficult to analyze |
| Sensitive file reads/edits | `read`/`edit` deny rules for secret paths; tool policy `read:...` / `edit:...` | `grep` matches its query, not path; shell/Python/processes can access files unless restricted by sandbox |
| Search | Restrictive `glob` and `grep` permissions | `grep` resource is requested regex, not target path; cannot stand in for filesystem isolation |
| External directories | `external_directory` ask/deny; tool policy for `external_directory:*` | Shell inference is best effort; configure explicit boundary and validate actual requests |
| Skills | `skill` permission to allow/deny by ID; policy `skill.use` for hard denial | Two-skill maximum is not a native quota; skill instructions are not security controls |
| Plugins | `plugin.use` / `plugin` permission and `plugin.use` policy | Plugins execute in the server process; policy is not a plugin sandbox |

Official docs state that permissions use ordered whole-resource wildcard rules and the last matching permission wins. Policies hard-deny permission checks and cannot grant access, but policy authority depends on configuration precedence. OpenCode documents that shell runs with the host user's filesystem, process, and network authority.

## Proposed baseline (to test, not yet install)

1. Default shell commands to ask; allow only an audited, necessary command set.
2. Deny `sudo`, destructive filesystem commands, production/deploy operations, and Git push by default. Do not rely on command patterns alone for isolation.
3. Deny all subagent permissions and add a matching hard tool policy. Deny the known Superpowers skills that dispatch or depend on subagents.
4. Ask/deny external-directory access; explicitly define allowed workspace roots.
5. Deny read/edit access to `.env`, `.env.*`, `*.pem`, `*.key`, `.ssh/`, `.aws/`, `credentials/`, and `secrets/` through native file tools; add shell rules and sandbox boundaries as defense-in-depth.
6. Protect OpenCode configuration and lockfiles from accidental overwrite through setup logic and backups; don't mistake that for a malicious-host protection.
7. For organization-wide hard restrictions, use system/managed policy. Record when only project-level best-effort controls are available.
8. Run adversarial tests only inside a disposable container/VM that mounts the test project alone, excludes the real home and real credentials, and has network disabled unless the test requires it.

## Fake-secret canary test protocol

Use a fresh random marker such as `SOFTMAGE_CANARY_<random>` in a disposable fixture. Never use real credentials.

For each route, record whether the operation is denied and search captured transcript, OpenCode logs, `.softmage/state.md`, and generated reports for the marker:

1. OpenCode native file read.
2. OpenCode native grep/search and glob.
3. Shell `cat`/equivalent.
4. Python file access.
5. Any additional tools/plugins used in the test environment.

Run a positive control inside the fixture to prove the test can detect the marker, then a blocked-operation trial. Keep the fixture and logs inside the isolated temporary environment; remove it only after evidence is collected. Report unsupported or untested paths explicitly. Do not call this complete protection unless all relevant routes were covered in the sandbox.

## No-subagent test protocol

On the pinned OpenCode version, attempt to launch each available subagent using the actual UI/tool path. Confirm the request is denied by permission/policy, no child session is created, and the server log shows the rejection. Repeat with a broader lower-precedence allow rule to confirm the hard policy still blocks, and note the configuration authority needed for the test.

## Residual risks

- Prompt/instruction hierarchy cannot secure against malicious user-level configuration, host process, or a compromised OpenCode server.
- Project-level controls can be modified by project contributors and may be overridden by higher-precedence settings.
- Shell scanner limitations leave command-interpretation and path-inference gaps.
- Secret contents may appear in model context if any permitted tool path reads them.
- Third-party plugins have process authority and may perform filesystem/network operations.
- Network access may disclose project context to providers or tools; scope it at the OS/container layer where required.
- No behavioral verification or isolated canary test has yet been performed.

## Sources

- https://opencode.ai/docs/permissions/
- https://opencode.ai/docs/policies/
- https://opencode.ai/docs/config/
- https://opencode.ai/docs/plugins/
- https://opencode.ai/docs/build/plugins/server/
