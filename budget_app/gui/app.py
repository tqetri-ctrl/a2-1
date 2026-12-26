"""메인 창: 영역 배치, 오류 처리, 단축키, 상태 메시지."""
import tkinter as tk
from collections.abc import Callable
from tkinter import messagebox, ttk
from tkinter import font as tkfont
from types import TracebackType

from budget_app.decorators import logger
from budget_app.errors import AppError
from budget_app.gui.controller import Controller
from budget_app.gui.dashboard import SearchPanel, SummaryPanel, TransactionTable
from budget_app.gui.dialogs import (BudgetDialog, CategoryDialog, ExportDialog, RecurringDialog,
                                    backup_now, import_csv_dialog)
from budget_app.gui.form import TransactionForm

FONT = "맑은 고딕"
TITLE = "용돈 기입장"


def _style(root: tk.Tk) -> None:
    style = ttk.Style(root)
    style.theme_use("vista" if "vista" in style.theme_names() else "clam")
    for name in ("TkDefaultFont", "TkTextFont", "TkHeadingFont", "TkMenuFont"):
        tkfont.nametofont(name, root=root).configure(family=FONT, size=10)
    line = tkfont.nametofont("TkDefaultFont", root=root).metrics("linespace")
    style.configure("Treeview", rowheight=line + 6)
    # vista 테마의 진행 막대는 색을 바꿀 수 없어 clam의 막대를 빌려 쓴다.
    style.element_create("Flat.pbar", "from", "clam", "Horizontal.Progressbar.pbar")
    for name, color in (("Under", "#2563eb"), ("Over", "#dc2626")):
        style.layout(f"{name}.Horizontal.TProgressbar", [("Horizontal.Progressbar.trough", {
            "sticky": "nswe",
            "children": [("Flat.pbar", {"side": "left", "sticky": "ns"})]})])
        style.configure(f"{name}.Horizontal.TProgressbar", background=color)
    style.configure("Error.TLabel", foreground="#dc2626")


