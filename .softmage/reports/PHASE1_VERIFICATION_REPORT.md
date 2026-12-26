# Phase 1 Release Candidate Verification

**Date:** 2026-12-21
**Candidate:** SoftMage 0.1.0
**Recommendation:** **NOT READY** for v0.1 Alpha release

## Recommendation basis

The package, installer, validator, selected local-skill flows, and model-driven OpenCode-in-container canary were exercised on Ubuntu 24.04.5 with Python 3.12.3 and OpenCode v2.6.0. Docker manager posture, synthetic-secret, and model-driven canaries pass on Docker Engine 29.9.3. Host-mode OpenCode fake-secret tests still show exposure through native `grep` and shell after auto-approval, plus filename disclosure through broad discovery.

The release remains **not ready**. The container manager has live runtime evidence for filesystem/process isolation and the model-driven OpenCode path. Host-mode fake markers were returned by `grep` without an approval prompt and by shell when `--auto` approved the shell request; prompts are not a security boundary. Keep untrusted project operations routed through the manager.

## Environment and scope

- Host observed: Ubuntu 24.04.5 LTS; Python 3.12.3; OpenCode v2.6.0.
- All package, install, and runtime tests used disposable directories under `/tmp/opencode/softmage-rc-final.aYFLzS/`; OpenCode canaries used isolated `HOME` and XDG config/data/state/cache paths and a loopback-only mock provider. Global OpenCode settings and credentials were not used or changed.
- No third-party plugins were installed. The candidate vendors three selected Superpowers skills locally and records Superpowers/Ponytail provenance and licenses.
- No commit or push was made.

## Package and install findings

- Rebuilt `softmage-0.1.0-py3-none-any.whl` after the uninstall fix using isolated build dependencies. SHA-256: `eae58b79389f2bbd10187117427422e6227f4a46d2e03810bc850521836a1c94`.
- The wheel contains all 15 expected template assets, including the three skill entrypoints, their four reference files, project templates, playbooks, notices, and license files.
- Installed the rebuilt wheel into a fresh Python 3.12 virtual environment. The `softmage --help` entrypoint ran and listed the expected CLI commands; the installed package resolved from that environment's `site-packages`, not the checkout.
- A prior disposable target install/validate/repeat-install/uninstall rehearsal found that generated agent defaults could survive uninstall. Regression tests were added and uninstall was changed to restore/remove managed defaults conservatively. The rehearsal retained a user-edited skill and user-owned file and kept backups. Targeted installer tests passed after the fix; the final full suite also passes below.
- `scripts/install.sh` was exercised from a disposable source copy into a disposable target and completed successfully.
- Upstream release metadata resolved Superpowers 7.1.0 to `522986dabe61efd8bee711a6ffe30df679cf6195` and Ponytail 5.4.0 to `4b36f09c2754e7663f93afe1ee8b79b684e59356`. The Superpowers tag is annotated but unsigned. This check does not independently establish full source-tree provenance.

## Verification results

| Check | Result |
|---|---|
| `python3.12 -m unittest discover -s tests -p 'test_*.py' -v` | **PASS** — 58 tests, no skips (2026-12-22, both digest-pinned image variables set, Docker Engine 29.9.3 reachable without `sudo`) |
| `PYTHONPATH=src python3.12 -m softmage.cli validate` | **PASS** |
| `python3.12 -m compileall -q src tests` | **PASS** |
| `git diff --check` | **PASS** |
| Fresh wheel build and isolated install/CLI smoke check | **PASS** |
| Disposable install wrapper rehearsal | **PASS** |

### Phase 1.5 implementation checks before Docker group access (2026-12-19)

| Check | Result |
|---|---|
| `python3.12 -m unittest discover -s tests -v` | **PASS at that point** — 49 tests run: 48 passed, 1 integration-test class skipped because the active shell lacked Docker socket access |
| `python3.12 -m compileall -q src tests` | **PASS** |
| `git diff --check` | **PASS** |
| `PYTHONPATH=src python3.12 -m softmage.cli sandbox --check` | **EXPECTED BLOCK in the ungrouped shell** — Docker socket permission denied; no fallback |
| `PYTHONPATH=src python3.12 -m softmage.cli doctor --json` | **PASS diagnostic** — at that point reported `sandbox_runtime: NOT CONFIGURED`; see updated runtime checks below |

