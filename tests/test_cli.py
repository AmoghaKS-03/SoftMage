import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from softmage.cli import _sync_workspace, main
from softmage.sandbox import (
    SandboxResult,
    SandboxRuntime,
    SandboxUnavailableError,
)


class CliTests(unittest.TestCase):
    def test_sandbox_command_runs_only_through_manager_and_returns_container_status(self):
        output = io.StringIO()
        with patch("softmage.cli.SandboxManager") as manager:
            manager.return_value.run_project.return_value = SandboxResult(
                returncode=7,
                stdout="container output\n",
                stderr="container error\n",
            )
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output), tempfile.TemporaryDirectory() as directory:
                result = main([
                    "sandbox",
                    "--image",
                    "registry.example/test@sha256:" + "a" * 64,
                    "--path",
                    directory,
                    "--",
                    "python3",
                    "-c",
                    "raise SystemExit(7)",
                ])

        self.assertEqual(result, 7)
        self.assertIn("container output", output.getvalue())
        self.assertIn("container error", output.getvalue())
        manager.return_value.run_project.assert_called_once_with(
            Path(directory),
            ["python3", "-c", "raise SystemExit(7)"],
        )

    def test_sandbox_command_fails_closed_when_runtime_is_unavailable(self):
        output = io.StringIO()
        with patch("softmage.cli.SandboxManager") as manager:
            manager.return_value.run_project.side_effect = SandboxUnavailableError(
                "sandbox runtime unavailable"
            )
            with contextlib.redirect_stdout(output), tempfile.TemporaryDirectory() as directory:
                result = main([
                    "sandbox",
                    "--image",
                    "registry.example/test@sha256:" + "a" * 64,
                    "--path",
                    directory,
                    "--",
                    "echo",
                    "must-not-run-on-host",
                ])

        self.assertEqual(result, 1)
        self.assertIn("sandbox runtime unavailable", output.getvalue())
        self.assertNotIn("must-not-run-on-host", output.getvalue())
        manager.return_value.run_project.assert_called_once()

    def test_sandbox_check_reports_missing_engine_without_running_a_command(self):
        output = io.StringIO()
        with patch(
            "softmage.cli.detect_runtime",
            side_effect=SandboxUnavailableError("Docker engine unavailable"),
        ):
            with contextlib.redirect_stdout(output):
                result = main(["sandbox", "--check"])

        self.assertEqual(result, 1)
        self.assertIn("Docker engine unavailable", output.getvalue())

    def test_init_command_creates_project_state(self):
        with tempfile.TemporaryDirectory() as directory:
            result = main(["init", "--path", directory])
            self.assertEqual(result, 0)
            self.assertTrue((Path(directory) / ".softmage/state.md").is_file())

    def test_doctor_json_reports_python_and_project_status(self):
        report_data = {
            "softmage_version": "0.1.0",
            "checks": [
                {"name": "operating_system", "status": "PASS", "detail": "Ubuntu 24.04"},
                {"name": "python", "status": "PASS", "detail": "Python 3.12.3"},
                {"name": "git", "status": "PASS", "detail": "Git available"},
                {"name": "opencode", "status": "PASS", "detail": "OpenCode v2.6.0"},
                {
                    "name": "project_configuration",
                    "status": "NOT CONFIGURED",
                    "detail": "Project not initialized"
                }
            ]
        }

        output = io.StringIO()

        with patch("softmage.cli.doctor_report", return_value=report_data):
            with contextlib.redirect_stdout(output), tempfile.TemporaryDirectory() as directory:
                result = main(["doctor", "--json", "--path", directory])

        report = json.loads(output.getvalue())

        self.assertEqual(result, 0)
        self.assertIn("checks", report)

        python_check = next(
            check for check in report["checks"]
            if check["name"] == "python"
        )
        self.assertEqual(python_check["status"], "PASS")

        project_check = next(
            check for check in report["checks"]
            if check["name"] == "project_configuration"
        )
        self.assertEqual(project_check["status"], "NOT CONFIGURED")

    def test_validate_returns_failure_for_uninitialized_project(self):
        with contextlib.redirect_stdout(io.StringIO()), tempfile.TemporaryDirectory() as directory:
            result = main(["validate", "--path", directory])

        self.assertEqual(result, 1)

    def test_install_refuses_an_unsupported_python_without_changing_project(self):
        report_data = {
            "softmage_version": "0.1.0",
            "checks": [
                {"name": "operating_system", "status": "PASS", "detail": "Ubuntu 24.04"},
                {
                    "name": "python",
                    "status": "FAIL",
                    "detail": "Python 3.14.0 (requires Python 3.12)"
                },
                {"name": "git", "status": "PASS", "detail": "Git available"},
                {"name": "opencode", "status": "PASS", "detail": "OpenCode v2.6.0"}
            ]
        }

        output = io.StringIO()

        with patch("softmage.cli.doctor_report", return_value=report_data):
            with contextlib.redirect_stdout(output), tempfile.TemporaryDirectory() as directory:
                result = main(["install", "--path", directory])

                self.assertFalse((Path(directory) / "opencode.jsonc").exists())

        self.assertEqual(result, 1)
        self.assertIn("Python 3.12", output.getvalue())

    def test_install_reports_local_skills_without_claiming_plugin_fetch(self):
        report_data = {
            "checks": [
                {"name": name, "status": "PASS", "detail": "available"}
                for name in ("operating_system", "python", "git", "opencode")
            ]
        }
        output = io.StringIO()

        with patch("softmage.cli.doctor_report", return_value=report_data):
            with contextlib.redirect_stdout(output), tempfile.TemporaryDirectory() as directory:
                result = main(["install", "--path", directory])

        self.assertEqual(result, 0)
        self.assertIn("local skills", output.getvalue().lower())
        self.assertNotIn("fetch", output.getvalue().lower())


    def test_run_rejects_without_docker(self):
        output = io.StringIO()
        with patch(
            "softmage.cli.detect_runtime",
            side_effect=SandboxUnavailableError("Docker engine unavailable"),
        ):
            with contextlib.redirect_stdout(output), tempfile.TemporaryDirectory() as directory:
                result = main([
                    "run",
                    "--image",
                    "registry.example/test@sha256:" + "a" * 64,
                    "--path",
                    directory,
                    "echo",
                    "must-not-run-on-host",
                ])

        self.assertEqual(result, 1)
        self.assertIn("Docker engine unavailable", output.getvalue())

    def test_run_executes_through_sandbox_manager(self):
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            with patch("softmage.cli.detect_runtime") as detect_runtime:
                detect_runtime.return_value = SandboxRuntime("docker", "/usr/bin/docker")
                with patch("softmage.cli.prepare_workspace") as prepare_workspace:
                    workspace = Path(directory) / "workspace"
                    workspace.mkdir()
                    prepare_workspace.return_value = workspace
                    with patch("softmage.cli.SandboxManager") as manager:
                        manager.return_value.run_in_workspace.return_value = SandboxResult(
                            returncode=0, stdout="agent output\n", stderr=""
                        )
                        with contextlib.redirect_stdout(output):
                            result = main([
                                "run",
                                "--image",
                                "registry.example/test@sha256:" + "a" * 64,
                                "--path",
                                directory,
                                "write",
                                "hello",
                            ])

        self.assertEqual(result, 0)
        self.assertIn("agent output", output.getvalue())
        manager.return_value.run_in_workspace.assert_called_once()
        args, _ = manager.return_value.run_in_workspace.call_args
        self.assertEqual(args[0], workspace)
        self.assertEqual(
            args[1],
            [
                "opencode", "run", "--standalone", "--auto",
                "--model", "local", "--agent", "build", "write hello",
            ],
        )
        self.assertNotIn("must-not-run-on-host", output.getvalue())

    def test_run_syncs_workspace_changes_back(self):
        output = io.StringIO()
        directory = tempfile.TemporaryDirectory(delete=False)
        try:
            project = Path(directory.name) / "project"
            project.mkdir()
            (project / "original.py").write_text("print('original')\n")
            workspace = Path(directory.name) / "workspace"
            workspace.mkdir()
            (workspace / "original.py").write_text("print('modified')\n")
            (workspace / "new_file.py").write_text("print('new')\n")
            with patch("softmage.cli.detect_runtime") as detect_runtime:
                detect_runtime.return_value = SandboxRuntime("docker", "/usr/bin/docker")
                with patch("softmage.cli.prepare_workspace") as prepare_workspace:
                    prepare_workspace.return_value = workspace
                    with patch("softmage.cli.SandboxManager") as manager:
                        manager.return_value.run_in_workspace.return_value = SandboxResult(
                            returncode=0, stdout="done\n", stderr=""
                        )
                        with contextlib.redirect_stdout(output):
                            result = main([
                                "run",
                                "--image",
                                "registry.example/test@sha256:" + "a" * 64,
                                "--path",
                                str(project),
                                "update",
                                "code",
                            ])

            self.assertEqual(result, 0)
            self.assertEqual((project / "original.py").read_text(), "print('modified')\n")
            self.assertEqual((project / "new_file.py").read_text(), "print('new')\n")
        finally:
            directory.cleanup()

    def test_sync_workspace_copies_changed_and_new_files(self):
        with tempfile.TemporaryDirectory() as workspace_dir:
            workspace = Path(workspace_dir) / "workspace"
            workspace.mkdir()
            (workspace / "new_file.py").write_text("print('new')\n")
            (workspace / "modified.py").write_text("print('modified')\n")

            with tempfile.TemporaryDirectory() as root_dir:
                root = Path(root_dir)
                (root / "modified.py").write_text("print('original')\n")

                synced = _sync_workspace(workspace, root)

                self.assertIn("new_file.py", synced)
                self.assertIn("modified.py", synced)
                self.assertEqual((root / "new_file.py").read_text(), "print('new')\n")
                self.assertEqual((root / "modified.py").read_text(), "print('modified')\n")

    def test_sync_workspace_never_deletes_host_files(self):
        with tempfile.TemporaryDirectory() as workspace_dir:
            workspace = Path(workspace_dir) / "workspace"
            workspace.mkdir()

            with tempfile.TemporaryDirectory() as root_dir:
                root = Path(root_dir)
                (root / "host_only.py").write_text("print('host only')\n")

                synced = _sync_workspace(workspace, root)

                self.assertTrue((root / "host_only.py").exists())
                self.assertEqual((root / "host_only.py").read_text(), "print('host only')\n")

    def test_sync_workspace_skips_host_symlink_destination(self):
        """A pre-existing host symlink at the destination must not be followed.

        shutil.copy2 would open the destination for writing, following a
        symlink and writing outside the intended project directory.
        """
        with tempfile.TemporaryDirectory() as workspace_dir:
            workspace = Path(workspace_dir) / "workspace"
            workspace.mkdir()
            (workspace / "safe.py").write_text("print('safe')\n")

            with tempfile.TemporaryDirectory() as root_dir:
                root = Path(root_dir)
                outside = root / "outside.txt"
                outside.write_text("SENSITIVE_HOST_DATA\n")
                # Pre-existing host symlink at the destination path.
                (root / "safe.py").symlink_to(outside)

                synced = _sync_workspace(workspace, root)

                self.assertNotIn("safe.py", synced)
                # The outside target must not have been modified through the symlink.
                self.assertEqual(outside.read_text(), "SENSITIVE_HOST_DATA\n")
                # The symlink itself must still be a symlink, not replaced.
                self.assertTrue((root / "safe.py").is_symlink())

    def test_sync_workspace_skips_workspace_symlink(self):
        """A symlink inside the staged workspace must not be synchronized."""
        with tempfile.TemporaryDirectory() as workspace_dir:
            workspace = Path(workspace_dir) / "workspace"
            workspace.mkdir()
            outside = Path(workspace_dir) / "outside.txt"
            outside.write_text("SENSITIVE_HOST_DATA\n")
            (workspace / "link.py").symlink_to(outside)
            (workspace / "safe.py").write_text("print('safe')\n")

            with tempfile.TemporaryDirectory() as root_dir:
                root = Path(root_dir)

                synced = _sync_workspace(workspace, root)

                self.assertNotIn("link.py", synced)
                self.assertIn("safe.py", synced)

    def test_sync_workspace_skips_fifo(self):
        """A FIFO in the workspace must be skipped, not opened (which blocks)."""
        import stat

        with tempfile.TemporaryDirectory() as workspace_dir:
            workspace = Path(workspace_dir) / "workspace"
            workspace.mkdir()
            fifo_path = workspace / "blocker.fifo"
            os.mkfifo(fifo_path)
            (workspace / "safe.py").write_text("print('safe')\n")

            with tempfile.TemporaryDirectory() as root_dir:
                root = Path(root_dir)

                # This must return quickly without blocking on the FIFO.
                synced = _sync_workspace(workspace, root)

                self.assertNotIn("blocker.fifo", synced)
                self.assertIn("safe.py", synced)
                self.assertEqual((root / "safe.py").read_text(), "print('safe')\n")

    def test_sync_workspace_preserves_regular_file_over_symlink(self):
        """If the host destination is a regular file (not a symlink), it is updated."""
        with tempfile.TemporaryDirectory() as workspace_dir:
            workspace = Path(workspace_dir) / "workspace"
            workspace.mkdir()
            (workspace / "config.yaml").write_text("updated: true\n")

            with tempfile.TemporaryDirectory() as root_dir:
                root = Path(root_dir)
                (root / "config.yaml").write_text("original: true\n")

                synced = _sync_workspace(workspace, root)

                self.assertIn("config.yaml", synced)
                self.assertEqual((root / "config.yaml").read_text(), "updated: true\n")


if __name__ == "__main__":
    unittest.main()
