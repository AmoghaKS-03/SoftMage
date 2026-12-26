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


def _config_origin(config: dict, config_existed: bool, agents: dict) -> dict:
    return {
        "created": not config_existed,
        "keys_present": {
            key: key in config
            for key in ("plugins", "permissions", "policies", "default_agent", "agents", "$schema")
        },
        "default_agent": config.get("default_agent"),
        "agents": {
            agent_id: {
                "present": agent_id in agents,
                "disabled_present": isinstance(agents.get(agent_id), dict)
                and "disabled" in agents[agent_id],
                "disabled": (
                    agents[agent_id].get("disabled")
                    if isinstance(agents.get(agent_id), dict)
                    else None
                ),
            }
            for agent_id in ("plan", "explore", "general")
        },
    }


def _restore_config_defaults(config: dict, origin: dict, additions: dict) -> None:
    if config.get("default_agent") == additions.get("default_agent"):
        if origin.get("keys_present", {}).get("default_agent"):
            config["default_agent"] = origin.get("default_agent")
        else:
            config.pop("default_agent", None)

    configured_agents = config.get("agents")
    original_agents = origin.get("agents", {})
    if not isinstance(configured_agents, dict):
        return

    for agent_id, settings in additions.get("agents", {}).items():
        current = configured_agents.get(agent_id)
        if not isinstance(current, dict) or current.get("disabled") is not settings.get("disabled"):
            continue

        original = original_agents.get(agent_id, {})
        if original.get("disabled_present"):
            current["disabled"] = original.get("disabled")
        else:
            current.pop("disabled", None)

        if not original.get("present") and not current:
            configured_agents.pop(agent_id, None)

    if not origin.get("keys_present", {}).get("agents") and not configured_agents:
        config.pop("agents", None)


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

    if "config_origin" not in manifest:
        original_config = config if config_existed else {}
        original_agents = original_config.get("agents", {})
        manifest["config_origin"] = _config_origin(
            original_config,
            config_existed,
            original_agents if isinstance(original_agents, dict) else {},
        )
    config_origin = manifest["config_origin"]
    prior_digest = config_origin.get("managed_digest")
    can_refresh_digest = (
        prior_digest is None
        or not config_path.exists()
        or _digest(config_path) == prior_digest
    )

    for key in ("plugins", "permissions", "policies"):
        existing = config.get(key, []) if config_existed else []
        if not isinstance(existing, list):
            raise ValueError(f"Cannot safely merge opencode.jsonc: {key} must be an array")
        added = [item for item in additions[key] if item not in existing]
        config[key] = existing + added
        tracked = manifest["config"].setdefault(key, [])
        tracked.extend(item for item in added if item not in tracked)
    config["default_agent"] = additions["default_agent"]
    configured_agents = config.get("agents", {})
    if not isinstance(configured_agents, dict):
        raise ValueError("Cannot safely merge opencode.jsonc: agents must be an object")
    for agent_id, settings in additions["agents"].items():
        agent_settings = configured_agents.get(agent_id, {})
        if not isinstance(agent_settings, dict):
            raise ValueError(
                f"Cannot safely merge opencode.jsonc: agents.{agent_id} must be an object"
            )
        configured_agents[agent_id] = {**agent_settings, **settings}
    config["agents"] = configured_agents
    config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    if can_refresh_digest:
        config_origin["managed_digest"] = _digest(config_path)
    created.extend(init_project(root))
    persisted = _manifest(root)
    persisted["config"] = manifest["config"]
    persisted["config_origin"] = config_origin
    manifest = persisted
    template_root = Path(__file__).parent / "templates"
    project_templates = template_root / "project"
    for source in sorted(path for path in project_templates.rglob("*") if path.is_file()):
        relative = source.relative_to(project_templates)
        destination = root / relative
        if not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            created.append(relative.as_posix())
            _track_file(root, manifest, destination)

    skill_templates = template_root / "skills"
    for source in sorted(path for path in skill_templates.rglob("*") if path.is_file()):
        relative = Path(".opencode") / "skills" / source.relative_to(skill_templates)
        destination = root / relative
        if not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            created.append(relative.as_posix())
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
    config_origin = manifest.get("config_origin", {})
    additions = json.loads(
        (Path(__file__).parent / "templates" / "opencode.jsonc").read_text(encoding="utf-8")
    )
    removed: list[str] = []
    config_path = root / "opencode.jsonc"
    config_is_unchanged_created_file = (
        config_origin.get("created") is True
        and config_origin.get("managed_digest") == _digest(config_path)
        if config_path.is_file()
        else False
    )
    if config_is_unchanged_created_file:
        backup_dir = root / ".softmage" / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        shutil.copy2(config_path, backup_dir / f"uninstall-{stamp}.jsonc")
        config_path.unlink()
        removed.append("opencode.jsonc")
    elif (any(tracked_config.values()) or config_origin) and config_path.is_file():
        try:
            config = load_jsonc(config_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise ValueError(f"Cannot safely uninstall from opencode.jsonc: {error}") from error
        for key, values in tracked_config.items():
            if isinstance(config.get(key), list):
                config[key] = [item for item in config[key] if item not in values]
                if (
                    not config[key]
                    and not config_origin.get("keys_present", {}).get(key, True)
                ):
                    config.pop(key, None)
        _restore_config_defaults(config, config_origin, additions)
        if (
            config_origin.get("created") is True
            and config.get("$schema") == additions.get("$schema")
            and not config_origin.get("keys_present", {}).get("$schema", False)
        ):
            config.pop("$schema", None)
        backup_dir = root / ".softmage" / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        shutil.copy2(config_path, backup_dir / f"uninstall-{stamp}.jsonc")
        if config:
            config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        else:
            config_path.unlink()
        removed.append("SoftMage configuration entries in opencode.jsonc")

    for name, digest in manifest["files"].items():
        path = _managed_path(root, name)
        if path is not None and path.is_file() and _digest(path) == digest:
            path.unlink()
            removed.append(name)
    _manifest_path(root).unlink(missing_ok=True)
    return removed
