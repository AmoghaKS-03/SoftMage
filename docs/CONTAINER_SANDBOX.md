# Container-first execution

## Status

SoftMage provides a standard-library container manager and a fail-closed
`softmage sandbox` command. Docker Desktop's Linux engine (Docker Engine
29.9.3) is now reachable from WSL through the existing `docker` group. Runtime
posture, synthetic-secret, and model-driven canaries passed with local,
digest-pinned BusyBox and OpenCode test images.

## Architecture and data flow

```text
Host project
    │
    ├─ copy to a mode-0700 disposable staging directory
    ├─ omit known secrets, symlinks, VCS metadata, and dependency caches
    ├─ reject inline credentials in opencode.json/jsonc
    │
    └─ container runtime mounts only the sanitized copy at /workspace
          ├─ root filesystem read-only
          ├─ /workspace writable; /tmp is a bounded tmpfs
          ├─ non-root UID/GID, all capabilities dropped
          ├─ no-new-privileges, PID/memory/CPU limits
          └─ network none unless bridge is explicitly selected

Command stdout/stderr → caller; container stopped/removed; staging copy deleted
```

OpenCode remains the sole agent and continues to select skills, reason, edit,
and verify. Run the OpenCode executable **inside** the pinned container image;
its native tools and shell then see only the staged workspace. For example:

```bash
softmage sandbox --check
softmage sandbox \
  --image registry.example/softmage-opencode@sha256:<64-hex-digest> \
  --path "$PWD" \
  --network none \
  -- opencode run "Run the project tests and summarize the result"
```

The image must already be present locally and be pinned by digest;
`--pull=never` prevents implicit pulls. It must contain OpenCode, the project's
required language runtimes, and test tools. The manager never mounts the
Docker socket, host home, SSH/AWS directories, or host OpenCode data. It passes
no host environment variables into the container. The writable staged copy is
disposable: changes are discarded after the command. Review and transfer
desired changes through a separate, explicit workflow; SoftMage does not
automatically copy agent output back to the host project.

## OpenCode credentials

OpenCode supports saved provider connections through `/connect` and
`opencode auth login`, provider API keys supplied through configured
environment variables, and provider settings. The provider documentation
describes `env`, `settings.apiKey`, and `{env:NAME}` references. `opencode
debug paths` reports the user's data directory; on this host it is
`/home/amogha/.local/share/opencode`. The `opencode auth --help` output warns
that `auth export` prints stored credentials.

The sandbox deliberately does **not** mount that data directory, copy
`auth.json`, accept arbitrary `--env` options, or pass provider keys in command
arguments. Its temporary `HOME`/XDG paths are inside the container's tmpfs.
Staging rejects non-placeholder credential values in `opencode.json` and
`opencode.jsonc`; environment/identity references are retained, but the
corresponding host variables are not passed to the container.

Consequently, hosted-model authentication is not yet integrated. Enabling
`--network bridge` only permits container networking; it does not supply
credentials. Passing an API key to the OpenCode process in the container
would also expose it to project code and shell child processes. Do not do so.
A future hosted-model integration needs a separately reviewed provider
credential broker that keeps keys on the host, restricts upstream destinations
and methods, and does not provide a raw key to the container. Until then, use
an approved local model reachable under an explicitly reviewed network
configuration, or run only non-model commands in the sandbox.

## Security settings

The manager uses an already-installed digest-pinned image and configures:

- a single writable bind mount: the sanitized copy at `/workspace`;
- a read-only container root and a bounded `/tmp` tmpfs;
- the invoking non-root UID/GID (root callers are mapped to a non-root ID;
  Podman uses `--userns=keep-id`);
- `--cap-drop=ALL` and `no-new-privileges`;
- private PID/IPC defaults, plus PID, memory, memory+swap, CPU, and execution
  time limits;
- `--network none` by default; `--network bridge` is explicit opt-in;
- no devices, host namespaces, extra mounts, Docker socket, or inherited
  host/provider environment;
- stop/remove in a `finally` path, captured command output, and a disposable
  staging directory. Output is not currently size-limited.

