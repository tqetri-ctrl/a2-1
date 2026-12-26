import contextlib
import io

from budget_app.decorators import (close_logging, handle_errors, log_call, measure_time,
                                   setup_logging)
from budget_app.errors import AppError
from tests.helpers import TempDirCase, run_cli


def call(function):
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        code = function()
    return code, err.getvalue()


def raising(error):
    @handle_errors
    def command() -> int:
        raise error

    return command


class DecoratorTest(TempDirCase):
    def test_app_error(self):
        self.assertEqual(call(raising(AppError("c", "h"))), (1, "[오류] c\n[힌트] h\n"))

    def test_other_errors_have_no_traceback(self):
        for error in (RuntimeError("x"), EOFError(), KeyboardInterrupt(), PermissionError("p"),
                      UnicodeDecodeError("utf-8", b"\xff", 0, 1, "x")):
            code, err = call(raising(error))
            self.assertEqual(code, 1)
            self.assertIn("[힌트]", err)
            self.assertNotIn("Traceback", err)

    def test_logging_and_timing(self):
        self.dir.mkdir()
        setup_logging(self.dir)
        self.addCleanup(close_logging)

        @handle_errors
        @log_call
        @measure_time
        def sample_command() -> int:
            return 0

        self.assertEqual(sample_command(), 0)
        self.assertEqual(sample_command.__name__, "sample_command")
        close_logging()
        log = (self.dir / "app.log").read_text(encoding="utf-8")
        self.assertIn("sample_command", log)
        self.assertIn("ms", log)

    def test_data_dir_is_a_file(self):
        self.dir.write_text("x", encoding="utf-8")
        code, _, err = run_cli(["list"], self.dir)
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err)

    def test_first_run_notice(self):
        _, _, err = run_cli(["list"], self.dir)
        self.assertIn("[안내]", err)
        self.assertTrue((self.dir / "categories.jsonl").exists())
