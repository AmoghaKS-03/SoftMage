import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from softmage import __version__
from softmage.sandbox import SandboxUnavailableError, detect_runtime
from softmage.validator import validate_project


def _command_version(command: str, args: list[str]) -> tuple[str | None, str | None]:
    executable = shutil.which(command)
    if not executable:
        return None, None
    try:
        result = subprocess.run(
            [executable, *args], capture_output=True, text=True, timeout=10, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return executable, None
    output = (result.stdout or result.stderr).strip()
    return executable, output.splitlines()[0] if output else None


def doctor_report(root: Path) -> dict:
    root = Path(root)
    checks = []

    def add(name: str, status: str, detail: str) -> None:
        checks.append({"name": name, "status": status, "detail": detail})

    distro = {}
    if platform.system() == "Linux" and hasattr(platform, "freedesktop_os_release"):
        try:
            distro = platform.freedesktop_os_release()
        except OSError:
            pass
    os_ok = distro.get("ID") == "ubuntu" and distro.get("VERSION_ID") == "24.04"
    add(
        "operating_system",
        "PASS" if os_ok else "FAIL",
        f"{distro.get('PRETTY_NAME', platform.system())} (requires Ubuntu 24.04 LTS)",
    )
    add(
        "python",
        "PASS" if sys.version_info[:2] == (3, 12) else "FAIL",
        f"{platform.python_version()} (requires Python 3.12)",
    )
    _, git_version = _command_version("git", ["--version"])
    add("git", "PASS" if git_version else "FAIL", git_version or "Git not found")
    _, opencode_version = _command_version("opencode", ["--version"])
    opencode_ok = bool(opencode_version and "v2.6.0" in opencode_version)
    add(
        "opencode",
        "PASS" if opencode_ok else "FAIL",
        f"{opencode_version or 'OpenCode not found'} (requires OpenCode v2.6.0)",
    )
    try:
        runtime = detect_runtime()
    except SandboxUnavailableError as error:
        add("sandbox_runtime", "NOT CONFIGURED", str(error))
    else:
        add(
            "sandbox_runtime",
            "PASS",
            f"{runtime.name} container engine available",
        )

    issues = validate_project(root)
    add(
        "project_configuration",
        "PASS" if not issues else "NOT CONFIGURED",
        "Project files satisfy SoftMage checks" if not issues else "; ".join(issues),
    )
    return {"softmage_version": __version__, "checks": checks}


def format_doctor(report: dict) -> str:
    lines = [f"SoftMage {report['softmage_version']} — doctor"]
    lines.extend(f"{check['status']}: {check['name']} — {check['detail']}" for check in report["checks"])
    return "\n".join(lines)


def format_status(root: Path, report: dict) -> str:
    root = Path(root)
    lock_path = root / "softmage.lock.json"
    integrations = []
    if lock_path.is_file():
        try:
            integrations = json.loads(lock_path.read_text(encoding="utf-8")).get("integrations", [])
        except (OSError, UnicodeError, json.JSONDecodeError):
            pass
    state_path = root / ".softmage" / "state.md"
    state = state_path.read_text(encoding="utf-8").splitlines()[0] if state_path.is_file() else "State not configured"
    return "\n".join([
        f"SoftMage: {report['softmage_version']}",
        f"OpenCode: {next((c['detail'] for c in report['checks'] if c['name'] == 'opencode'), 'unknown')}",
        f"Locked integrations (runtime discovery not checked): {', '.join(item.get('name', 'unknown') for item in integrations) or 'not configured'}",
        f"State: {state}",
        f"Configuration: {next((c['status'] for c in report['checks'] if c['name'] == 'project_configuration'), 'unknown')}",
    ])
