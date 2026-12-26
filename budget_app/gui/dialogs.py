"""작은 창: 카테고리, 예산, 반복 내역, 가져오기, 내보내기, 백업."""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk
from typing import TYPE_CHECKING

from budget_app.csv_io import ImportResult
from budget_app.gui.controller import FormError, FormValues

if TYPE_CHECKING:
    from budget_app.gui.app import App


class Dialog(tk.Toplevel):
    def __init__(self, app: App, title: str) -> None:
        super().__init__(app.root)
        self.app = app
        self.title(title)
        self.transient(app.root)
        self.geometry(f"+{app.root.winfo_rootx() + 80}+{app.root.winfo_rooty() + 60}")
        self.bind("<Escape>", lambda event: self.destroy())
        self.body = ttk.Frame(self, padding=10)
        self.body.pack(fill="both", expand=True)
        if app.root.winfo_viewable():  # 숨긴 창(테스트)에서는 grab 할 수 없다.
            self.wait_visibility()
            self.grab_set()


class CategoryDialog(Dialog):
    def __init__(self, app: App) -> None:
        app.controller.categories()  # 읽을 수 없으면 창을 만들지 않는다.
        super().__init__(app, "카테고리")
        self.name_var = tk.StringVar(self)
        self.replace_var = tk.StringVar(self)
        self.listbox = tk.Listbox(self.body, height=10, exportselection=False)
        self.listbox.pack(fill="both", expand=True)
        self.listbox.bind("<<ListboxSelect>>", lambda event: self.on_pick())
        row = ttk.Frame(self.body)
        row.pack(fill="x", pady=6)
        entry = ttk.Entry(row, textvariable=self.name_var)
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", lambda event: self.add())
        ttk.Button(row, text="추가", command=self.add).pack(side="left", padx=(6, 0))
        self.hint = ttk.Label(self.body, text="사용 중입니다. 옮길 카테고리를 고른 뒤 다시 삭제하세요.",
                              style="Error.TLabel", wraplength=260)
        self.replace_box = ttk.Combobox(self.body, textvariable=self.replace_var, state="readonly")
        self.remove_button = ttk.Button(self.body, text="삭제", command=self.remove)
        self.remove_button.pack(anchor="e")
        entry.focus_set()
        self.fill()

    def fill(self) -> None:
        self.listbox.delete(0, "end")
        self.listbox.insert("end", *self.app.controller.categories())
        self.on_pick()

    def selected(self) -> str | None:
        selection = self.listbox.curselection()
        return self.listbox.get(selection[0]) if selection else None

    def on_pick(self) -> None:
        self.replace_var.set("")
        self.hint.pack_forget()
        self.replace_box.pack_forget()

    def add(self) -> None:
        if self.app.run(lambda: self.app.controller.add_category(self.name_var.get())):
            self.name_var.set("")
            self.app.reload()
            self.fill()

    def remove(self) -> None:
        name = self.selected()
        if name is None:
            return

        def attempt() -> None:
            moved, rules = self.app.controller.category_usage(name)
            target = self.replace_var.get()
            if (moved or rules) and not target:
                self.replace_box["values"] = [n for n in self.app.controller.categories() if n != name]
                self.hint.pack(before=self.remove_button, anchor="w")
                self.replace_box.pack(before=self.remove_button, fill="x", pady=4)
                return
            if moved or rules:
                extra = f"과 반복 규칙 {rules}개" if rules else ""
                question = f"거래 {moved}건{extra}을 {target}(으)로 옮기고 삭제할까요?"
            else:
                question = f"카테고리 '{name}'을(를) 삭제할까요?"
            if self.app.ask(question):
                self.app.controller.remove_category(name, target or None)
                self.app.reload()
                self.fill()

        self.app.run_busy(attempt)


