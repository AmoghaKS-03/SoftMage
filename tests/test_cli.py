import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from softmage.cli import main


class CliTests(unittest.TestCase):
    def test_init_command_creates_project_state(self):
        with tempfile.TemporaryDirectory() as directory:
            result = main(["init", "--path", directory])
            self.assertEqual(result, 0)
            self.assertTrue((Path(directory) / ".softmage/state.md").is_file())

    def test_doctor_json_reports_python_and_project_status(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), tempfile.TemporaryDirectory() as directory:
            result = main(["doctor", "--json", "--path", directory])

        report = json.loads(output.getvalue())
        self.assertEqual(result, 1)
        self.assertIn("checks", report)
        python_check = next(check for check in report["checks"] if check["name"] == "python")
        self.assertEqual(python_check["status"], "FAIL")

    def test_validate_returns_failure_for_uninitialized_project(self):
        with contextlib.redirect_stdout(io.StringIO()), tempfile.TemporaryDirectory() as directory:
            result = main(["validate", "--path", directory])
        self.assertEqual(result, 1)

    def test_install_refuses_an_unsupported_python_without_changing_project(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), tempfile.TemporaryDirectory() as directory:
            result = main(["install", "--path", directory])
            self.assertFalse((Path(directory) / "opencode.jsonc").exists())
        self.assertEqual(result, 1)
        self.assertIn("Python 3.12", output.getvalue())


if __name__ == "__main__":
    unittest.main()
