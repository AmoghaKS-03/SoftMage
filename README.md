![SoftMage Banner](assets/images/banner.svg)

<div align="center">

<img src="assets/images/logo.svg" alt="SoftMage Logo" width="120" height="120"/>

# SoftMage

**Sandbox-first AI software engineering for OpenCode agents**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/)
[![OpenCode v2.6.0](https://img.shields.io/badge/OpenCode-v2.6.0-purple.svg)](https://opencode.ai/)
[![Docker](https://img.shields.io/badge/runtime-Docker-blue.svg)](https://www.docker.com/)
[![v0.1 Alpha](https://img.shields.io/badge/version-v0.1%20Alpha-orange.svg)](https://github.com/softmage/softmage/releases/tag/v0.1-alpha)

</div>

---

## 🛡️ Security Notice

> **SoftMage security guarantees apply only when using `softmage run`.**
>
> Running OpenCode directly on the host is **outside SoftMage's sandbox security boundary**. Host-mode OpenCode has direct host filesystem and shell access. Sensitive project work must be routed through `softmage run`, which executes the agent inside a constrained Docker container with **no host-execution fallback**.

---

## Introduction

SoftMage is a setup, diagnostics, and validation toolkit that makes **isolated container execution the mandatory default** for AI-driven software development. It stages a sanitized copy of your project, runs OpenCode inside a constrained Docker container, and synchronizes changed files back through a controlled one-directional sync — with no host-execution fallback.

Built for teams and individuals who want AI-assisted development without exposing their host filesystem, credentials, or Docker daemon to untrusted agent actions.

---

## ✨ Feature Showcase

| Feature | Description |
|---------|-------------|
| **Mandatory sandbox execution** | `softmage run` verifies Docker availability, stages a sanitized workspace, and launches OpenCode inside a container through `SandboxManager`. No host-execution fallback. |
| **Fail-closed by design** | If Docker is unavailable, the image is missing, or staging rejects the project, the command refuses to start — never falls back to host execution. |
| **Container isolation** | Non-root user, read-only root filesystem, dropped capabilities (`cap-drop=ALL`), `no-new-privileges`, PID/memory/CPU limits, `--network none` by default. |
| **No host exposure** | No Docker socket, host home directory, SSH/AWS directories, or real credentials mounted or forwarded into the container. |
| **Sanitized workspace staging** | Known secret paths (`.env`, `credentials/`, `secrets/`, `.ssh/`), symlinks, VCS metadata, and dependency trees are omitted. Inline OpenCode credentials cause immediate failure. |
| **Controlled workspace sync** | Changed or new files are copied back to the host one-directionally. Host files are never deleted; symlinks and special files are skipped; `opencode.jsonc` and cache patterns are excluded. |
| **Project-scoped OpenCode config** | Permissions and policies deny `grep`, `glob`, `read:.`, `subagent`, `execute`, and secret paths. Three vendored local Superpowers skills allowed; no third-party plugins. |
| **Diagnostics & validation** | `softmage doctor`, `softmage doctor --json`, `softmage validate`, `softmage sandbox --check`, `softmage status`. |

---

## Architecture

```mermaid
flowchart TD
    %% SoftMage Architecture - v0.1 Alpha

    subgraph User["👤 User / Developer"]
        U[Request: "softmage run --image <digest> '<task>'"]
    end

    subgraph CLI["🐍 SoftMage CLI (Python 3.12)"]
        R[Runtime Verification: detect_runtime()]:::verify
        S[Sanitized Staging: prepare_workspace()]:::stage
        M[Container Launch: SandboxManager]:::launch
        C[Workspace Sync: _sync_workspace()]:::sync
    end

    subgraph Container["📦 Docker Container (Isolated)"]
        O[OpenCode v2.6.0 Agent]:::agent
        W[/workspace - sanitized project copy]:::workspace
        N[network: none]:::network
        L[limits: CPU, memory, PIDs]:::limits
    end

    subgraph Host["🖥️ Host Project"]
        H[Host project files]:::host
        X[opencode.jsonc - security policies]:::policy
    end

    U -->|1. Verify Docker| R
    R -->|2. Stage workspace| S
    S -->|3. Launch agent| M
    M -->|4. Execute in container| O
    O -->|5. Read/Write| W
    W -->|6. Sync changes| C
    C -->|7. Write back| H

    X -.->|security policies| O

    classDef verify fill:#0a0f2a,stroke:#00f3ff,stroke-width:2px,color:#fff
    classDef stage fill:#0a0f2a,stroke:#a855f7,stroke-width:2px,color:#fff
    classDef launch fill:#0a0f2a,stroke:#00f3ff,stroke-width:2px,color:#fff
    classDef sync fill:#0a0f2a,stroke:#a855f7,stroke-width:2px,color:#fff
    classDef agent fill:#0a0f2a,stroke:#00f3ff,stroke-width:2px,color:#00f3ff
    classDef workspace fill:#0a0f2a,stroke:#a855f7,stroke-width:2px,color:#fff
    classDef network fill:#0a0f2a,stroke:#64748b,stroke-width:1px,color:#94a3b8
    classDef limits fill:#0a0f2a,stroke:#64748b,stroke-width:1px,color:#94a3b8
    classDef host fill:#0a0f2a,stroke:#a855f7,stroke-width:1px,color:#94a3b8
    classDef policy fill:#0a0f2a,stroke:#ef4444,stroke-width:1px,color:#fecaca
```

### Execution Workflow

```text
1. User runs:  softmage run --image <digest> "Run the tests"
2. SoftMage verifies Docker runtime is available (fail closed if not)
3. Project is staged into a sanitized disposable workspace
     ├─ Omit secrets, symlinks, VCS metadata, dependency trees
     ├─ Reject inline OpenCode credentials
     └─ Mount only sanitized copy at /workspace
4. OpenCode v2.6.0 launches inside container:
     ├─ Non-root UID/GID, read-only root
     ├─ cap-drop=ALL, no-new-privileges
     ├─ PID/memory/CPU limits, bounded /tmp tmpfs
     ├─ network none (no Docker socket, no host credentials)
     └─ Isolated HOME/XDG paths inside container tmpfs
5. Agent executes the task inside the container
6. Changed/new files sync back to host (one-directional)
7. Container is stopped and removed; staging directory deleted
```

---

## Installation

### Requirements

- Ubuntu 24.04 LTS
- Python 3.12
- OpenCode v2.6.0
- Docker Engine (Linux) or Podman, reachable without `sudo`
- A locally available, digest-pinned container image containing OpenCode and the project's required runtimes

### Install

```bash
# Clone the repository
git clone <repository-url>
cd SoftMage

# Create a virtual environment and install
python3.12 -m venv .venv
.venv/bin/pip install .

# Initialize and install project-scoped OpenCode configuration
.venv/bin/softmage init --path "$PWD"
.venv/bin/softmage install --path "$PWD"
```

### Quick Start

```bash
# 1. Verify the sandbox runtime is available
.venv/bin/softmage sandbox --check
# → Sandbox runtime available: docker (/usr/local/bin/docker)

# 2. Run an agent task inside the sandbox (mandatory)
.venv/bin/softmage run \
  --image softmage/opencode-canary:2.6.0-20261221 \
  --path "$PWD" \
  "Run the project tests and summarize the result"

# 3. Review synchronized changes in the host project
git diff

# 4. Validate the project configuration
.venv/bin/softmage validate --path "$PWD"
# → Validation passed.
```

---

## CLI Command Examples

```bash
# Show all available commands
softmage --help

# Verify Docker sandbox runtime
softmage sandbox --check

# Run full diagnostics (JSON output)
softmage doctor --json

# Validate project configuration
softmage validate --path "$PWD"

# Initialize SoftMage state
softmage init --path "$PWD"

# Install project-scoped OpenCode configuration
softmage install --path "$PWD"

# Run an agent task inside the sandbox (mandatory)
softmage run \
  --image <digest-pinned-image> \
  --path "$PWD" \
  "<task description>"

# Run with specific runtime and resource limits
softmage run \
  --image <digest-pinned-image> \
  --runtime docker \
  --network none \
  --cpus 1.0 \
  --memory 2g \
  --pids-limit 128 \
  --timeout 900 \
  --path "$PWD" \
  "<task description>"

# View run-specific help (includes security warning)
softmage run --help
```

**Example `softmage run --help` output:**

```text
usage: softmage run [-h] [--path PATH] --image IMAGE
                    [--runtime {auto,docker,podman}] [--network {none,bridge}]
                    [--cpus CPUS] [--memory MEMORY] [--pids-limit PIDS_LIMIT]
                    [--timeout TIMEOUT]
                    task [task ...]

positional arguments:
  task                  Task description for the agent

options:
  -h, --help            show this help message and exit
  --path PATH
  --image IMAGE
  --runtime {auto,docker,podman}
  --network {none,bridge}
  --cpus CPUS
  --memory MEMORY
  --pids-limit PIDS_LIMIT
  --timeout TIMEOUT

SECURITY: SoftMage security guarantees apply only when using `softmage run`.
Running OpenCode directly on the host is outside SoftMage's sandbox security
boundary. The container has no Docker socket, no host home mount, no real
credentials, and no host environment variables.
```

---

## Docker Sandbox & Security Architecture

### Container Configuration

The container is created with:

- **Single bind mount:** sanitized project copy at `/workspace` only
- **Read-only container root** and bounded `/tmp` tmpfs (`nosuid,nodev,noexec`)
- **Non-root UID/GID** (root callers rejected — `uid=0` invalid)
- **`--cap-drop=ALL`** and `--security-opt=no-new-privileges`
- **PID, memory, memory+swap, and CPU limits** (validated by `SandboxConfig`)
- **`--network none`** by default; bridge networking is explicit opt-in
- **No devices, host namespaces, extra mounts, Docker socket, or host environment variables**
- **Container stopped and removed** in a `finally` path, even on timeout/failure

### What Is NOT Exposed to the Agent

| Host Resource | Exposed to Container? |
|--------------|----------------------|
| Docker socket (`/var/run/docker.sock`) | ❌ No |
| Host home directory | ❌ No |
| SSH/AWS directories | ❌ No |
| Real credentials / API keys | ❌ No |
| Host environment variables | ❌ No |
| Host filesystem (outside `/workspace`) | ❌ No |
| Sanitized project copy at `/workspace` | ✅ Yes (writable) |

### Security Boundary

SoftMage is a **sandbox-first** AI software engineering assistant. Security guarantees apply to `softmage run` only:

- **`softmage run`**: All agent execution happens inside a constrained container through `SandboxManager`. No host-execution fallback. Host filesystem, Docker socket, and credentials are not exposed to the agent.
- **Standalone host-mode OpenCode**: Running `opencode` directly on the host is **outside SoftMage's security boundary**. Host-mode OpenCode has direct host filesystem and shell access. Project-level `opencode.jsonc` permissions and policies are configuration-level controls, not a trusted administrator boundary.
- **Docker daemon and kernel escape**: Containers are not VMs. Docker daemon compromise, kernel/runtime escape, malicious images, and data exfiltration over an explicitly enabled network remain risks. Docker daemon access is root-equivalent.
- **Hosted-provider credential brokering**: Not implemented. API keys and provider credentials are never mounted or forwarded into the container.

---

## Technology Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| Language | Python 3.12 | Core implementation (standard library only) |
| Container Runtime | Docker Engine / Podman | Isolated execution |
| Agent | OpenCode v2.6.0 | AI software engineering agent |
| Configuration | JSONC | Project-scoped OpenCode permissions & policies |
| Packaging | setuptools / wheel | Python package distribution |
| Skills | Superpowers (vendored) | systematic-debugging, test-driven-development, verification-before-completion |
| Guidance | Ponytail | Engineering principles (guidance only, not a plugin) |

---

## Roadmap

| Phase | Focus | Status |
|-------|-------|--------|
| **Phase 1 — Secure Foundation** | Container isolation, mandatory sandbox execution, fail-closed behavior, project-scoped OpenCode config | ✅ Complete (v0.1 Alpha) |
| **Phase 2** | Security canary suite, ten-task benchmark | ⏳ Deferred |
| **Phase 3** | Public-release materials and publishing | ⏳ Deferred |

v0.1 Alpha is a pre-release. Security guarantees apply to `softmage run` only. See [Security Notice](#-security-notice) and [Known Issues](#known-issues).

---

## Known Issues

- Host-mode OpenCode `grep`, broad discovery (`glob **/*`, directory read), and approved shell (`--auto`) can expose sensitive project files outside the container boundary.
- Container/kernel escape, Docker daemon compromise, malicious images, and explicitly enabled network egress remain risks (containers are not VMs).
- Hosted-provider API keys are not integrated; API keys are never forwarded to the container.
- Project-level OpenCode policy is not a host sandbox or managed-policy boundary.
- The sanitizer excludes known secret patterns but is not a general secret scanner.

---

## Contributing

SoftMage is a single-agent project following disciplined software engineering practices. Please see:

- `AGENTS.md` — project instructions, task modes, and operating rules
- `playbooks/bug-fix/PLAYBOOK.md` — bug fix workflow
- `playbooks/security-review/PLAYBOOK.md` — security review workflow
- `.softmage/state.md` — project continuation state

---

## License

MIT License. Third-party vendored content (Superpowers skills, Ponytail guidance) is attributed in `THIRD_PARTY_NOTICES.md` with full license texts in `licenses/`.

---

<div align="center">

**SoftMage v0.1 Alpha** · Sandbox-first AI software engineering

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/)
[![OpenCode v2.6.0](https://img.shields.io/badge/OpenCode-v2.6.0-purple.svg)](https://opencode.ai/)
[![Docker](https://img.shields.io/badge/runtime-Docker-blue.svg)](https://www.docker.com/)

</div>
