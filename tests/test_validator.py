import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from softmage.validator import validate_project


class ValidateProjectTests(unittest.TestCase):
    def test_validates_required_instructions_and_security_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "AGENTS.md").write_text(
                "1. System and platform safety restrictions\n"
                "2. Runtime permissions and security policies\n",
                encoding="utf-8",
            )
            (root / "softmage.lock.json").write_text(
                json.dumps({"integrations": [
                    {"name": "a", "repository": "https://github.com/acme/a", "commit": "a" * 40, "license": "MIT"}
                ]}),
                encoding="utf-8",
            )
            (root / ".softmage").mkdir()
            state = "# SoftMage Project State\n" + "".join(
                f"\n## {heading}\n" for heading in (
                    "Project Objective", "Current Phase", "Current Task", "Completed Work",
                    "Files Modified", "Important Decisions", "Tests Executed", "Test Results",
                    "Known Issues", "Pending Tasks", "Next Recommended Action", "Last Updated",
                )
            )
            (root / ".softmage/state.md").write_text(state, encoding="utf-8")
            for playbook in ("bug-fix", "security-review"):
                path = root / "playbooks" / playbook / "PLAYBOOK.md"
                path.parent.mkdir(parents=True)
                path.write_text("# Playbook\n", encoding="utf-8")
            config = {
                "plugins": ["github:acme/a#" + "a" * 40],
                "permissions": [
                    {"action": "shell", "resource": "*", "effect": "ask"},
                    {"action": "external_directory", "resource": "*", "effect": "ask"},
                    {"action": "subagent", "resource": "*", "effect": "deny"},
                    {"action": "skill", "resource": "dispatching-parallel-agents", "effect": "deny"},
                    {"action": "skill", "resource": "subagent-driven-development", "effect": "deny"},
                    {"action": "skill", "resource": "ponytail-task-to-pr", "effect": "deny"},
                ],
                "policies": [
                    {"action": "tool.use", "resource": "subagent:*", "effect": "deny"}
                ],
            }
            (root / "opencode.jsonc").write_text(json.dumps(config), encoding="utf-8")

            self.assertEqual(validate_project(root), [])

    def test_reports_missing_hard_subagent_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "opencode.jsonc").write_text('{"permissions":[]}', encoding="utf-8")

            issues = validate_project(root)

            self.assertTrue(any("subagent" in issue.lower() for issue in issues))

    def test_detects_lock_commit_not_pinned_in_opencode_config(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "softmage.lock.json").write_text(json.dumps({
                "integrations": [
                    {"name": "a", "repository": "https://github.com/acme/a", "commit": "b" * 40, "license": "MIT"}
                ]
            }), encoding="utf-8")
            (root / "opencode.jsonc").write_text(json.dumps({"plugins": ["github:acme/a#tag"]}), encoding="utf-8")

            issues = validate_project(root)

            self.assertTrue(any(re.search("pin|lock", issue, re.I) for issue in issues))


if __name__ == "__main__":
    unittest.main()