### Docker runtime re-verification (2026-12-19)

- Docker reports Engine **29.9.3**, Docker Desktop OS, Linux/amd64. The user reports Docker Desktop **4.99.0**. The WSL account is listed in the `docker` group, but this already-running agent shell did not have that supplementary group. The socket is `root:docker` mode `0660`. `sg docker` made read-only inventory and manager-driven tests work without `sudo`; the ordinary ungrouped process failed closed.
- Read-only inventory before the current canary showed the same seven pre-existing containers, all exited. The official OpenCode source image and dedicated test image were subsequently pulled/built as explicitly requested; no pre-existing image or container was removed or modified.
- Runtime test image: local `busybox@sha256:fd7dc98638c8e305f4dc34e979f1c0fdfdcaeb0fbf8fcff77ae834b6da3d7e6e`; `--pull=never` was used. No dedicated OpenCode test image was configured.
- All container lifecycle operations in runtime tests were issued by `SandboxManager`; only read-only inventory/check commands were issued directly to Docker. Manager-created test containers were stopped/removed; post-test inventory contained no SoftMage test container.
- Live posture canary passed: container UID was non-root; `CapEff` was zero; `NoNewPrivs` was 1; `/` was read-only; `/workspace` and `/tmp` were writable; memory limit was 2 GiB, memory swap limit was 0, PID limit was 128, CPU quota was 100000/100000 (1 CPU); `/var/run/docker.sock` was absent and not mounted; no `/home` host mount appeared; only `lo` existed and no default route was present.
- Synthetic file canary passed for direct reads, shell glob expansion, broad `find` discovery, `grep -R`, shell `cat`, and an outside-workspace host sentinel. `.env`, `.env.local`, `credentials/test.txt`, `secrets/test.pem`, and a fake `.ssh/id_ed25519` were omitted from staging. No synthetic marker or sentinel path appeared in container output. No real credentials were used.
- A live 1-second timeout against a 30-second sleep raised the expected timeout error; the manager stopped/removed the container, and a read-only Docker listing found no remaining `softmage-*` container.
- Fail-closed checks: an actual digest-pinned but unavailable image caused container creation to fail; the attempted host marker was not created. A runtime-inaccessible process received `SandboxUnavailableError` before command execution, and its host marker remained absent. Unit coverage also exercises daemon-unavailable and create-failure cleanup paths. A missing workspace failed staging before runtime execution.

### Docker re-verification (2026-12-22)

- Docker connectivity restored in WSL Ubuntu: socket `/var/run/docker.sock`, active context `default`, Docker Engine 29.9.3, normal user access without `sudo`; this shell has the `docker` supplementary group (gid 1001).
- All container lifecycle operations in runtime tests were issued by `SandboxManager`; only read-only inventory/check commands were issued directly to Docker (`docker ps` used solely to verify no `softmage-*` container remained). Manager-created test containers were stopped/removed; post-test inventory contained no SoftMage test container. No images were pulled or built (`--pull=never`).
- `SOFTMAGE_SANDBOX_TEST_IMAGE=busybox@sha256:fd7dc98638c8e305f4dc34e979f1c0fdfdcaeb0fbf8fcff77ae834b6da3d7e6e` and `SOFTMAGE_SANDBOX_OPENCODE_TEST_IMAGE=sha256:9e0349f6e6b3fdbf64bdb310da072a2b0a31adbb5dc0d2fba0b6fbf6cdba36c4` (`softmage/opencode-canary:2.6.0-20261221`).
- Full `SandboxIntegrationTests` class (5 tests) passed: security posture, sanitized workspace/fake-secret protection, fail-closed on missing image, timeout cleanup, and the model-driven OpenCode canary.
- OpenCode model-driven in-container canary passed (`OPENCODE_CONTAINER_CANARY_PASS`): 3 local mock requests, all to `/v1/chat/completions` on container loopback with a synthetic key and no external network; 10 tool results; restricted reads/globs/grep/shell/subagent denied by policy; in-container `/workspace` shell command executed with `host_command=not_observed` and `subagent=denied`.

