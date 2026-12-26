import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from budget_app.cli import main


def run_cli(args: list[str], data_dir: Path, inputs: list[str] = []) -> tuple[int, str, str]:
    feed = iter(inputs)

    def fake_input(prompt: str = "") -> str:
        print(prompt, end="")
        try:
            return next(feed)
        except StopIteration:
            raise EOFError from None

    out, err = io.StringIO(), io.StringIO()
    with mock.patch("builtins.input", fake_input), contextlib.redirect_stdout(out), \
            contextlib.redirect_stderr(err):
        code = main([*args, "-data-dir", str(data_dir)])
    return code, out.getvalue(), err.getvalue()


class TempDirCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "data"
