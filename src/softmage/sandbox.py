"""Fail-closed container execution for disposable, sanitized project copies."""

from __future__ import annotations

import math
import os
import re
import shutil
import stat
import subprocess
import tempfile
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from softmage.jsonc import loads as load_jsonc


class SandboxError(RuntimeError):
    """Base exception for sandbox preparation and execution failures."""


class SandboxUnavailableError(SandboxError):
    """Raised when no configured container engine can run containers."""


@dataclass(frozen=True)
class SandboxRuntime:
    name: str
    executable: str


@dataclass(frozen=True)
class SandboxConfig:
    image: str
    runtime: str = "auto"
    network: str = "none"
    cpus: float = 1.0
    memory: str = "2g"
    pids_limit: int = 128
    timeout: int = 900
    tmp_size: str = "128m"
    uid: int = field(
        default_factory=lambda: (
            os.getuid() if hasattr(os, "getuid") and os.getuid() > 0 else 1000
        )
    )
    gid: int = field(
        default_factory=lambda: (
            os.getgid() if hasattr(os, "getgid") and os.getgid() > 0 else 1000
        )
    )

    def __post_init__(self) -> None:
        if not re.fullmatch(r"(?:.+@sha256:|sha256:)[0-9a-f]{64}", self.image):
            raise ValueError("sandbox image must be pinned by a sha256 digest")
        if self.runtime not in {"auto", "docker", "podman"}:
            raise ValueError("runtime must be auto, docker, or podman")
        if self.network not in {"none", "bridge"}:
            raise ValueError("network must be none or bridge")
        if not math.isfinite(self.cpus) or self.cpus <= 0:
            raise ValueError("cpus must be a positive finite number")
        if not re.fullmatch(r"[1-9][0-9]*(?:[kKmMgG])?", self.memory):
            raise ValueError("memory must be a positive size such as 512m or 2g")
        if self.pids_limit <= 0:
            raise ValueError("pids limit must be positive")
        if self.timeout <= 0:
            raise ValueError("timeout must be positive")
        if not re.fullmatch(r"[1-9][0-9]*(?:[kKmMgG])?", self.tmp_size):
            raise ValueError("tmp size must be a positive size such as 64m")
        if self.uid <= 0 or self.gid <= 0:
            raise ValueError("container user and group must be non-root IDs")


@dataclass(frozen=True)
class SandboxResult:
    returncode: int
    stdout: str
    stderr: str


_EXCLUDED_DIRECTORIES = {
    ".aws",
    ".git",
    ".gnupg",
    ".ssh",
    ".venv",
    "credentials",
    "node_modules",
    "secrets",
    "venv",
}
_EXCLUDED_BASENAMES = {
    ".netrc",
    ".npmrc",
    ".pypirc",
    "auth.json",
    "credentials.json",
    "id_rsa",
    "id_ed25519",
}
_EXCLUDED_SUFFIXES = {".key", ".pem", ".p12", ".pfx", ".p7b", ".p7c"}
_CREDENTIAL_KEYS = {
    "apikey",
    "accesstoken",
    "clientsecret",
    "password",
    "privatekey",
    "secret",
    "secretaccesskey",
    "token",
    "authorization",
}
_SAFE_CREDENTIAL_REFERENCE = re.compile(
    r"(?:Bearer\s+)?(?:\$\{[A-Za-z_][A-Za-z0-9_]*\}"
    r"|\{env:[A-Za-z_][A-Za-z0-9_]*\}"
    r"|\{identity:[A-Za-z0-9_.-]+\})"
)


def _excluded(path: Path, is_directory: bool) -> bool:
    name = path.name.lower()
    if is_directory and name in _EXCLUDED_DIRECTORIES:
        return True
    if name == ".env" or name.startswith(".env."):
        return True
    if name in _EXCLUDED_BASENAMES or path.suffix.lower() in _EXCLUDED_SUFFIXES:
        return True
    return False


def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
    except ValueError:
        return False
    return True


def _has_inline_credential(value: object) -> bool:
    if isinstance(value, dict):
        for key, item in value.items():
            normalized = re.sub(r"[^a-z]", "", str(key).lower())
            credential_key = normalized in _CREDENTIAL_KEYS or any(
                part in normalized
                for part in ("apikey", "secret", "password", "token", "authorization", "privatekey")
            )
            if credential_key and isinstance(item, str):
                if item and not _SAFE_CREDENTIAL_REFERENCE.fullmatch(item.strip()):
                    return True
            if _has_inline_credential(item):
                return True
    elif isinstance(value, list):
        return any(_has_inline_credential(item) for item in value)
    return False


def _source_files(source: Path) -> list[Path]:
    files: list[Path] = []
    for current, directories, filenames in os.walk(source, topdown=True, followlinks=False):
        current_path = Path(current)
        directories[:] = [
            name
            for name in directories
            if not (current_path / name).is_symlink()
            and not _excluded(current_path / name, is_directory=True)
        ]
        for name in filenames:
            candidate = current_path / name
            if candidate.is_symlink() or _excluded(candidate, is_directory=False):
                continue
            try:
                mode = candidate.stat(follow_symlinks=False).st_mode
            except OSError:
                continue
            if stat.S_ISREG(mode):
                files.append(candidate)
    return files