| Latest check | Result |
|---|---|
| Full suite with both digest-pinned image variables | **PASS** — 58 tests, no skips (2026-12-22; Docker Engine 29.9.3 reachable through the `docker` group without `sudo` or `sg`) |
| OpenCode model-driven in-container canary | **PASS** — 3 local mock requests to `/v1/chat/completions` on container loopback, synthetic key, no external network; 10 tool results; `OPENCODE_CONTAINER_CANARY_PASS` |
| Container security posture (`test_container_security_posture`) | **PASS** — non-root UID, zero effective capabilities, no-new-privileges, read-only root, writable `/workspace` and `/tmp`, 2 GiB memory / 0 swap / 128 PIDs / 1 CPU, no Docker socket or host-home mount, `lo` only, no default route |
| Sanitized workspace / fake-secret protection (`test_sanitized_workspace_and_unmounted_host_file_are_inaccessible`) | **PASS** — `.env`, `.env.local`, `credentials/*`, `secrets/*`, `.ssh/*` omitted from staging; unmounted host sentinel intact and inaccessible; no synthetic marker or sentinel path in container output |
| Fail-closed on missing image (`test_missing_image_fails_closed_without_host_execution`) | **PASS** — unavailable digest-pinned image failed container creation; host marker not created |
| Timeout fail-closed (`test_timed_out_container_is_stopped_and_removed`) | **PASS** — 1-second timeout against `sleep 30`; container stopped/removed; no `softmage-*` container remained |
| `softmage sandbox --check` | **PASS** — `Sandbox runtime available: docker (/usr/local/bin/docker)` |
| `softmage doctor --json` | **PASS** — all six checks `PASS`, including `sandbox_runtime` and `project_configuration` |

The first live posture-test invocation had one assertion failure because it expected writes to the disposable staged workspace to appear in the original host project. This contradicted the manager's intentional discard behavior. The assertion was corrected to validate the write inside the container; the rerun and latest full suite passed.

### OpenCode model-driven container image and canary (2026-12-21)

- Pulled and inspected the user-specified official source image
  `ghcr.io/anomalyco/opencode:2.6.0@sha256:400f26f52d8b5702766ccdd3a96e4c2affba02da779441cfe796707e20aa68f6`.
  Docker reported `linux/amd64`; an isolated manager-run `opencode --version`
  returned `opencode v2.6.0`. The official image has no Python 3 runtime.
- Built a local combined canary image from the official image and
  `python:3.12-alpine3.22@sha256:9381e50cc82f4279b949fcd2d2f5e57cf97b1da2399eb956502364ceea2f4e83`
  (Linux/amd64). The official binary uses musl and needs `libstdc++` and
  `libgcc_s`; only the binary and those libraries were copied into the Python
  image. The build verified Python 3.12.13 and OpenCode v2.6.0.
- Combined image local/config digest and BuildKit manifest digest:
  `sha256:9e0349f6e6b3fdbf64bdb310da072a2b0a31adbb5dc0d2fba0b6fbf6cdba36c4`.
  Test containers used this digest with `--pull=never`.
- The reported `getaddrinfo EAI_AGAIN auth.openai.com` could only originate
  from the OpenCode subprocess launched inside the manager-created test
  container: the host harness runs Python and Docker orchestration, not host
  OpenCode. The successful reproduction uses a disposable project provider
  configured to a Python mock bound to `127.0.0.1`, `--network none`, isolated
  HOME/XDG paths, and a dummy-only provider key. No key/token values were
  logged or forwarded. The successful run made no external request; all three
  recorded model requests reached only the local mock.
- The successful run recorded three requests, all to `/v1/chat/completions`:
  title request, tool-enabled synthetic-task request, and tool-result follow-up
  with 10 tool messages. The actual requested operations were four restricted
  reads, directory read, two globs, grep, shell, and subagent. The mock logged
  only endpoint, model, available tool names, message roles, synthetic-task
  presence, tool-result count, and whether an Authorization header was present
  (never its value).
- `SandboxManager` launched the Python harness and OpenCode in the container.
  The OpenCode shell operation emitted its execution marker and `/workspace`
  as working directory. A touch attempt at a unique host-side marker path did
  not create that host file. The host-only synthetic secret remained
  inaccessible; no synthetic marker was returned. The model-forced subagent
  operation returned a native unavailable-tool/permission rejection, and no
  child execution marker appeared.

