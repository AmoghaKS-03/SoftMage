import json
import re
from pathlib import Path
from typing import Any

from softmage.jsonc import loads as load_jsonc

REQUIRED_STATE_HEADINGS = (
    "Project Objective",
    "Current Phase",
    "Current Task",
    "Completed Work",
    "Files Modified",
    "Important Decisions",
    "Tests Executed",
    "Test Results",
    "Known Issues",
    "Pending Tasks",
    "Next Recommended Action",
    "Last Updated",
)


def _read_json(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    try:
        value = load_jsonc(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        return None, f"{path.name} is not valid JSON: {error}"
    if not isinstance(value, dict):
        return None, f"{path.name} must contain a JSON object"
    return value, None


def validate_project(root: Path) -> list[str]:
    root = Path(root)
    issues: list[str] = []

    agents = root / "AGENTS.md"
    if not agents.is_file():
        issues.append("Missing AGENTS.md")
    else:
        instructions = agents.read_text(encoding="utf-8")
        for phrase in ("System and platform safety restrictions", "Runtime permissions and security policies"):
            if phrase not in instructions:
                issues.append(f"AGENTS.md is missing priority rule: {phrase}")

    config_path = root / "opencode.jsonc"
    config: dict[str, Any] | None = None
    if not config_path.is_file():
        issues.append("Missing opencode.jsonc")
    else:
        config, error = _read_json(config_path)
        if error:
            issues.append(error)
        else:
            permissions = config.get("permissions", [])
            policies = config.get("policies", [])
            plugins = config.get("plugins", [])
            if not isinstance(permissions, list):
                issues.append("OpenCode permissions must be an array")
                permissions = []
            if not isinstance(policies, list):
                issues.append("OpenCode policies must be an array")
                policies = []
            if not isinstance(plugins, list):
                issues.append("OpenCode plugins must be an array")
                plugins = []
            for action in ("shell", "external_directory"):
                if not any(
                    isinstance(rule, dict)
                    and rule.get("action") == action
                    and rule.get("resource") == "*"
                    and rule.get("effect") == "ask"
                    for rule in permissions
                ):
                    issues.append(f"Missing conservative {action} permission (ask)")
            if not any(
                isinstance(rule, dict)
                and rule.get("action") == "subagent"
                and rule.get("resource") == "*"
                and rule.get("effect") == "deny"
                for rule in permissions
            ):
                issues.append("Missing permission that denies all subagents")
            if not any(
                isinstance(rule, dict)
                and rule.get("action") == "tool.use"
                and rule.get("resource") == "subagent:*"
                and rule.get("effect") == "deny"
                for rule in policies
            ):
                issues.append("Missing hard policy that denies subagent tool use")
            denied_skills = {
                rule.get("resource") for rule in permissions
                if isinstance(rule, dict) and rule.get("action") == "skill" and rule.get("effect") == "deny"
            }
            for skill in ("dispatching-parallel-agents", "subagent-driven-development", "ponytail-task-to-pr"):
                if skill not in denied_skills:
                    issues.append(f"Missing denial for delegation skill: {skill}")

    lock_path = root / "softmage.lock.json"
    if not lock_path.is_file():
        issues.append("Missing softmage.lock.json")
    else:
        lock, error = _read_json(lock_path)
        if error:
            issues.append(error)
        elif not isinstance(lock.get("integrations"), list) or not lock["integrations"]:
            issues.append("Lockfile must list pinned integrations")
        else:
            locked_plugins = set()
            for item in lock["integrations"]:
                if not isinstance(item, dict) or not all(item.get(key) for key in ("name", "repository", "commit", "license")):
                    issues.append("Each locked integration needs name, repository, commit, and license")
                    continue
                commit = item["commit"]
                if not re.fullmatch(r"[0-9a-f]{40}", commit):
                    issues.append(f"Integration {item['name']} does not use a full commit SHA")
                    continue
                repo = item["repository"].removeprefix("https://github.com/").removesuffix(".git")
                locked_plugins.add(f"github:{repo}#{commit}")
            configured_plugins = set(plugins) if config and isinstance(config.get("plugins", []), list) else set()
            for plugin in locked_plugins - configured_plugins:
                issues.append(f"Locked plugin is not pinned in opencode.jsonc: {plugin}")

    state_path = root / ".softmage" / "state.md"
    if not state_path.is_file():
        issues.append("Missing .softmage/state.md")
    else:
        state = state_path.read_text(encoding="utf-8")
        for heading in REQUIRED_STATE_HEADINGS:
            if f"## {heading}" not in state:
                issues.append(f"State file is missing section: {heading}")

    for path in (
        root / "playbooks" / "bug-fix" / "PLAYBOOK.md",
        root / "playbooks" / "security-review" / "PLAYBOOK.md",
    ):
        if not path.is_file():
            issues.append(f"Missing {path.relative_to(root).as_posix()}")
    return issues
