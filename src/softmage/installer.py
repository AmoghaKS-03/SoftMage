import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from softmage.jsonc import loads as load_jsonc

STATE_TEMPLATE = """# SoftMage Project State

## Project Objective

## Current Phase

## Current Task

## Completed Work

## Files Modified

## Important Decisions

## Tests Executed

## Test Results

## Known Issues

## Pending Tasks

## Next Recommended Action

## Last Updated
"""


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _manifest_path(root: Path) -> Path:
    return root / ".softmage" / "managed.json"


def _manifest(root: Path) -> dict:
    path = _manifest_path(root)
    if not path.exists():
        return {"files": {}, "config": {}}
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or not isinstance(value.get("files"), dict) or not isinstance(value.get("config"), dict):
        raise ValueError("Invalid .softmage/managed.json; refusing to uninstall untracked files")
    return value


def _save_manifest(root: Path, manifest: dict) -> None:
    path = _manifest_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".json.tmp")
    temp.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def _track_file(root: Path, manifest: dict, path: Path) -> None:
    manifest["files"][path.relative_to(root).as_posix()] = _digest(path)


def _managed_path(root: Path, name: str) -> Path | None:
    root = root.resolve()
    path = (root / name).resolve()
    try:
        path.relative_to(root)
    except ValueError:
        return None
    return path


def _tracked_config(manifest: dict) -> dict[str, list]:
    template = json.loads((Path(__file__).parent / "templates" / "opencode.jsonc").read_text(encoding="utf-8"))
    return {
        key: [item for item in values if item in template.get(key, [])]
        for key, values in manifest["config"].items()
        if key in ("plugins", "permissions", "policies") and isinstance(values, list)
    }


def init_project(root: Path) -> list[str]:
    """Create SoftMage's state file without replacing project content."""
    root = Path(root)
    state = root / ".softmage" / "state.md"
    if state.exists():
        return []
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(STATE_TEMPLATE, encoding="utf-8")
    manifest = _manifest(root)
    _track_file(root, manifest, state)
    _save_manifest(root, manifest)
    return [".softmage/state.md"]


def install_project(root: Path, approved: bool = False) -> list[str]:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    config_path = root / "opencode.jsonc"
    created: list[str] = []
    manifest = _manifest(root)
    config_existed = config_path.exists()
    if config_existed and not approved:
        raise PermissionError("Existing opencode.jsonc requires explicit approval before merging")

    additions = json.loads((Path(__file__).parent / "templates" / "opencode.jsonc").read_text(encoding="utf-8"))
    if config_path.exists():
        try:
            config = load_jsonc(config_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise ValueError(f"Cannot safely merge opencode.jsonc: {error}") from error
        if not isinstance(config, dict):
            raise ValueError("Cannot safely merge opencode.jsonc: expected a JSON object")
        backup_dir = root / ".softmage" / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = backup_dir / f"opencode-{stamp}.jsonc"
        shutil.copy2(config_path, backup)
        created.append(backup.relative_to(root).as_posix())
    else:
        config = json.loads(json.dumps(additions))

    for key in ("plugins", "permissions", "policies"):
        existing = config.get(key, []) if config_existed else []
        if not isinstance(existing, list):
            raise ValueError(f"Cannot safely merge opencode.jsonc: {key} must be an array")
        added = [item for item in additions[key] if item not in existing]
        config[key] = existing + added
        tracked = manifest["config"].setdefault(key, [])
        tracked.extend(item for item in added if item not in tracked)
    config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    created.extend(init_project(root))
    persisted = _manifest(root)
    persisted["config"] = manifest["config"]
    manifest = persisted
    for relative in (
        "AGENTS.md",
        "softmage.lock.json",
        "playbooks/bug-fix/PLAYBOOK.md",
        "playbooks/security-review/PLAYBOOK.md",
    ):
        destination = root / relative
        if not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(Path(__file__).parent / "templates" / "project" / relative, destination)
            created.append(relative)
            _track_file(root, manifest, destination)
    _save_manifest(root, manifest)
    return created


def uninstall_dry_run(root: Path) -> list[str]:
    root = Path(root)
    manifest = _manifest(root)
    files = [
        name for name, digest in manifest["files"].items()
        if (path := _managed_path(root, name)) is not None
        and path.is_file() and _digest(path) == digest
    ]
    if any(_tracked_config(manifest).values()) and (root / "opencode.jsonc").is_file():
        files.append("SoftMage configuration entries in opencode.jsonc")
    return files


def uninstall_project(root: Path, approved: bool = False) -> list[str]:
    root = Path(root)
    if not approved:
        raise PermissionError("Uninstall requires explicit approval")
    manifest = _manifest(root)
    tracked_config = _tracked_config(manifest)
    removed: list[str] = []
    config_path = root / "opencode.jsonc"
    if any(tracked_config.values()) and config_path.is_file():
        try:
            config = load_jsonc(config_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise ValueError(f"Cannot safely uninstall from opencode.jsonc: {error}") from error
        for key, values in tracked_config.items():
            if isinstance(config.get(key), list):
                config[key] = [item for item in config[key] if item not in values]
        backup_dir = root / ".softmage" / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        shutil.copy2(config_path, backup_dir / f"uninstall-{stamp}.jsonc")
        config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        removed.append("SoftMage configuration entries in opencode.jsonc")

    for name, digest in manifest["files"].items():
        path = _managed_path(root, name)
        if path is not None and path.is_file() and _digest(path) == digest:
            path.unlink()
            removed.append(name)
    _manifest_path(root).unlink(missing_ok=True)
    return removed
