import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from softmage.doctor import doctor_report, format_doctor, format_status
from softmage.installer import init_project, install_project, uninstall_dry_run, uninstall_project
from softmage.sandbox import (
    SandboxConfig,
    SandboxError,
    SandboxManager,
    detect_runtime,
    prepare_workspace,
)
from softmage.validator import validate_project


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="softmage")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in (
        "init",
        "install",
        "doctor",
        "validate",
        "status",
        "benchmark",
        "uninstall",
        "sandbox",
        "run",
    ):
        sub = subparsers.add_parser(command)
        sub.add_argument("--path", type=Path, default=Path.cwd())
        if command == "doctor":
            sub.add_argument("--json", action="store_true", dest="as_json")
        if command == "uninstall":
            sub.add_argument("--dry-run", action="store_true")
        if command == "sandbox":
            sub.add_argument("--check", action="store_true")
            sub.add_argument("--image")
            sub.add_argument("--runtime", choices=("auto", "docker", "podman"), default="auto")
            sub.add_argument("--network", choices=("none", "bridge"), default="none")
            sub.add_argument("--cpus", type=float, default=1.0)
            sub.add_argument("--memory", default="2g")
            sub.add_argument("--pids-limit", type=int, default=128)
            sub.add_argument("--timeout", type=int, default=900)
            sub.add_argument("sandbox_command", nargs=argparse.REMAINDER)
        if command == "run":
            sub.add_argument("--image", required=True)
            sub.add_argument("--runtime", choices=("auto", "docker", "podman"), default="auto")
            sub.add_argument("--network", choices=("none", "bridge"), default="none")
            sub.add_argument("--cpus", type=float, default=1.0)
            sub.add_argument("--memory", default="2g")
            sub.add_argument("--pids-limit", type=int, default=128)
            sub.add_argument("--timeout", type=int, default=900)
            sub.add_argument("task", nargs="+", help="Task description for the agent")
            sub.epilog = (
                "SECURITY: SoftMage security guarantees apply only when using `softmage run`. "
                "Running OpenCode directly on the host is outside SoftMage's sandbox security "
                "boundary. The container has no Docker socket, no host home mount, no real "
                "credentials, and no host environment variables."
            )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    root = args.path.resolve()
    try:
        if args.command == "init":
            created = init_project(root)
            print("Created: " + (", ".join(created) if created else "nothing; project already initialized"))
            return 0
        if args.command == "install":
            report = doctor_report(root)
            prerequisites = {check["name"]: check for check in report["checks"]}
            failures = [
                prerequisites[name]["detail"]
                for name in ("operating_system", "python", "git", "opencode")
                if prerequisites[name]["status"] != "PASS"
            ]
            if failures:
                print("Installation prerequisites failed: " + "; ".join(failures))
                return 1
            approved = False
            if (root / "opencode.jsonc").exists():
                approved = input("Merge SoftMage settings into existing opencode.jsonc after backup? [y/N] ").strip().lower() == "y"
            if not approved and (root / "opencode.jsonc").exists():
                print("Installation cancelled; existing configuration was not changed.")
                return 1
            created = install_project(root, approved=approved)
            print("Configured project-scoped OpenCode policies and reviewed local skills.")
            print("No third-party plugins are enabled.")
            print("Created/backed up: " + (", ".join(created) if created else "no files"))
            return 0
        if args.command == "validate":
            issues = validate_project(root)
            print("Validation passed." if not issues else "\n".join(f"FAIL: {issue}" for issue in issues))
            return 0 if not issues else 1
        if args.command == "sandbox":
            if args.check:
                runtime = detect_runtime(args.runtime)
                print(f"Sandbox runtime available: {runtime.name} ({runtime.executable})")
                return 0
            if not args.image:
                print("FAIL: --image with a sha256 digest is required for sandbox execution.")
                return 2
            command = args.sandbox_command
            if command[:1] == ["--"]:
                command = command[1:]
            if not command:
                print("FAIL: provide a command after --.")
                return 2
            config = SandboxConfig(
                image=args.image,
                runtime=args.runtime,
                network=args.network,
                cpus=args.cpus,
                memory=args.memory,
                pids_limit=args.pids_limit,
                timeout=args.timeout,
            )
            result = SandboxManager(config).run_project(root, command)
            if result.stdout:
                print(result.stdout, end="")
            if result.stderr:
                print(result.stderr, end="", file=sys.stderr)
            return result.returncode
        if args.command == "run":
            return _run_command(args, root)
        if args.command in ("doctor", "status"):
            report = doctor_report(root)
            if args.command == "status":
                print(format_status(root, report))
            elif args.as_json:
                print(json.dumps(report, indent=2))
            else:
                print(format_doctor(report))
            return 1 if any(check["status"] == "FAIL" for check in report["checks"]) else 0
        if args.command == "uninstall":
            files = uninstall_dry_run(root)
            if args.dry_run:
                print("Would remove SoftMage-managed files: " + (", ".join(files) if files else "none"))
                return 0
            if input("Remove only unchanged SoftMage-managed files and settings? [y/N] ").strip().lower() != "y":
                print("Uninstall cancelled.")
                return 1
            removed = uninstall_project(root, approved=True)
            print("Removed: " + (", ".join(removed) if removed else "nothing"))
            return 0
        if args.command == "benchmark":
            print("Benchmark orchestration is deferred to Phase 2.")
            return 2
    except (OSError, ValueError, PermissionError, SandboxError) as error:
        print(f"FAIL: {error}")
        return 1
    return 2


