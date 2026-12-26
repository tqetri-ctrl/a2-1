"""창을 숨긴 채 GUI를 시험하기 위한 도구."""
import tkinter as tk
from datetime import date
from unittest import mock

from budget_app.gui.app import App
from budget_app.gui.controller import Controller
from budget_app.repository import init_data_dir
from tests.helpers import TempDirCase


class GuiCase(TempDirCase):
    def setUp(self) -> None:
        super().setUp()
        init_data_dir(self.dir)
        try:
            self.root = tk.Tk()
        except tk.TclError as error:  # 화면이 없는 환경
            self.skipTest(str(error))
        self.root.withdraw()
        self.addCleanup(self._destroy)
        self.shown: list[tuple[str, str]] = []
        self.answer = True
        box = mock.patch("budget_app.gui.app.messagebox").start()
        self.addCleanup(mock.patch.stopall)
        box.showerror.side_effect = lambda title, text, **_: self.shown.append(("error", text))
        box.askyesno.side_effect = lambda title, text, **_: (
            self.shown.append(("ask", text)) or self.answer)
        self.controller = Controller(self.dir, lambda: date(2024, 1, 20))
        self.app = App(self.root, self.controller)

    def _destroy(self) -> None:
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def errors(self) -> str:
        return " ".join(text for kind, text in self.shown if kind == "error")
