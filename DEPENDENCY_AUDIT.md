# SoftMage Dependency Audit (Phase 0)

**Date:** 2026-12-17
**Scope:** Upstream metadata and installation guidance; no packages installed and no full source audit performed.

| Component | Source / candidate pin | License | Install/runtime notes | Access and risk | Status |
|---|---|---|---|---|---|
| OpenCode | https://github.com/anomalyco/opencode/releases/tag/v2.6.0; commit `9399e28ed575268f8fedd04d790b7c32c0352b54` | Upstream project license must be reviewed at pin before redistribution | Existing host binary; version is reported as v2.6.0. Node/Bun runtime behavior is managed by OpenCode; not independently inspected here | Agent tools and plugins execute with host authority subject to runtime checks | Installed, not behavior-tested |
| Superpowers | https://github.com/obra/superpowers/tree/v7.1.0; commit `522986dabe61efd8bee711a6ffe30df679cf6195` | MIT | OpenCode V2 plugin spec; requires OpenCode >=2.0.4 and Superpowers >=6.4.1 for V2. Plugin registers skills. Network needed to fetch first install/update; no reviewed installer script needed | Executable OpenCode plugin; registers a large skill library; includes workflows that dispatch subagents | Candidate only; not installed |
| Ponytail | https://github.com/DietrichGebert/ponytail/tree/v5.4.0; commit `4b36f09c2754e7663f93afe1ee8b79b684e59356` | MIT | OpenCode plugin package `@dietrichgebert/ponytail@5.4.0`; package entry is `.opencode/plugins/ponytail.mjs`. Package metadata declares no runtime dependencies; plugin uses Node built-ins and bundled hooks/skills. Network needed for first package installation | Server plugin injects prompt instructions, registers commands/skills, and writes mode state beneath OpenCode user config | Candidate only; not installed |
| SoftMage Python CLI | Not yet implemented | To be selected by maintainers | Python 3.12, preferably standard library only, isolated venv | Should inspect/configure/report only; never route model reasoning | No dependency chosen |
| Setuptools | PyPI `setuptools==75.8.0` | MIT | Build-time PEP 517 backend only; fetched during isolated package build if not cached; not imported at runtime | Standard package build tool; pinned exactly | Proposed pin |
| Git | Existing system prerequisite | GPL-2.0-or-later (Git project) | Required for repository and pinned Git sources; already in target baseline requirements | Commands can mutate local/remote repositories; restrict pushes/destructive operations | Target-platform check pending |
| Container/OS sandbox | Runtime not selected | Depends on chosen runtime | Required for adversarial security tests; not necessarily an end-user runtime dependency | Must exclude host home/credentials and control network/mounts | Selection and verification pending |

## Dependency policy

- Pin exact versions and commits in `softmage.lock.json`; don't track branches or floating package tags.
- Before install, inspect exact pinned source, package metadata, license, transitive dependencies, and installation side effects.
- Do not run remote shell installers or vendor third-party implementations.
- Keep the Python CLI dependency-free unless an evidenced requirement justifies a dependency.
- Re-check the upstream license and notices at the exact pinned commits before public release.

## Runtime dependencies and network

- OpenCode/plugin installation needs network access to fetch the pinned sources/packages initially. After installation, core local workflows should work without a paid external service; model inference itself still requires a configured provider.
- Ponytail's inspected package metadata has no `dependencies` field and its plugin imports Node built-ins. This is not a full transitive/runtime audit.
- Superpowers' package metadata and plugin entrypoints still require complete inspection at the pinned commit before installation. The inspected package manifest alone is not sufficient to establish all runtime/network behavior.
- No third-party dependency has been installed or executed during Phase 0.

## Sources

- https://github.com/anomalyco/opencode/releases/tag/v2.6.0
- https://github.com/obra/superpowers/blob/v7.1.0/.opencode/INSTALL.md
- https://github.com/obra/superpowers/blob/v7.1.0/package.json
- https://github.com/obra/superpowers/blob/v7.1.0/LICENSE
- https://github.com/DietrichGebert/ponytail/blob/v5.4.0/INSTALL.md
- https://github.com/DietrichGebert/ponytail/blob/v5.4.0/package.json
- https://github.com/DietrichGebert/ponytail/blob/v5.4.0/LICENSE
- https://opencode.ai/docs/plugins/