_SYNC_EXCLUDE_NAMES = {".git", "__pycache__", ".venv", "node_modules", ".softmage"}
_SYNC_EXCLUDE_SUFFIXES = {".pyc", ".pyo", ".db", ".sqlite", ".log"}
_SYNC_EXCLUDE_FILES = {"opencode.jsonc"}


def _file_differs(source: Path, destination: Path) -> bool:
    try:
        return source.read_bytes() != destination.read_bytes()
    except OSError:
        return True


def _sync_workspace(workspace: Path, root: Path) -> list[str]:
    """Copy changed or new files from the staged workspace back to the host project.

    This is a controlled, one-directional synchronization: files that are new or
    modified in the container workspace are copied to the matching host path.
    Host files are never deleted. Cache/temporary patterns and SoftMage-managed
    config files are skipped. Returns the list of synced relative paths.
    """

    synced: list[str] = []
    for current, directories, filenames in os.walk(
        workspace, topdown=True, followlinks=False
    ):
        current_path = Path(current)
        directories[:] = [
            name
            for name in directories
            if name not in _SYNC_EXCLUDE_NAMES
            and not (current_path / name).is_symlink()
        ]
        for name in filenames:
            if name in _SYNC_EXCLUDE_FILES:
                continue
            source = current_path / name
            if source.is_symlink():
                continue
            if not source.is_file():
                continue
            if source.suffix.lower() in _SYNC_EXCLUDE_SUFFIXES:
                continue
            relative = source.relative_to(workspace)
            destination = root / relative
            if destination.is_symlink():
                continue
            if not destination.exists() or _file_differs(source, destination):
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
                synced.append(relative.as_posix())
    return synced


def _run_command(args, root: Path) -> int:
    """Execute an agent task inside a mandatory sandbox container.

    Verifies container-runtime availability before staging anything, stages a
    sanitized project workspace, runs OpenCode through SandboxManager inside
    the container, and synchronizes changed files back to the host. There is
    no host-execution fallback: if isolation cannot be established, the
    command refuses to start.
    """

    print(
        "SECURITY: SoftMage guarantees apply only to `softmage run`. "
        "Host-mode OpenCode is outside the sandbox security boundary.",
        file=sys.stderr,
    )

    # 1. Verify container runtime availability first. Fails closed: no engine
    #    means no execution -- never a host fallback.
    runtime = detect_runtime(args.runtime)

    # 2. Build the sandbox config. SandboxConfig enforces digest-pinned images.
    config = SandboxConfig(
        image=args.image,
        runtime=args.runtime,
        network=args.network,
        cpus=args.cpus,
        memory=args.memory,
        pids_limit=args.pids_limit,
        timeout=args.timeout,
    )

    # 3. Stage a sanitized project workspace outside the source tree.
    #    prepare_workspace raises on inline credentials, home-directory
    #    sources, or overlapping paths.

    result = None
    with tempfile.TemporaryDirectory(prefix="softmage-run-") as temporary:
        workspace = prepare_workspace(root, Path(temporary) / "workspace")

        # 4. Launch OpenCode inside the container through SandboxManager.
        #    The container has no Docker socket, no host home, no real
        #    credentials, and no host environment variables.
        task = " ".join(args.task)
        opencode_command = [
            "opencode",
            "run",
            "--standalone",
            "--auto",
            "--model",
            "local",
            "--agent",
            "build",
            task,
        ]
        manager = SandboxManager(config)
        try:
            result = manager.run_in_workspace(workspace, opencode_command)
        finally:
            # 5. Synchronize changed/new files back to the host through the
            #    controlled one-directional sync. Runs even if the container
            #    command failed, so partial work is preserved.
            _sync_workspace(workspace, root)

    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    return result.returncode
