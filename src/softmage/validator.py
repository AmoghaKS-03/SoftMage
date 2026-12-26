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

REQUIRED_SKILLS = (
    "systematic-debugging",
    "test-driven-development",
    "verification-before-completion",
)

SOURCE_EXPECTATIONS = {
    "superpowers": {
        "repository": "https://github.com/obra/superpowers",
        "version": "7.1.0",
        "commit": "522986dabe61efd8bee711a6ffe30df679cf6195",
        "license": "MIT",
    },
    "ponytail": {
        "repository": "https://github.com/DietrichGebert/ponytail",
        "version": "5.4.0",
        "commit": "4b36f09c2754e7663f93afe1ee8b79b684e59356",
        "license": "MIT",
    },
}


def _read_json(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    try:
        value = load_jsonc(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        return None, f"{path.name} is not valid JSON/JSONC: {error}"

    if not isinstance(value, dict):
        return None, f"{path.name} must contain a JSON object"

    return value, None


def _has_rule(
    rules: list[Any],
    action: str,
    resource: str,
    effect: str,
) -> bool:
    return any(
        isinstance(rule, dict)
        and rule.get("action") == action
        and rule.get("resource") == resource
        and rule.get("effect") == effect
        for rule in rules
    )


def _validate_skill_permissions(
    permissions: list[Any],
    issues: list[str],
) -> None:
    skill_rules = [
        (index, rule)
        for index, rule in enumerate(permissions)
        if isinstance(rule, dict) and rule.get("action") == "skill"
    ]

    # Only the reviewed skill IDs may be explicitly allowed.
    for _, rule in skill_rules:
        if rule.get("effect") == "allow" and rule.get("resource") not in REQUIRED_SKILLS:
            issues.append(
                f"Unapproved skill permission allows: {rule.get('resource')!r}"
            )

    # Each reviewed skill must be the final matching permission.
    # OpenCode applies the last matching permission rule.
    for skill_id in REQUIRED_SKILLS:
        matching = [
            (index, rule)
            for index, rule in skill_rules
            if rule.get("resource") in ("*", skill_id)
        ]

        if not matching:
            issues.append(f"Missing skill permission for: {skill_id}")
            continue

        _, final_rule = matching[-1]
        if (
            final_rule.get("resource") != skill_id
            or final_rule.get("effect") != "allow"
        ):
            issues.append(
                f"Skill {skill_id} must have an allow rule after the wildcard deny"
            )

    if not _has_rule(permissions, "skill", "*", "deny"):
        issues.append("Missing wildcard denial for all skills")

    # Unknown skill IDs must not receive an allow rule.


def _validate_config(config: dict[str, Any], issues: list[str]) -> None:
    plugins = config.get("plugins")
    if not isinstance(plugins, list):
        issues.append("OpenCode plugins must be an array")
    elif plugins:
        issues.append(
            "OpenCode plugins must be empty; use only reviewed local skills"
        )

    if config.get("default_agent") != "build":
        issues.append("OpenCode default_agent must be build")

    agents = config.get("agents")
    if not isinstance(agents, dict):
        issues.append("OpenCode agents must be an object")
        agents = {}

    for agent_id in ("plan", "explore", "general"):
        settings = agents.get(agent_id)
        if not isinstance(settings, dict) or settings.get("disabled") is not True:
            issues.append(f"Built-in agent {agent_id} must be disabled")

    permissions = config.get("permissions", [])
    if not isinstance(permissions, list):
        issues.append("OpenCode permissions must be an array")
        permissions = []

    policies = config.get("policies", [])
    if not isinstance(policies, list):
        issues.append("OpenCode policies must be an array")
        policies = []

    for action in ("shell", "external_directory"):
        if not _has_rule(permissions, action, "*", "ask"):
            issues.append(f"Missing conservative {action} permission (ask)")

    if not _has_rule(permissions, "execute", "*", "deny"):
        issues.append("Missing permission that denies the execute tool")

    if any(
        isinstance(rule, dict)
        and rule.get("action") == "execute"
        and rule.get("effect") == "allow"
        for rule in permissions
    ):
        issues.append("Execute tool must not have any allow permission")

    if not _has_rule(permissions, "subagent", "*", "deny"):
        issues.append("Missing permission that denies all subagents")

    if any(
        isinstance(rule, dict)
        and rule.get("action") == "subagent"
        and rule.get("effect") == "allow"
        for rule in permissions
    ):
        issues.append("Subagent permission must not be allowed")

    if not _has_rule(policies, "tool.use", "subagent:*", "deny"):
        issues.append("Missing hard policy that denies subagent tool use")

    for action in ("grep", "glob"):
        if not _has_rule(permissions, action, "*", "deny"):
            issues.append(f"Missing permission that denies the {action} tool")
        if not _has_rule(policies, "tool.use", f"{action}:*", "deny"):
            issues.append(f"Missing hard policy that denies {action} tool use")

    if not _has_rule(permissions, "read", ".", "deny"):
        issues.append("Missing permission that denies project-directory reads")
    if not _has_rule(policies, "tool.use", "read:.", "deny"):
        issues.append("Missing hard policy that denies project-directory reads")

    _validate_skill_permissions(permissions, issues)


def _validate_lockfile(root: Path, issues: list[str]) -> None:
    lock_path = root / "softmage.lock.json"
    if not lock_path.is_file():
        issues.append("Missing softmage.lock.json")
        return

    lock, error = _read_json(lock_path)
    if error:
        issues.append(error)
        return

    integrations = lock.get("integrations")
    if integrations != []:
        issues.append(
            "Lockfile integrations must be empty; third-party plugins are not installed"
        )

    skill_sources = lock.get("skill_sources")
    if not isinstance(skill_sources, list):
        issues.append("Lockfile must contain skill_sources")
        skill_sources = []

    guidance_sources = lock.get("guidance_sources")
    if not isinstance(guidance_sources, list):
        issues.append("Lockfile must contain guidance_sources")
        guidance_sources = []

    source_map = {}
    for item in skill_sources + guidance_sources:
        if isinstance(item, dict) and isinstance(item.get("name"), str):
            source_map[item["name"]] = item

    if not any(
        isinstance(item, dict) and item.get("name") == "superpowers"
        for item in skill_sources
    ):
        issues.append("Superpowers must be recorded as a skill source")
    if not any(
        isinstance(item, dict) and item.get("name") == "ponytail"
        for item in guidance_sources
    ):
        issues.append("Ponytail must be recorded as a guidance source")

    for name, expected in SOURCE_EXPECTATIONS.items():
        item = source_map.get(name)
        if not isinstance(item, dict):
            issues.append(f"Lockfile is missing third-party source: {name}")
            continue

        for field, expected_value in expected.items():
            if item.get(field) != expected_value:
                issues.append(
                    f"Lockfile {name} has unexpected {field}; "
                    f"expected {expected_value}"
                )

        commit = item.get("commit")
        if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
            issues.append(f"Lockfile source {name} must use a full 40-character commit SHA")

    superpowers = source_map.get("superpowers")
    if isinstance(superpowers, dict):
        if superpowers.get("included_skills") != list(REQUIRED_SKILLS):
            issues.append("Superpowers lock entry must list exactly the three approved skills")

    ponytail = source_map.get("ponytail")
    if isinstance(ponytail, dict):
        usage = ponytail.get("usage", "")
        if "plugin not installed" not in usage:
            issues.append("Ponytail must be recorded as guidance only, not an installed plugin")

    for skill_id in REQUIRED_SKILLS:
        skill_file = root / ".opencode" / "skills" / skill_id / "SKILL.md"
        if not skill_file.is_file():
            issues.append(
                f"Missing local skill file: "
                f".opencode/skills/{skill_id}/SKILL.md"
            )
            continue
        try:
            skill_text = skill_file.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            issues.append(f"Could not read local skill {skill_id}: {error}")
        else:
            if f"name: {skill_id}" not in skill_text:
                issues.append(f"Local skill file has incorrect or missing name: {skill_id}")

    license_files = (
        root / "licenses" / "SUPERPOWERS-MIT-LICENSE.txt",
        root / "licenses" / "PONYTAIL-MIT-LICENSE.txt",
    )
    for license_file in license_files:
        if not license_file.is_file():
            issues.append(f"Missing third-party license: {license_file.relative_to(root)}")
            continue
        try:
            license_text = license_file.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            issues.append(f"Could not read third-party license {license_file.name}: {error}")
        else:
            required_license_text = (
                "MIT License",
                "Copyright",
                "Permission is hereby granted",
                "THE SOFTWARE IS PROVIDED",
            )
            if any(phrase not in license_text for phrase in required_license_text):
                issues.append(
                    f"Incomplete MIT license notice: {license_file.relative_to(root)}"
                )

    notices_path = root / "THIRD_PARTY_NOTICES.md"
    if not notices_path.is_file():
        issues.append("Missing THIRD_PARTY_NOTICES.md")
    else:
        try:
            notices = notices_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            issues.append(f"Could not read THIRD_PARTY_NOTICES.md: {error}")
        else:
            notice_requirements = (
                "superpowers",
                SOURCE_EXPECTATIONS["superpowers"]["commit"],
                "ponytail",
                SOURCE_EXPECTATIONS["ponytail"]["commit"],
                "MIT",
            )
            if any(phrase not in notices for phrase in notice_requirements):
                issues.append(
                    "THIRD_PARTY_NOTICES.md must identify both MIT sources and exact commits"
                )


def validate_project(root: Path) -> list[str]:
    root = Path(root)
    issues: list[str] = []

    agents_path = root / "AGENTS.md"
    if not agents_path.is_file():
        issues.append("Missing AGENTS.md")
    else:
        try:
            instructions = agents_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            issues.append(f"Could not read AGENTS.md: {error}")
        else:
            for phrase in (
                "System and platform safety restrictions",
                "Runtime permissions and security policies",
            ):
                if phrase not in instructions:
                    issues.append(f"AGENTS.md is missing priority rule: {phrase}")

    config_path = root / "opencode.jsonc"
    if not config_path.is_file():
        issues.append("Missing opencode.jsonc")
    else:
        config, error = _read_json(config_path)
        if error:
            issues.append(error)
        else:
            _validate_config(config, issues)

    _validate_lockfile(root, issues)

    state_path = root / ".softmage" / "state.md"
    if not state_path.is_file():
        issues.append("Missing .softmage/state.md")
    else:
        try:
            state = state_path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            issues.append(f"Could not read .softmage/state.md: {error}")
        else:
            for heading in REQUIRED_STATE_HEADINGS:
                if f"## {heading}" not in state:
                    issues.append(f"State file is missing section: {heading}")

    for relative_path in (
        "playbooks/bug-fix/PLAYBOOK.md",
        "playbooks/security-review/PLAYBOOK.md",
    ):
        if not (root / relative_path).is_file():
            issues.append(f"Missing {relative_path}")

    return issues