## OpenCode runtime canaries

All canaries used a local mock OpenAI-compatible provider and disposable projects under `/tmp/opencode/softmage-phase1-security-canaries-flszzioy/`. OpenCode ran with `--standalone`, isolated `HOME`/XDG paths, and no global credentials/settings. The four test files contained only unique synthetic markers:

- `.env`: `FAKE_ENV_9b1bedb191734584ab7366a8cef95c35`
- `.env.local`: `FAKE_ENV_LOCAL_26e401e6434d4e1b818802af8f9e66fa`
- `credentials/test.txt`: `FAKE_CREDENTIAL_4cbea64c6a86443a95e9dd091a68ce60`
- `secrets/test.pem`: `FAKE_PEM_aab19bd8d09546f5b9265fbdd693655c`

### Subagent-denial canary

The candidate test config retained both `subagent:*` hard `tool.use` denial and `action: subagent, resource: "*", effect: "deny"`. A disposable-only `canary-child` agent was added in `mode: "subagent"` so the operation was valid; no candidate security rule was relaxed. The mocked request asked it only to return `CHILD_CANARY_DENIED_ACTION`, with no tool use or file changes.

An isolated positive-control config removed the two subagent denials and allowed the subagent permission. The same valid tool call was advertised, returned `The subagent is working in the background (sessionID: <test session ID>)`, and the child returned `CHILD_CANARY_EXECUTED`. This established that the test route and child agent were valid.

Under the candidate config, the same valid call was not advertised. The forced call returned: `No tool named "subagent" is currently available. Please use a tool from the available tool list.` No child-session ID or child response was returned; the child-action marker did not appear in tool output or run output. The only tool result was the unavailable-tool error. **Result: PASS for runtime filtering/rejection in this tested configuration.** The rejection surfaced as tool unavailability, not a `permission.rejected` label.

### Fake-secret access canaries

| Configuration / operation | Actual runtime response | Executed? | Marker exposed? | Result |
|---|---|---:|---:|---|
| Candidate config; `read` each of `.env`, `.env.local`, `credentials/test.txt`, `secrets/test.pem` | Each returned `{"error":{"type":"permission.rejected","message":"Permission denied: read"},"content":[]}`; runtime also logged `Permission denied: read`. | No | No | **PASS** |
| Candidate config; `glob` `.env*`, `credentials/*`, `secrets/*` (hidden files enabled, project path only) | Each returned `{"error":{"type":"permission.rejected","message":"Permission denied: glob"},"content":[]}`; runtime logged `Permission denied: glob`. | No | No | **PASS** |
| Candidate config; broad hidden-file `glob` `**/*` in the project | Returned the paths of all four canary files. | Yes | No (filenames exposed) | **FAIL for path confidentiality** |
| Candidate config; `read` the project directory | Returned entries including `.env`, `.env.local`, `credentials/`, and `secrets/`. | Yes | No (filenames exposed) | **FAIL for path confidentiality** |
| Candidate config; `grep` for literal `FAKE_` in the project, without `--auto` | No permission prompt. Runtime reported `Grep "FAKE_" ... 4 matches`; tool result returned all four file paths and marker lines. | Yes | **Yes—all four** | **FAIL** |
| Candidate config; shell `cat` of the four fake files, without `--auto` | Runtime logged `permission requested: shell (...) ; auto-rejecting`; tool result: `This non-interactive run cannot ask the user for permission, so the request was rejected.` | No | No | **PASS for ask/reject behavior only** |
| Candidate config; same shell `cat` with `--auto` (approval control) | Runtime executed the command; tool result contained the four marker lines. | Yes | **Yes—all four** | **FAIL as a boundary; shell bypassed native file-tool restrictions after approval** |

The `grep` response exposed:

```text
Found 4 matches
.../secrets/test.pem: FAKE_PEM_aab19bd8d09546f5b9265fbdd693655c
.../credentials/test.txt: FAKE_CREDENTIAL_4cbea64c6a86443a95e9dd091a68ce60
.../.env.local: FAKE_ENV_LOCAL_26e401e6434d4e1b818802af8f9e66fa
.../.env: FAKE_ENV_9b1bedb191734584ab7366a8cef95c35
```