def prepare_workspace(source: Path, destination: Path) -> Path:
    """Copy a project into a disposable workspace, omitting known secret paths.

    Symlinks, special files, VCS metadata, common dependency trees, and known
    credential files/directories are not copied. The destination must not
    already exist and may not overlap the source tree.
    """

    source_path = Path(source)
    if source_path.is_symlink():
        raise ValueError("source workspace must not be a symlink")
    source_path = source_path.resolve(strict=True)
    if not source_path.is_dir():
        raise ValueError("source workspace must be a directory")

    home = Path.home().resolve()
    if source_path == home or _is_relative_to(home, source_path):
        raise ValueError("refusing to stage the home directory or a parent containing home")

    destination_path = Path(destination)
    if destination_path.exists() or destination_path.is_symlink():
        raise ValueError("workspace destination already exists")
    destination_parent = destination_path.parent.resolve()
    destination_path = destination_parent / destination_path.name
    if (
        _is_relative_to(destination_path, source_path)
        or _is_relative_to(source_path, destination_path)
    ):
        raise ValueError("workspace destination must not overlap the source")

    source_files = _source_files(source_path)
    for candidate in source_files:
        if candidate.name.lower() not in {"opencode.json", "opencode.jsonc"}:
            continue
        try:
            parsed = load_jsonc(candidate.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError) as error:
            raise ValueError(
                f"cannot safely inspect {candidate.name} for inline credentials"
            ) from error
        if _has_inline_credential(parsed):
            raise ValueError(
                f"{candidate.name} contains an inline credential; externalize it before staging"
            )

    destination_path.mkdir(mode=0o700)
    for candidate in source_files:
        relative = candidate.relative_to(source_path)
        target = destination_path / relative
        target.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        mode = candidate.stat(follow_symlinks=False).st_mode
        shutil.copyfile(candidate, target, follow_symlinks=False)
        target.chmod(stat.S_IMODE(mode) & 0o777)

    return destination_path


