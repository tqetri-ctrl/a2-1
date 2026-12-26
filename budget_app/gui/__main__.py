"""python -m budget_app.gui [-data-dir <폴더>]"""
import argparse
import sys
import tkinter as tk
from datetime import date
from pathlib import Path

from budget_app.decorators import close_logging, setup_logging
from budget_app.errors import AppError
from budget_app.gui import app as gui_app
from budget_app.gui.controller import Controller
from budget_app.repository import init_data_dir


def _enable_dpi_awareness() -> None:
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):  # Windows가 아니거나 지원하지 않는 버전
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m budget_app.gui", description="콘솔 가계부의 화면 버전")
    parser.add_argument("-data-dir", "--data-dir", default="data", help="데이터 폴더 (기본 ./data)")
    data_dir = Path(parser.parse_args(argv).data_dir)
    _enable_dpi_awareness()
    try:
        try:
            init_data_dir(data_dir)
            setup_logging(data_dir)
        except (AppError, OSError) as error:
            root = tk.Tk()
            root.withdraw()
            text = (f"{error.cause}\n\n{error.hint}" if isinstance(error, AppError)
                    else f"데이터 폴더를 사용할 수 없습니다: {error}")
            gui_app.messagebox.showerror(gui_app.TITLE, text)
            root.destroy()
            return 1
        root = tk.Tk()
        window = gui_app.App(root, Controller(data_dir, date.today()))
        window.refresh()
        root.mainloop()
        return 0
    finally:
        close_logging()


if __name__ == "__main__":
    sys.exit(main())
