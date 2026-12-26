import contextlib
import io
from unittest import mock

from budget_app.errors import AppError
from budget_app.gui.__main__ import main
from tests.gui_helpers import GuiCase
from tests.helpers import TempDirCase


class AppTest(GuiCase):
    def test_window(self):
        self.assertIn(str(self.dir.resolve()), self.root.title())
        self.assertEqual(self.root.minsize(), (960, 600))

    def test_errors_have_no_traceback(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.app.show_error(AppError, AppError("원인", "힌트"), None)
            self.app.show_error(RuntimeError, RuntimeError("x"), None)
            self.app.show_error(PermissionError, PermissionError("잠김"), None)
        self.assertEqual(self.shown[0][1], "원인\n\n힌트")
        self.assertIn("app.log", self.shown[1][1])
        self.assertIn("파일을 처리할 수 없습니다", self.shown[2][1])
        self.assertNotIn("Traceback", err.getvalue())
        self.assertEqual(self.root.report_callback_exception, self.app.show_error)


class StartupTest(TempDirCase):
    def test_bad_data_dir(self):
        self.dir.write_text("x", encoding="utf-8")
        with mock.patch("budget_app.gui.app.messagebox") as box, mock.patch("tkinter.Tk"):
            self.assertEqual(main(["-data-dir", str(self.dir)]), 1)
        box.showerror.assert_called_once()
