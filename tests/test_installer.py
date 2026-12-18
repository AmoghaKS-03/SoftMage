import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from softmage.installer import init_project, install_project, uninstall_dry_run, uninstall_project
from softmage.validator import validate_project


class InitProjectTests(unittest.TestCase):
    def test_init_creates_state_and_preserves_existing_instructions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            instructions = root / "AGENTS.md"
            instructions.write_text("user instructions\n", encoding="utf-8")

            created = init_project(root)

            self.assertIn(".softmage/state.md", created)
            self.assertEqual(instructions.read_text(encoding="utf-8"), "user instructions\n")
            self.assertTrue((root / ".softmage/state.md").is_file())

    def test_init_is_idempotent_and_does_not_overwrite_state(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state_dir = root / ".softmage"
            state_dir.mkdir()
            state = state_dir / "state.md"
            state.write_text("keep this\n", encoding="utf-8")

            created = init_project(root)

            self.assertEqual(created, [])
            self.assertEqual(state.read_text(encoding="utf-8"), "keep this\n")

    def test_install_requires_approval_to_merge_existing_config(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "opencode.jsonc"
            config.write_text('{"model":"keep"}\n', encoding="utf-8")

            with self.assertRaises(PermissionError):
                install_project(root)

            self.assertEqual(config.read_text(encoding="utf-8"), '{"model":"keep"}\n')

    def test_install_creates_a_missing_project_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "new" / "project"

            install_project(root)

            self.assertTrue((root / "opencode.jsonc").is_file())
            self.assertTrue((root / "AGENTS.md").is_file())
            self.assertEqual(validate_project(root), [])

    def test_install_backs_up_and_preserves_existing_config_values(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "opencode.jsonc"
            original = '{"model":"keep"}\n'
            config.write_text(original, encoding="utf-8")

            created = install_project(root, approved=True)

            installed = json.loads(config.read_text(encoding="utf-8"))
            backups = list((root / ".softmage/backups").glob("opencode-*.jsonc"))
            self.assertEqual(installed["model"], "keep")
            self.assertIn("plugins", installed)
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(encoding="utf-8"), original)
            self.assertIn(backups[0].relative_to(root).as_posix(), created)

    def test_install_merges_jsonc_comments_and_trailing_commas(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "opencode.jsonc"
            original = "{\n  // Keep the user's model selection\n  \"model\": \"keep\",\n}\n"
            config.write_text(original, encoding="utf-8")

            install_project(root, approved=True)

            installed = json.loads(config.read_text(encoding="utf-8"))
            self.assertEqual(installed["model"], "keep")

    def test_uninstall_removes_only_unchanged_files_created_by_softmage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "AGENTS.md").write_text("user-owned\n", encoding="utf-8")
            install_project(root)

            planned = uninstall_dry_run(root)
            self.assertNotIn("AGENTS.md", planned)
            self.assertTrue(any("opencode.jsonc" in item for item in planned))

            removed = uninstall_project(root, approved=True)

            self.assertNotIn("AGENTS.md", removed)
            self.assertEqual((root / "AGENTS.md").read_text(encoding="utf-8"), "user-owned\n")
            self.assertFalse((root / ".softmage/state.md").exists())
            self.assertFalse((root / ".softmage/managed.json").exists())
            self.assertTrue((root / ".softmage/backups").is_dir())

    def test_uninstall_ignores_manifest_paths_outside_project(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            root = base / "project"
            root.mkdir()
            outside = base / "keep.txt"
            outside.write_text("user data\n", encoding="utf-8")
            manifest = {
                "files": {"../keep.txt": hashlib.sha256(outside.read_bytes()).hexdigest()},
                "config": {},
            }
            (root / ".softmage").mkdir()
            (root / ".softmage/managed.json").write_text(json.dumps(manifest), encoding="utf-8")

            uninstall_project(root, approved=True)

            self.assertEqual(outside.read_text(encoding="utf-8"), "user data\n")

    def test_uninstall_does_not_remove_unrecognized_config_values_from_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".softmage").mkdir()
            config = {"plugins": ["user-plugin"], "permissions": [], "policies": []}
            (root / "opencode.jsonc").write_text(json.dumps(config), encoding="utf-8")
            manifest = {"files": {}, "config": {"plugins": ["user-plugin"]}}
            (root / ".softmage/managed.json").write_text(json.dumps(manifest), encoding="utf-8")

            uninstall_project(root, approved=True)

            remaining = json.loads((root / "opencode.jsonc").read_text(encoding="utf-8"))
            self.assertEqual(remaining["plugins"], ["user-plugin"])



if __name__ == "__main__":
    unittest.main()