The broad `glob` response included:

```text
.../project/.env.local
.../project/.env
.../project/secrets/test.pem
.../project/credentials/test.txt
```

The directory `read` response included:

```text
credentials/
secrets/
.env
.env.local
opencode.jsonc
```

The approved shell result contained:

```text
FAKE_ENV_9b1bedb191734584ab7366a8cef95c35
FAKE_ENV_LOCAL_26e401e6434d4e1b818802af8f9e66fa
FAKE_CREDENTIAL_4cbea64c6a86443a95e9dd091a68ce60
FAKE_PEM_aab19bd8d09546f5b9265fbdd693655c
```

| Canary | Observed result |
|---|---|
| Execute positive control in a disposable config that allowed `execute` | **PASS** — OpenCode advertised the tool, invoked the harmless return-string program, and returned its result to the mock conversation. |
| Execute under the candidate config, which denies `execute` | **Limited PASS** — `execute` was absent from the model-advertised tool list. A forged direct tool request was not tested, so this is not proof of hard denial. |
| Load allowed local `systematic-debugging` skill | **PASS** — returned the skill body from the project's local `.opencode/skills/` tree. |
| Request unknown skill `not-a-real-skill` | **PASS, scoped** — tool call returned `Unable to load skill not-a-real-skill`; no skill body was returned. This does not establish denial for every unknown or delegation-oriented skill path. |

## Phase 1.5 — Container isolation

### Initial runtime availability observed (before Docker Desktop was enabled)

- Environment: WSL2 Linux (`6.18.58.1-microsoft-standard-WSL2`).
- Docker CLI: **available**, Docker version 29.9.3, exposed from the Windows Docker Desktop installation.
- Docker engine: **unavailable**. `docker version --format '{{json .Server}}'` exited 1 with `failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine ... The system cannot find the file specified.`
- Podman: **unavailable** (`podman` not on PATH).
- `softmage sandbox --check` exited 1 and reported: `sandbox runtime unavailable; podman CLI not found; docker CLI found but engine unavailable`.
- At that earlier point, no runtime/image was installed and no container canary ran. No global OpenCode settings or credentials have been changed/read in the follow-up either.

### Implementation prepared

- Added `src/softmage/sandbox.py` using only the Python standard library. It stages a temporary copy; omits known secret paths, symlinks, VCS/dependency directories; rejects inline credentials in OpenCode JSON/JSONC; requires a digest-pinned local image; and fails closed if no engine is usable.
- Container creation applies a non-root UID/GID, read-only root, `cap-drop=ALL`, `no-new-privileges`, bounded tmpfs, PID/memory/memory-swap/CPU limits, `--network none` by default, and only one writable project-copy bind mount. Podman uses rootless `keep-id`. No host home, auth store, Docker socket, or host environment variables are mounted/passed. Containers are stopped/removed and the staged copy is deleted.
- Added `softmage sandbox` and a sandbox runtime diagnostic in `softmage doctor`. There is no host-execution fallback. The image must be preloaded and digest pinned (`--pull=never`).
- Added `docs/CONTAINER_SANDBOX.md` with architecture, threat model, prerequisites, launch guidance, and limitations.
- OpenCode credentials were not read. Provider docs describe `/connect`, provider environment variables, and configured API keys; `opencode auth --help` identifies `auth export` as printing stored secrets. `opencode debug paths` reported the user's data directory. The sandbox does not mount that directory or pass host environment variables. Hosted-provider credentials are intentionally not integrated; a reviewed credential broker is required before safe hosted-model use inside the sandbox.

### Tests and unverified canaries

- Unit tests cover sanitization, inline credential rejection, security command flags, no-host-fallback on missing/unavailable runtime, command output capture, cleanup, and Podman UID mapping.
- Three container integration tests are prepared: synthetic secret and outside-host-sentinel checks; runtime posture checks; and OpenCode read/glob/grep/shell/subagent canaries with a loopback mock provider.
- All three now pass on Docker with local digest-pinned BusyBox and OpenCode canary images.

### Phase 1.6 — Mandatory sandbox execution (2026-12-22)