The staging filter excludes `.env`/`.env.*`, common credential directories and
files, private-key/certificate bundle suffixes, symlinks, `.git`, virtual
environments, and dependency trees. This is a conservative denylist, **not a
general secret scanner**. Review the staged source for unknown secrets before
running it. Files embedded elsewhere in project content may still be copied.

## Threat model and limitations

This reduces direct host-file exposure to untrusted project code by mounting a
sanitized copy rather than the source tree. It assumes a trustworthy, patched
container engine and kernel. Containers are not VMs: kernel/runtime escape,
daemon compromise, resource-exhaustion bugs, malicious images, and data
exfiltration over an explicitly enabled network remain risks. Docker daemon
administrative access is highly privileged even though the socket is not
mounted into the container. Bridge networking has no egress allowlist.

The single-agent rule is unchanged. Subagent denial remains an OpenCode
permission/policy control inside the container, not an independent host
security boundary. A child agent inherits only the same container view if
OpenCode executes it there; do not configure host-side delegation or a
host-side OpenCode server for untrusted work.

## Runtime support and prerequisites

- **Docker:** supported by the command adapter when a reachable Linux container
  engine is available. A Windows Docker Desktop CLI exposed in WSL without a
  working Linux engine is insufficient.
- **Podman:** supported by the command adapter when the Podman CLI and usable
  engine are available; rootless Podman is preferred where supported.
- **Other runtimes:** unsupported.
- Python 3.12; Docker Engine/Desktop Linux engine or Podman; a locally available
  digest-pinned image containing the task tools.

Check availability with `softmage sandbox --check` or `softmage doctor`.
Execution fails closed if no engine is usable, the image is absent, or
workspace staging detects inline OpenCode credentials. SoftMage never falls
back to host execution.

## Testing

Unit tests cover secret-path filtering, symlink omission, inline OpenCode
credential rejection, security flags, runtime-unavailable fail-closed
behavior, command output capture, and cleanup.

The container integration tests use only synthetic files and an unmounted
synthetic host sentinel. The base posture/canary tests need a local image with
`/bin/sh`, `grep`, `find`, and `awk`. The OpenCode canary additionally needs
Python 3 and OpenCode v2.6.0. Tests run when a usable engine and a local
digest-pinned base image are supplied:

```bash
SOFTMAGE_SANDBOX_TEST_IMAGE=busybox@sha256:fd7dc98638c8e305f4dc34e979f1c0fdfdcaeb0fbf8fcff77ae834b6da3d7e6e \
  python3.12 -m unittest discover -s tests -p 'test_sandbox.py' -v
```

Set `SOFTMAGE_SANDBOX_OPENCODE_TEST_IMAGE` to a separate digest-pinned image
containing Python 3 and OpenCode v2.6.0 to enable the model-driven canary. The
repository fixture combines the official `ghcr.io/anomalyco/opencode` v2.6.0
AMD64 image with a digest-pinned Python 3.12 Alpine AMD64 base; see
`tests/fixtures/opencode-canary-image/README.md` for the exact pins and build.

The live shell canary checks staged fake-secret files and an unmounted host
sentinel through direct reads, shell-glob expansion, broad `find` discovery,
`grep`, and shell execution. The separate model-driven OpenCode canary checks
native read/glob/grep/shell/subagent behavior against a loopback-only mock
provider. It uses a synthetic API key and no external network. These tests do
not establish container escape resistance.

## Mandatory sandbox execution (`softmage run`)

`softmage run` is the mandatory entry point for AI-driven software development.
It enforces that all agent execution happens inside a container through
`SandboxManager`, with no host-execution fallback:

```text
softmage run \
  --image <digest-pinned-image> \
  --path "$PWD" \
  "<task description>"
```

Behavior:

1. **Runtime verification first** — `detect_runtime()` is called before any
   staging. If no container engine is usable, the command fails immediately
   with no host execution.
2. **Sanitized staging** — `prepare_workspace()` copies the project into a
   disposable directory, omitting known secret paths, symlinks, VCS metadata,
   and dependency trees. Inline OpenCode credentials cause immediate failure.
3. **Container execution** — OpenCode runs inside the container via
   `SandboxManager.run_in_workspace()`. The container has no Docker socket, no
   host home mount, no real credentials, and no host environment variables.
   `--network none` is the default.