def detect_runtime(
    preferred: str = "auto",
    *,
    timeout: int = 5,
) -> SandboxRuntime:
    """Return a usable container runtime or fail; never select host execution."""

    if preferred not in {"auto", "docker", "podman"}:
        raise ValueError("runtime must be auto, docker, or podman")
    candidates = ("podman", "docker") if preferred == "auto" else (preferred,)
    problems: list[str] = []
    for name in candidates:
        executable = shutil.which(name)
        if not executable:
            problems.append(f"{name} CLI not found")
            continue
        probe = (
            [executable, "info", "--format", "json"]
            if name == "podman"
            else [executable, "info", "--format", "{{.ServerVersion}}"]
        )
        try:
            result = subprocess.run(
                probe,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            problems.append(f"{name} engine did not respond")
            continue
        if result.returncode == 0:
            return SandboxRuntime(name=name, executable=executable)
        problems.append(f"{name} CLI found but engine unavailable")

    raise SandboxUnavailableError(
        "sandbox runtime unavailable; " + "; ".join(problems)
    )


def build_create_command(
    runtime: SandboxRuntime,
    workspace: Path,
    config: SandboxConfig,
    *,
    container_name: str,
    command: Sequence[str],
    uid: int | None = None,
    gid: int | None = None,
) -> list[str]:
    """Build the constrained `create` command without inheriting host env vars."""

    if not command or any(not isinstance(part, str) or "\x00" in part for part in command):
        raise ValueError("sandbox command must contain non-empty string arguments")
    if uid is None or gid is None:
        uid = config.uid if uid is None else uid
        gid = config.gid if gid is None else gid
    if uid <= 0 or gid <= 0:
        raise ValueError("container user and group must be non-root IDs")

    workspace_path = Path(workspace).resolve(strict=True)
    if not workspace_path.is_dir() or workspace_path.is_symlink():
        raise ValueError("workspace mount must be an existing real directory")
    if "," in str(workspace_path):
        raise ValueError("workspace path cannot contain commas")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", container_name):
        raise ValueError("invalid container name")

    result = [
        runtime.executable,
        "create",
        "--pull=never",
        "--name",
        container_name,
    ]
    if runtime.name == "podman":
        result.append("--userns=keep-id")
    result.extend([
        "--init",
        "--user",
        f"{uid}:{gid}",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true",
        "--pids-limit",
        str(config.pids_limit),
        "--memory",
        config.memory,
        "--memory-swap",
        config.memory,
        "--cpus",
        str(config.cpus),
        "--network",
        config.network,
        "--tmpfs",
        f"/tmp:rw,nosuid,nodev,noexec,size={config.tmp_size}",
        "--mount",
        f"type=bind,source={workspace_path},target=/workspace",
        "--workdir",
        "/workspace",
        "--env",
        "HOME=/tmp",
        "--env",
        "XDG_CONFIG_HOME=/tmp/opencode/config",
        "--env",
        "XDG_DATA_HOME=/tmp/opencode/data",
        "--env",
        "XDG_STATE_HOME=/tmp/opencode/state",
        "--env",
        "XDG_CACHE_HOME=/tmp/opencode/cache",
        config.image,
        *command,
    ])
    return result


class SandboxManager:
    """Stage a sanitized project and execute one command in a constrained container."""

    def __init__(self, config: SandboxConfig, scratch_root: Path | None = None):
        self.config = config
        self.scratch_root = Path(scratch_root) if scratch_root is not None else None

    def check_runtime(self) -> SandboxRuntime:
        return detect_runtime(self.config.runtime)

    def run_project(self, source: Path, command: Sequence[str]) -> SandboxResult:
        runtime = self.check_runtime()
        temporary_parent = None
        if self.scratch_root is not None:
            self.scratch_root.mkdir(mode=0o700, parents=True, exist_ok=True)
            if self.scratch_root.is_symlink() or not self.scratch_root.is_dir():
                raise SandboxError("scratch root must be a real directory")
            temporary_parent = str(self.scratch_root.resolve())
        with tempfile.TemporaryDirectory(
            prefix="softmage-sandbox-", dir=temporary_parent
        ) as temporary:
            workspace = prepare_workspace(source, Path(temporary) / "workspace")
            name = f"softmage-{uuid.uuid4().hex[:16]}"
            create_command = build_create_command(
                runtime,
                workspace,
                self.config,
                container_name=name,
                command=command,
            )
            try:
                created = subprocess.run(
                    create_command,
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )
            except subprocess.TimeoutExpired as error:
                self._remove_container(runtime, name, strict=False)
                raise SandboxError("container creation timed out") from error
            if created.returncode != 0:
                self._remove_container(runtime, name, strict=False)
                raise SandboxError(
                    "container creation failed: " + (created.stderr.strip() or "unknown error")
                )
            container_id = created.stdout.strip()
            if not container_id:
                self._remove_container(runtime, name, strict=False)
                raise SandboxError("container runtime returned no container ID")

            started: subprocess.CompletedProcess[str] | None = None
            timed_out = False
            try:
                started = subprocess.run(
                    [runtime.executable, "start", "--attach", container_id],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=self.config.timeout,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                timed_out = True
            finally:
                self._remove_container(runtime, container_id)
            if timed_out:
                raise SandboxError(
                    f"sandbox command exceeded {self.config.timeout} seconds"
                )
            assert started is not None
            return SandboxResult(
                returncode=started.returncode,
                stdout=started.stdout,
                stderr=started.stderr,
            )

    def run_in_workspace(self, workspace: Path, command: Sequence[str]) -> SandboxResult:
        """Run a command in a container using an already-prepared workspace.

        The workspace must already exist and be populated by the caller (for
        example via :func:`prepare_workspace`). This method does not create,
        stage, or delete the workspace -- the caller owns its lifecycle. All
        container lifecycle (create, start, remove) is handled by this manager.
        There is no host-execution fallback: if the container engine is not
        usable, :class:`SandboxUnavailableError` is raised before any command
        runs.
        """

        workspace_path = Path(workspace).resolve(strict=True)
        if not workspace_path.is_dir():
            raise ValueError("workspace must be an existing directory")
        runtime = self.check_runtime()
        name = f"softmage-{uuid.uuid4().hex[:16]}"
        create_command = build_create_command(
            runtime,
            workspace_path,
            self.config,
            container_name=name,
            command=command,
        )
        try:
            created = subprocess.run(
                create_command,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            self._remove_container(runtime, name, strict=False)
            raise SandboxError("container creation timed out") from error
        if created.returncode != 0:
            self._remove_container(runtime, name, strict=False)
            raise SandboxError(
                "container creation failed: " + (created.stderr.strip() or "unknown error")
            )
        container_id = created.stdout.strip()
        if not container_id:
            self._remove_container(runtime, name, strict=False)
            raise SandboxError("container runtime returned no container ID")

        started: subprocess.CompletedProcess[str] | None = None
        timed_out = False
        try:
            started = subprocess.run(
                [runtime.executable, "start", "--attach", container_id],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=self.config.timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            self._remove_container(runtime, container_id)
        if timed_out:
            raise SandboxError(
                f"sandbox command exceeded {self.config.timeout} seconds"
            )
        assert started is not None
        return SandboxResult(
            returncode=started.returncode,
            stdout=started.stdout,
            stderr=started.stderr,
        )

    @staticmethod
    def _remove_container(
        runtime: SandboxRuntime,
        identifier: str,
        *,
        strict: bool = True,
    ) -> None:
        try:
            subprocess.run(
                [runtime.executable, "stop", "--time", "2", identifier],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
        try:
            removed = subprocess.run(
                [runtime.executable, "rm", "--force", identifier],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            if strict:
                raise SandboxError("could not remove sandbox container") from error
            return
        if strict and removed.returncode != 0:
            raise SandboxError(
                "could not remove sandbox container: "
                + (removed.stderr.strip() or "runtime returned an error")
            )