class App:
    def __init__(self, root: tk.Tk, controller: Controller) -> None:
        self.root = root
        self.controller = controller
        self.status = tk.StringVar(root)
        self.refreshers: list[Callable[[], None]] = []
        self._selecting = False
        _style(root)
        root.report_callback_exception = self.show_error
        root.title(f"{TITLE} - {controller.data_dir.resolve()}")
        scale = max(1.0, root.winfo_fpixels("1i") / 96)
        width = min(int(1100 * scale), root.winfo_screenwidth())
        height = min(int(700 * scale), root.winfo_screenheight())
        root.geometry(f"{width}x{height}")
        root.minsize(min(int(960 * scale), width), min(int(600 * scale), height))
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)
        self.top = ttk.Frame(root, padding=8)
        self.left = ttk.Frame(root, padding=(8, 0))
        self.right = ttk.Frame(root, padding=(8, 0))
        self.bottom = ttk.Frame(root, padding=8)
        self.top.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.left.grid(row=1, column=0, sticky="nsew")
        self.right.grid(row=1, column=1, sticky="ns")
        self.bottom.grid(row=2, column=0, columnspan=2, sticky="ew")
        ttk.Label(self.bottom, textvariable=self.status).pack(side="right")
        self.summary_panel = SummaryPanel(self.top, self)
        self.search_panel = SearchPanel(self.left, self)
        self.table = TransactionTable(self.left, self)
        self.form = TransactionForm(self.right, self)
        self.refreshers += [self.summary_panel.refresh, self.search_panel.refresh,
                            self.form.refresh_categories, self.table.refresh]
        self.table.tree.bind("<<TreeviewSelect>>", lambda event: self.on_select())
        self.table.tree.bind("<Double-1>", lambda event: self.form.entries["amount"].focus_set())
        self.table.tree.bind("<Delete>", lambda event: self.delete_selected())
        self.table.tree.bind("<Button-3>", self.context_menu)
        for label, action in (("수정", self.edit_selected), ("삭제", self.delete_selected),
                              ("같은 내용으로 새로 입력", self.copy_selected)):
            self.table.menu.add_command(label=label, command=action)
        self.shortcuts: dict[str, Callable[[], object]] = {
            "<Control-n>": self.new_transaction,
            "<Control-s>": self.form.save,
            "<Control-f>": self.search_panel.first_entry.focus_set,
            "<Escape>": self.form.cancel,
            "<Alt-Left>": lambda: self.summary_panel.shift(-1),
            "<Alt-Right>": lambda: self.summary_panel.shift(1),
            "<F5>": self.reload,
        }
        for sequence, action in self.shortcuts.items():
            root.bind(sequence, lambda event, action=action: action())
            if sequence.startswith("<Control-"):  # Caps Lock이 켜지면 대문자로 들어온다.
                root.bind(sequence[:-2] + sequence[-2].upper() + ">",
                          lambda event, action=action: action())
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<FocusIn>", lambda event: self.roll_date())  # 날짜가 바뀐 뒤 돌아온 경우
        self.form.add_category_button.configure(command=lambda: CategoryDialog(self))
        self.summary_panel.budget_button.configure(command=lambda: BudgetDialog(self))
        for label, action in (("카테고리", lambda: CategoryDialog(self)),
                              ("반복 내역", lambda: RecurringDialog(self)),
                              ("가져오기", lambda: import_csv_dialog(self)),
                              ("내보내기", lambda: ExportDialog(self)),
                              ("백업", lambda: backup_now(self))):
            ttk.Button(self.bottom, text=label, command=action).pack(side="left", padx=(0, 6))

    def new_transaction(self) -> None:
        self.form.cancel()
        self.form.entries["date"].focus_set()

    def edit_selected(self) -> None:
        self.on_select()
        self.form.entries["amount"].focus_set()

    def delete_selected(self) -> None:
        if self.table.selected_id() and self.table.selected_id() == self.form.tx_id:
            self.form.delete()

    def copy_selected(self) -> None:
        tx_id = self.table.selected_id()
        if tx_id is None:
            return

        def copy() -> None:
            tx = self.controller.get(tx_id)
            if tx is not None:
                if self.form.copy_from(tx):
                    self.table.select(None)

        self.run(copy)

    def context_menu(self, event: tk.Event) -> None:
        row = self.table.tree.identify_row(event.y)
        if not row:
            return
        self.table.select(row)
        self.on_select()
        if self.table.selected_id() == row:  # 변경 버리기를 거절하면 메뉴를 열지 않는다.
            self.table.menu.tk_popup(event.x_root, event.y_root)

    def on_select(self) -> None:
        # 확인 창이 떠 있는 동안 대기하던 선택 이벤트가 다시 들어오는 것을 막는다.
        if self._selecting:
            return
        self._selecting = True
        try:
            self._load_selected()
        finally:
            self._selecting = False

    def _load_selected(self) -> None:
        tx_id = self.table.selected_id()
        if tx_id is None or tx_id == self.form.tx_id:
            return
        if not self.form.confirm_discard():
            self.table.select(self.form.tx_id)
            return
        try:
            tx = self.controller.get(tx_id)
        except Exception as error:  # 다시 읽으면 같은 행이 또 선택되어 반복되므로 표를 비운다.
            self.table.clear()
            self.show_error(type(error), error, error.__traceback__)
            return
        if tx is None:
            self.table.select(self.form.tx_id)
            missing = AppError(f"없는 데이터입니다: id={tx_id}", "F5로 다시 읽어 주세요.")
            self.show_error(AppError, missing, None)
            self.refresh()
            return
        self.form.load(tx)

    def roll_date(self) -> None:
        self.form.roll_date()

    def busy(self, on: bool) -> None:
        self.root.configure(cursor="watch" if on else "")
        self.root.update_idletasks()

    def reload(self) -> None:
        """작은 창에서 데이터를 바꾼 뒤: 다시 읽고, 고치지 않은 폼은 새 값으로 맞춘다."""
        def sync() -> None:
            form = self.form
            if form.tx_id and not form.is_dirty():
                tx = self.controller.get(form.tx_id)
                if tx is None:
                    form.new()
                else:
                    form.load(tx)
            elif form.vars["category"].get() not in ("", *self.controller.categories()):
                form.drop_category()

        failure: Exception | None = None
        try:
            sync()
        except Exception as error:
            failure = error
        self.refresh(failure)

    def run_busy(self, action: Callable[[], object]) -> bool:
        """오래 걸릴 수 있는 작업: 대기 커서를 보이며 실행한다."""
        self.busy(True)
        try:
            return self.run(action)
        finally:
            self.busy(False)

    def set_status(self, text: str) -> None:
        self.status.set(text)

    def _parent(self) -> tk.Misc:
        """팝업이 작은 창 뒤에 숨지 않도록 지금 잡고 있는 창을 부모로 한다."""
        try:
            return self.root.grab_current() or self.root
        except (KeyError, tk.TclError):
            return self.root

    def ask(self, text: str) -> bool:
        return bool(messagebox.askyesno(TITLE, text, default="no", parent=self._parent()))

    def run(self, action: Callable[[], object]) -> bool:
        """동작을 실행하고 실패하면 팝업으로 알린다. 성공 여부를 반환한다."""
        try:
            action()
        except Exception as error:
            self.show_error(type(error), error, error.__traceback__)
            return False
        return True

    def show_error(self, exc_type: type[BaseException], exc: BaseException,
                   tb: TracebackType | None) -> None:
        if isinstance(exc, AppError):
            text = f"{exc.cause}\n\n{exc.hint}"
        elif isinstance(exc, UnicodeDecodeError):
            text = "파일을 UTF-8로 읽을 수 없습니다.\n\n파일을 UTF-8 인코딩으로 다시 저장하세요."
        elif isinstance(exc, OSError):
            text = f"파일을 처리할 수 없습니다: {exc}\n\n경로, 권한, 다른 프로그램의 사용 여부를 확인하세요."
        else:
            logger.error("unexpected error", exc_info=(exc_type, exc, tb))
            text = "예상하지 못한 오류가 발생했습니다. app.log를 확인하세요."
        messagebox.showerror(TITLE, text, parent=self._parent())

    def refresh(self, failure: Exception | None = None) -> None:
        """모든 영역을 파일에서 다시 읽는다. 오류는 한 번만 알리고 표를 비운다."""
        first = failure
        for update in self.refreshers:
            try:
                update()
            except Exception as error:
                first = first or error
        if first:
            self.table.clear()
            self.show_error(type(first), first, first.__traceback__)

    def close(self) -> None:
        if self.form.confirm_discard():
            self.root.destroy()
