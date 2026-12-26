import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from softmage.validator import REQUIRED_SKILLS, validate_project


SUPERPOWERS_COMMIT = "522986dabe61efd8bee711a6ffe30df679cf6195"
PONYTAIL_COMMIT = "4b36f09c2754e7663f93afe1ee8b79b684e59356"


class ValidateProjectTests(unittest.TestCase):
    def make_project(self, directory: str) -> Path:
        root = Path(directory)

        (root / "AGENTS.md").write_text(
            "1. System and platform safety restrictions\n"
            "2. Runtime permissions and security policies\n",
            encoding="utf-8",
        )

        permissions = [
            {"action": "shell", "resource": "*", "effect": "ask"},
            {"action": "external_directory", "resource": "*", "effect": "ask"},
            {"action": "execute", "resource": "*", "effect": "deny"},
            {"action": "subagent", "resource": "*", "effect": "deny"},
            {"action": "grep", "resource": "*", "effect": "deny"},
            {"action": "glob", "resource": "*", "effect": "deny"},
            {"action": "read", "resource": ".", "effect": "deny"},
            {"action": "skill", "resource": "*", "effect": "deny"},
        ]
        permissions.extend(
            {"action": "skill", "resource": skill, "effect": "allow"}
            for skill in REQUIRED_SKILLS
        )

        config = {
            "plugins": [],
            "default_agent": "build",
            "agents": {
                "plan": {"disabled": True},
                "explore": {"disabled": True},
                "general": {"disabled": True},
            },
            "permissions": permissions,
            "policies": [
                {"action": "tool.use", "resource": "subagent:*", "effect": "deny"},
                {"action": "tool.use", "resource": "grep:*", "effect": "deny"},
                {"action": "tool.use", "resource": "glob:*", "effect": "deny"},
                {"action": "tool.use", "resource": "read:.", "effect": "deny"},
            ],
        }
        (root / "opencode.jsonc").write_text(
            json.dumps(config, indent=2), encoding="utf-8"
        )

        lock = {
            "format_version": 1,
            "integrations": [],
            "skill_sources": [
                {
                    "name": "superpowers",
                    "repository": "https://github.com/obra/superpowers",
                    "version": "7.1.0",
                    "commit": SUPERPOWERS_COMMIT,
                    "license": "MIT",
                    "installation_method": "Vendored selected OpenCode native skills",
                    "included_skills": list(REQUIRED_SKILLS),
                }
            ],
            "guidance_sources": [
                {
                    "name": "ponytail",
                    "repository": "https://github.com/DietrichGebert/ponytail",
                    "version": "5.4.0",
                    "commit": PONYTAIL_COMMIT,
                    "license": "MIT",
                    "usage": (
                        "Engineering principles adapted into project guidance; "
                        "plugin not installed"
                    ),
                }
            ],
        }
        (root / "softmage.lock.json").write_text(
            json.dumps(lock, indent=2), encoding="utf-8"
        )

        (root / ".softmage").mkdir()
        headings = (
            "Project Objective", "Current Phase", "Current Task", "Completed Work",
            "Files Modified", "Important Decisions", "Tests Executed", "Test Results",
            "Known Issues", "Pending Tasks", "Next Recommended Action", "Last Updated",
        )
        state = "# SoftMage Project State\n" + "".join(
            f"\n## {heading}\n" for heading in headings
        )
        (root / ".softmage/state.md").write_text(state, encoding="utf-8")

        for skill in REQUIRED_SKILLS:
            skill_dir = root / ".opencode" / "skills" / skill
            skill_dir.mkdir(parents=True)
            (skill_dir / "SKILL.md").write_text(
                f"---\nname: {skill}\ndescription: Test skill\n---\n",
                encoding="utf-8",
            )

        (root / "licenses").mkdir()
        (root / "licenses/SUPERPOWERS-MIT-LICENSE.txt").write_text(
            "MIT License\nCopyright\nPermission is hereby granted\n"
            "THE SOFTWARE IS PROVIDED\n",
            encoding="utf-8",
        )
        (root / "licenses/PONYTAIL-MIT-LICENSE.txt").write_text(
            "MIT License\nCopyright\nPermission is hereby granted\n"
            "THE SOFTWARE IS PROVIDED\n",
            encoding="utf-8",
        )
        (root / "THIRD_PARTY_NOTICES.md").write_text(
            "# Third-Party Notices\n"
            f"superpowers {SUPERPOWERS_COMMIT} MIT\n"
            f"ponytail {PONYTAIL_COMMIT} MIT\n",
            encoding="utf-8",
        )

        for playbook in ("bug-fix", "security-review"):
            path = root / "playbooks" / playbook / "PLAYBOOK.md"
            path.parent.mkdir(parents=True)
            path.write_text("# Playbook\n", encoding="utf-8")

        return root

    def read_config(self, root: Path) -> dict:
        return json.loads((root / "opencode.jsonc").read_text(encoding="utf-8"))

    def write_config(self, root: Path, config: dict) -> None:
        (root / "opencode.jsonc").write_text(
            json.dumps(config, indent=2), encoding="utf-8"
        )

    def read_lock(self, root: Path) -> dict:
        return json.loads((root / "softmage.lock.json").read_text(encoding="utf-8"))

    def write_lock(self, root: Path, lock: dict) -> None:
        (root / "softmage.lock.json").write_text(
            json.dumps(lock, indent=2), encoding="utf-8"
        )

    def test_validates_the_new_single_agent_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_project(directory)
            self.assertEqual(validate_project(root), [])

    def test_reports_missing_hard_subagent_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_project(directory)
            config = self.read_config(root)
            config["policies"] = []
            self.write_config(root, config)

            issues = validate_project(root)

            self.assertTrue(any("hard policy" in issue.lower() for issue in issues))

    def test_requires_execute_tool_denial(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_project(directory)
            config = self.read_config(root)
            config["permissions"] = [
                rule for rule in config["permissions"]
                if rule.get("action") != "execute"
            ]
            self.write_config(root, config)

            issues = validate_project(root)

            self.assertTrue(any("execute" in issue.lower() for issue in issues))

    def test_requires_hard_denial_of_grep_and_broad_discovery(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_project(directory)
            config = self.read_config(root)
            config["permissions"] = [
                rule for rule in config["permissions"]
                if rule.get("action") not in {"grep", "glob"}
                or rule.get("resource") != "*"
            ]
            config["permissions"] = [
                rule for rule in config["permissions"]
                if not (rule.get("action") == "read" and rule.get("resource") == ".")
            ]
            config["policies"] = [
                rule for rule in config["policies"]
                if rule.get("action") != "tool.use"
                or not rule.get("resource", "").startswith(("grep:", "glob:", "read:."))
            ]
            self.write_config(root, config)

            issues = validate_project(root)

            self.assertTrue(any("grep" in issue.lower() for issue in issues))
            self.assertTrue(any("glob" in issue.lower() for issue in issues))
            self.assertTrue(any("directory reads" in issue.lower() for issue in issues))

    def test_rejects_execute_allow_permission(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_project(directory)
            config = self.read_config(root)
            config["permissions"].append(
                {"action": "execute", "resource": "*", "effect": "allow"}
            )
            self.write_config(root, config)

            issues = validate_project(root)

            self.assertTrue(any("execute" in issue.lower() for issue in issues))

    def test_rejects_subagent_allow_permission(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_project(directory)
            config = self.read_config(root)
            config["permissions"].append(
                {"action": "subagent", "resource": "*", "effect": "allow"}
            )
            self.write_config(root, config)

            issues = validate_project(root)

            self.assertTrue(any("subagent" in issue.lower() for issue in issues))

    def test_rejects_active_third_party_plugins(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_project(directory)
            config = self.read_config(root)
            config["plugins"] = ["github:example/plugin#123"]
            self.write_config(root, config)

            issues = validate_project(root)

            self.assertTrue(any("plugins must be empty" in issue.lower() for issue in issues))

    def test_requires_disabled_builtin_agents(self):
        for agent_id in ("plan", "explore", "general"):
            with self.subTest(agent_id=agent_id), tempfile.TemporaryDirectory() as directory:
                root = self.make_project(directory)
                config = self.read_config(root)
                config["agents"][agent_id]["disabled"] = False
                self.write_config(root, config)

                issues = validate_project(root)

                self.assertTrue(
                    any(f"{agent_id} must be disabled" in issue.lower() for issue in issues)
                )

    def test_requires_build_as_default_agent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_project(directory)
            config = self.read_config(root)
            config["default_agent"] = "plan"
            self.write_config(root, config)

            issues = validate_project(root)

            self.assertTrue(any("default_agent must be build" in issue for issue in issues))

    def test_requires_wildcard_skill_deny_before_exact_allows(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_project(directory)
            config = self.read_config(root)
            rules = config["permissions"]
            wildcard = next(
                rule for rule in rules
                if rule.get("action") == "skill" and rule.get("resource") == "*"
            )
            rules.remove(wildcard)
            rules.append(wildcard)
            self.write_config(root, config)

            issues = validate_project(root)

            self.assertTrue(any("after the wildcard deny" in issue.lower() for issue in issues))

    def test_rejects_unapproved_skill_allow(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_project(directory)
            config = self.read_config(root)
            config["permissions"].append({
                "action": "skill",
                "resource": "unreviewed-skill",
                "effect": "allow",
            })
            self.write_config(root, config)

            issues = validate_project(root)

            self.assertTrue(any("unapproved skill" in issue.lower() for issue in issues))

    def test_rejects_a_malformed_source_commit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_project(directory)
            lock = self.read_lock(root)
            lock["skill_sources"][0]["commit"] = "not-a-full-commit"
            self.write_lock(root, lock)

            issues = validate_project(root)

            self.assertTrue(any("commit" in issue.lower() for issue in issues))

    def test_rejects_unexpected_source_commit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_project(directory)
            lock = self.read_lock(root)
            lock["guidance_sources"][0]["commit"] = "a" * 40
            self.write_lock(root, lock)

            issues = validate_project(root)

            self.assertTrue(any("unexpected commit" in issue.lower() for issue in issues))

    def test_requires_local_skill_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_project(directory)
            (root / ".opencode/skills/systematic-debugging/SKILL.md").unlink()

            issues = validate_project(root)

            self.assertTrue(any("systematic-debugging/SKILL.md" in issue for issue in issues))

    def test_rejects_incomplete_third_party_notice(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_project(directory)
            (root / "THIRD_PARTY_NOTICES.md").write_text(
                "# Third-Party Notices\n", encoding="utf-8"
            )

            issues = validate_project(root)

            self.assertTrue(any("notice" in issue.lower() for issue in issues))

    def test_rejects_nonempty_legacy_integrations(self):
        with tempfile.TemporaryDirectory() as directory:
            root = self.make_project(directory)
            lock = self.read_lock(root)
            lock["integrations"] = [{"name": "unexpected-plugin"}]
            self.write_lock(root, lock)

            issues = validate_project(root)

            self.assertTrue(any("integrations must be empty" in issue.lower() for issue in issues))


if __name__ == "__main__":
    unittest.main()