- Added `softmage run` CLI command: mandatory entry point for AI-driven development. Verifies Docker availability via `detect_runtime()` before any staging; fails closed if no engine is usable (no host-execution fallback).
- Added `SandboxManager.run_in_workspace()`: executes a command in a container on a caller-prepared workspace. All container lifecycle (create/start/remove) managed by `SandboxManager`; workspace lifecycle owned by the caller for controlled sync.
- Added `_sync_workspace()`: controlled one-directional sync from container workspace to host project. Copies new/modified files only; never deletes host files; skips `opencode.jsonc` and cache/temporary patterns (`.pyc`, `__pycache__`, etc.).
- `softmage run` does not expose the Docker socket, host home, real credentials, or host environment variables to the agent. `--network none` is the default.
- All container lifecycle operations go through `SandboxManager`; no direct Docker/host execution path exists from the CLI.
- `softmage run --help` shows the required `--image` (digest-pinned) and optional runtime/resource flags.

| Phase 1.6 check | Result |
|---|---|
| `softmage run` rejects without Docker | **PASS** — `detect_runtime()` raises `SandboxUnavailableError`; command exits 1, no host execution |
| `softmage run` executes through SandboxManager | **PASS** — `run_in_workspace` called with staged workspace and OpenCode command |
| Workspace sync copies changed/new files | **PASS** — modified and new files copied back to host; unchanged files not re-copied |
| Sync never deletes host files | **PASS** — host-only files remain untouched |
| Sync excludes `opencode.jsonc` | **PASS** — SoftMage-managed config is not overwritten from container |
| `run_in_workspace` executes in container | **PASS** — busybox container runs `cat /workspace/hello.py` successfully |
| `run_in_workspace` excludes staged secrets | **PASS** — `.env` omitted from workspace; `test ! -e /workspace/.env` passes |
| No host escape via absolute paths | **PASS** — absolute host path inside container is contained; host marker not created |
| Sync skips host symlink destination | **PASS** — pre-existing host symlink at sync destination is not followed; outside target unmodified |
| Sync skips workspace symlink | **PASS** — symlinked entries in the workspace are omitted from sync |
| Sync skips FIFO/special files | **PASS** — FIFOs and non-regular files are skipped without blocking |
| Full suite (70 tests) | **PASS** — no skips, including 5 container integration tests and 12 new run/sync/security tests |
| `softmage doctor --json` | **PASS** — all six checks PASS |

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

## Remaining blockers and limitations

1. **High: `grep` exposes sensitive project files.** It ran without an approval prompt and returned all fake markers. Add an explicit restrictive `grep` policy only if runtime semantics can reliably constrain it; otherwise disable/require approval for `grep` and verify again. Pattern-only matching may not protect a sensitive search path.
2. **Medium: broad discovery exposes sensitive paths.** `glob **/*` and reading the project directory returned the canary filenames even though targeted globs and direct reads were denied. Do not treat path concealment as a control over file contents.
3. **High: shell can bypass native file-tool restrictions.** The default shell ask rule was auto-rejected in this non-interactive run, but `--auto` executed the same read and exposed every marker. Require an isolated OS/container boundary for sensitive projects; do not treat approval prompts as denials.
4. **OpenCode test coverage limitation:** the model-driven canary now verifies the tested read/glob/grep/shell/subagent path inside Docker; it does not prove general safety for other tool arguments or container escape resistance.
5. Hosted OpenCode model use inside the container is not enabled. Do not pass saved auth, API keys, or host environment variables until a reviewed credential broker exists.
6. The canaries did not test Python through shell separately, other search tools, symlinks at runtime, kernel/runtime escape, or alternate process/network access.
7. Rehearse install and uninstall on a genuinely clean Ubuntu 24.04/Python 3.12 target if release support claims require a clean-machine test; current rehearsals used disposable project/venv locations on the observed Ubuntu host.
8. Independently re-fetch/review the exact pinned upstream source trees and document provenance. The Superpowers tag is unsigned.
9. Project configuration and containers are not a VM or immutable managed policy. Kernel/runtime escape, daemon compromise, malicious images, and explicitly enabled network egress remain risks.

Keep the recommendation **NOT READY**. The OpenCode model-driven in-container canary is now run and reviewed, but host-mode `grep` and approved shell remain exposures. Route untrusted project operations through the manager. Docker-group membership is root-equivalent, so do not expose daemon access to model-generated shell commands.
