"""작은 창: 카테고리, 예산, 반복 내역, 가져오기, 내보내기, 백업."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from budget_app.gui.app import App


class Dialog(tk.Toplevel):
    def __init__(self, app: App, title: str) -> None:
        super().__init__(app.root)
        self.app = app
        self.title(title)
        self.transient(app.root)
        self.bind("<Escape>", lambda event: self.destroy())
        self.body = ttk.Frame(self, padding=10)
        self.body.pack(fill="both", expand=True)
        if app.root.winfo_viewable():  # 숨긴 창(테스트)에서는 grab 할 수 없다.
            self.wait_visibility()
            self.grab_set()


class CategoryDialog(Dialog):
    def __init__(self, app: App) -> None:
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

        self.app.run(attempt)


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