4. **Controlled sync** — changed or new files from the container workspace are
   copied back to the host project through a one-directional sync. Host files
   are never deleted. `opencode.jsonc` and cache/temporary patterns are
   skipped.
5. **Fail-closed** — if Docker is unavailable, the image is missing, or staging
   rejects the project, the command refuses to start.

The image must be a locally available, digest-pinned image containing OpenCode
and the project's required runtimes (`--pull=never` prevents implicit pulls).
Hosted-provider API keys are not mounted or forwarded; a separately reviewed
credential boundary is required for hosted model access inside the container.

## Security review

### Verified sandbox guarantees

- **Digest-pinned image required.** `SandboxConfig` rejects any image not pinned
  by a full sha256 digest (`re.fullmatch(r"(?:.+@sha256:|sha256:)[0-9a-f]{64}")`).
  `--pull=never` prevents implicit pulls; only locally present images may run.
- **Non-root execution.** `uid`/`gid` must be positive non-zero IDs; root
  (`uid=0`) is rejected. Containers run as `--user uid:gid`.
- **No Docker socket, no host credentials.** The container is created with a
  single bind mount (the sanitized workspace at `/workspace`). The Docker
  socket, host home, SSH/AWS directories, and provider credential stores are
  never mounted. No host environment variables are forwarded; only
  `HOME=/tmp` and isolated `XDG_*` paths are set inside the container.
- **Network disabled by default.** `--network none` is the default; bridge
  networking is explicit opt-in. `/tmp` is a `nosuid,nodev,noexec` tmpfs.
- **Resource limits enforced.** `--read-only`, `--cap-drop=ALL`,
  `no-new-privileges`, PID/memory/memory-swap/CPU limits, and a bounded tmpfs
  are applied on every container creation. Limits are validated by
  `SandboxConfig.__post_init__` and cannot be silently removed.
- **Fail-closed, no host fallback.** If the engine is unavailable, the image is
  missing, or staging rejects the project, the command refuses to start. There
  is no host-execution fallback path.
- **Container cleanup.** Containers are stopped and removed in a `finally` path,
  even on timeout or failure. No `softmage-*` containers remain after runs.

### Workspace synchronization security

`_sync_workspace()` copies changed or new files from the container workspace
back to the host project. It is one-directional: host files are never deleted.
The following protections are enforced:

- **Symlinks in the workspace are skipped.** `source.is_symlink()` causes
  symlinked entries to be omitted from sync.
- **Pre-existing host symlinks at the destination are not followed.** If a host
  file at the sync destination is a symlink (e.g., pointing outside the
  project), `destination.is_symlink()` causes the entry to be skipped rather
  than written through the symlink.
- **Special files are skipped.** FIFOs, device files, and sockets are not
  regular files (`source.is_file()` is False), so they are omitted from sync.
  This prevents blocking on FIFO reads and avoids reading unexpected device
  content.
- **Only approved regular files sync.** `opencode.jsonc` and cache/temporary
  patterns (`.pyc`, `__pycache__`, `.db`, `.log`, etc.) are excluded. Directory
  traversal via `../` is impossible because `source.relative_to(workspace)`
  always yields a path under the workspace root.

### Limitations of standalone host OpenCode

Running `opencode` directly on the host (outside `softmage run`) is outside
SoftMage's sandbox security guarantee. Host-mode OpenCode has direct host
filesystem and shell access. Project-level `opencode.jsonc` permissions and
policies (denials for `grep`, `glob`, `read:.`, `subagent`, `execute`, secret
paths) are configuration-level controls, not a trusted administrator boundary.
Higher-precedence configuration can change effective policy, and `--auto` can
approve shell requests that expose file contents. Sensitive project work must
be routed through `softmage run`.

### Out-of-scope risks

- Container/kernel escape, Docker daemon compromise, malicious images, and
  data exfiltration over an explicitly enabled network remain risks. Containers
  are not VMs.
- Hosted-provider credential brokering is not integrated; API keys are never
  forwarded to the container.
- Project-level OpenCode policy is not a host sandbox or managed-policy
  boundary.
