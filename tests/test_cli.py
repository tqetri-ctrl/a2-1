import os
import subprocess
import sys

from tests.helpers import TempDirCase, run_cli


class CliTest(TempDirCase):
    def test_help_on_every_command(self):
        for cmd in ([], ["add"], ["list"], ["category", "add"], ["budget", "set"], ["recurring", "apply"]):
            for flag in ("-h", "-help", "--help"):
                code, out, _ = run_cli([*cmd, flag], self.dir)
                self.assertEqual(code, 0, (cmd, flag))
                self.assertIn("usage", out)

    def test_unknown_option_is_usage_error(self):
        code, _, err = run_cli(["list", "-nope"], self.dir)
        self.assertEqual(code, 2)
        self.assertIn("[힌트]", err)
        self.assertNotIn("Traceback", err)

    def test_module_runs(self):
        result = subprocess.run(
            [sys.executable, "-m", "budget_app", "-help"], capture_output=True,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
        self.assertEqual(result.returncode, 0)