class BudgetDialog(Dialog):
    def __init__(self, app: App) -> None:
        month = app.controller.month
        super().__init__(app, f"예산 설정 - {month}")
        self.amount_var = tk.StringVar(self)
        row = ttk.Frame(self.body)
        row.pack(fill="x")
        ttk.Label(row, text=f"{month} 예산").pack(side="left")
        entry = ttk.Entry(row, textvariable=self.amount_var, width=14)
        entry.pack(side="left", padx=6)
        entry.bind("<Return>", lambda event: self.save())
        ttk.Button(row, text="저장", command=self.save).pack(side="left")
        self.tree = ttk.Treeview(self.body, columns=("month", "amount"), show="headings", height=8)
        for name, title, anchor in (("month", "월", "w"), ("amount", "예산", "e")):
            self.tree.heading(name, text=title)
            self.tree.column(name, width=130, anchor=anchor)
        self.tree.pack(fill="both", expand=True, pady=(8, 0))
        entry.focus_set()
        self.app.run(self.fill)

    def fill(self) -> None:
        self.tree.delete(*self.tree.get_children())
        for budget in self.app.controller.budgets():
            self.tree.insert("", "end", iid=budget.month, values=(budget.month, f"{budget.amount:,}"))
            if budget.month == self.app.controller.month:
                self.amount_var.set(f"{budget.amount:,}")

    def save(self) -> None:
        if self.app.run(lambda: self.app.controller.set_budget(self.amount_var.get())):
            self.app.set_status("예산 저장 완료")
            self.app.reload()
            self.app.run(self.fill)


RULE_FIELDS = (("type", "타입"), ("day", "일자"), ("amount", "금액"), ("category", "카테고리"),
               ("memo", "메모"), ("tags", "태그"))


class RecurringDialog(Dialog):
    def __init__(self, app: App) -> None:
        categories = app.controller.categories()  # 읽을 수 없으면 창을 만들지 않는다.
        super().__init__(app, "반복 내역")
        self.vars = {name: tk.StringVar(self) for name, _ in RULE_FIELDS}
        self.vars["type"].set("expense")
        self.error_var = tk.StringVar(self)

        columns = ("id", "type", "day", "amount", "category", "memo", "tags")
        titles = ("ID", "타입", "일자", "금액", "카테고리", "메모", "태그")
        self.tree = ttk.Treeview(self.body, columns=columns, show="headings", height=8,
                                 selectmode="browse")
        for name, title, width in zip(columns, titles, (80, 50, 40, 90, 90, 130, 90)):
            self.tree.heading(name, text=title)
            self.tree.column(name, width=width, anchor="e" if name == "amount" else "w")
        self.tree.pack(fill="both", expand=True)
        ttk.Button(self.body, text="선택 삭제", command=self.remove).pack(anchor="e", pady=4)

        form = ttk.LabelFrame(self.body, text="새 반복 내역", padding=6)
        form.pack(fill="x")
        for index, (name, title) in enumerate(RULE_FIELDS):
            row, column = divmod(index, 3)
            ttk.Label(form, text=title).grid(row=row, column=column * 2, sticky="e", padx=(8, 4), pady=2)
            if name == "type":
                widget: ttk.Widget = ttk.Frame(form)
                for text, value in (("지출", "expense"), ("수입", "income")):
                    ttk.Radiobutton(widget, text=text, value=value,
                                    variable=self.vars[name]).pack(side="left")
            elif name == "category":
                widget = ttk.Combobox(form, textvariable=self.vars[name], width=12, state="readonly",
                                      values=categories)
            else:
                widget = ttk.Entry(form, textvariable=self.vars[name], width=14)
                widget.bind("<Return>", lambda event: self.add())
            widget.grid(row=row, column=column * 2 + 1, sticky="w")
        ttk.Button(form, text="추가", command=self.add).grid(row=2, column=5, sticky="e", pady=4)
        ttk.Label(self.body, textvariable=self.error_var, style="Error.TLabel").pack(anchor="w")
        self.apply_button = ttk.Button(self.body, command=self.apply,
                                       text=f"선택한 달({app.controller.month})에 적용")
        self.apply_button.pack(anchor="e")
        self.app.run(self.fill)

    def fill(self) -> None:
        self.tree.delete(*self.tree.get_children())
        for rule in self.app.controller.rules():
            self.tree.insert("", "end", iid=rule.id, values=(
                rule.id, "지출" if rule.type == "expense" else "수입", rule.day, f"{rule.amount:,}",
                rule.category, " ".join(rule.memo.splitlines()), ",".join(rule.tags)))

    def add(self) -> None:
        self.error_var.set("")
        values = {name: var.get() for name, var in self.vars.items()}
        day = values.pop("day")

        def attempt() -> None:
            try:
                self.app.controller.add_rule(day, FormValues(date="", **values))
            except FormError as error:
                self.error_var.set("\n".join(
                    f"{problem.cause} {problem.hint}" for problem in error.errors.values()))
                return
            for name in ("day", "amount", "memo", "tags"):
                self.vars[name].set("")
            self.fill()

        self.app.run(attempt)

    def remove(self) -> None:
        selection = self.tree.selection()
        if not selection:
            return
        rule = self.tree.set(selection[0])
        detail = f"{selection[0]} (매월 {rule['day']}일 {rule['category']} {rule['amount']}원)"
        if self.app.ask(f"반복 내역 {detail}을 삭제할까요?"):
            self.app.run(lambda: self.app.controller.remove_rule(selection[0]))
            self.app.run(self.fill)

    def apply(self) -> None:
        def attempt() -> None:
            created, skipped = self.app.controller.apply_rules()
            self.app.set_status(f"생성 {created}건, 건너뜀 {skipped}건")

        self.app.run_busy(attempt)
        self.app.reload()


CSV_TYPES = (("CSV", "*.csv"), ("모든 파일", "*.*"))


class ImportResultDialog(Dialog):
    def __init__(self, app: App, result: ImportResult) -> None:
        super().__init__(app, "가져오기 결과")
        scroll = ttk.Scrollbar(self.body, orient="vertical")
        self.text = tk.Text(self.body, width=60, height=12, wrap="word", yscrollcommand=scroll.set)
        scroll.configure(command=self.text.yview)
        scroll.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)
        lines = [f"imported={result.imported}, skipped={result.skipped}", *result.errors]
        self.text.insert("1.0", "\n".join(lines))
        self.text.configure(state="disabled")


def import_csv_dialog(app: App) -> ImportResultDialog | None:
    name = filedialog.askopenfilename(parent=app.root, title="가져올 CSV", filetypes=CSV_TYPES)
    if not name:
        return None
    done: list[ImportResult] = []
    app.run_busy(lambda: done.append(app.controller.import_file(Path(name))))
    if not done:
        return None
    app.reload()
    return ImportResultDialog(app, done[0])


class ExportDialog(Dialog):
    def __init__(self, app: App) -> None:
        super().__init__(app, "내보내기")
        self.mode_var = tk.StringVar(self, "month")
        self.from_var = tk.StringVar(self)
        self.to_var = tk.StringVar(self)
        ttk.Radiobutton(self.body, text=f"선택한 달 ({app.controller.month})", value="month",
                        variable=self.mode_var).grid(row=0, column=0, columnspan=4, sticky="w")
        ttk.Radiobutton(self.body, text="기간", value="range",
                        variable=self.mode_var).grid(row=1, column=0, columnspan=4, sticky="w")
        for column, (label, var) in enumerate((("시작일", self.from_var), ("종료일", self.to_var))):
            ttk.Label(self.body, text=label).grid(row=2, column=column * 2, padx=(8, 4))
            entry = ttk.Entry(self.body, textvariable=var, width=12)
            entry.grid(row=2, column=column * 2 + 1)
            # 키가 아니라 내용 변경을 본다. Tab이나 Esc가 방식을 바꾸지 않게 한다.
            var.trace_add("write", lambda *_: self.mode_var.set("range"))
            entry.bind("<Return>", lambda event: self.export())
        ttk.Button(self.body, text="내보내기", command=self.export).grid(
            row=3, column=0, columnspan=4, sticky="e", pady=(10, 0))

    def export(self) -> None:
        if self.mode_var.get() == "month":
            period = (self.app.controller.month, None, None)
        else:
            period = (None, self.from_var.get().strip() or None, self.to_var.get().strip() or None)
        # 파일을 고르기 전에 기간부터 확인한다.
        if not self.app.run(lambda: self.app.controller.export_period(*period)):
            return
        name = filedialog.asksaveasfilename(parent=self, title="CSV로 내보내기", filetypes=CSV_TYPES,
                                            defaultextension=".csv", initialfile="export.csv")
        if not name:
            return

        def write() -> None:
            count = self.app.controller.export_file(Path(name), *period)
            self.app.set_status(f"{Path(name).name} ({count} records)")

        if self.app.run_busy(write):
            self.destroy()


def backup_now(app: App) -> None:
    app.run(lambda: app.set_status(f"백업: {app.controller.backup()}"))
