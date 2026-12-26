"""거래 입력/수정 폼."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

from budget_app.gui.controller import FormError, FormValues
from budget_app.models import Transaction

if TYPE_CHECKING:
    from budget_app.gui.app import App

FIELDS = ("date", "type", "category", "amount", "memo", "tags")
LABELS = {"date": "날짜", "type": "타입", "category": "카테고리", "amount": "금액",
          "memo": "메모", "tags": "태그"}


class TransactionForm:
    def __init__(self, parent: ttk.Frame, app: App) -> None:
        self.app = app
        self.tx_id: str | None = None
        self.title_var = tk.StringVar(parent)
        self.vars = {name: tk.StringVar(parent) for name in FIELDS}
        self.errors = {name: tk.StringVar(parent) for name in FIELDS}
        self.entries: dict[str, ttk.Widget] = {}
        self._baseline: tuple[str, ...] = ()

        frame = ttk.LabelFrame(parent, padding=8)
        frame.pack(fill="y", expand=True)
        ttk.Label(frame, textvariable=self.title_var).grid(row=0, column=0, columnspan=3, sticky="w")
        for index, name in enumerate(FIELDS):
            row = index * 2 + 1
            ttk.Label(frame, text=LABELS[name]).grid(row=row, column=0, sticky="e", padx=(0, 6))
            if name == "type":
                widget: ttk.Widget = ttk.Frame(frame)
                for text, value in (("지출", "expense"), ("수입", "income")):
                    button = ttk.Radiobutton(widget, text=text, value=value, variable=self.vars[name])
                    button.pack(side="left", padx=(0, 8))
                    button.bind("<Return>", lambda event: self.save())
            else:
                if name == "category":
                    widget = ttk.Combobox(frame, textvariable=self.vars[name], width=18, state="readonly")
                else:
                    widget = ttk.Entry(frame, textvariable=self.vars[name], width=20)
                widget.bind("<Return>", lambda event: self.save())
            widget.grid(row=row, column=1, sticky="w")
            self.entries[name] = widget
            ttk.Label(frame, textvariable=self.errors[name], style="Error.TLabel",
                      wraplength=220, justify="left").grid(row=row + 1, column=1, columnspan=2, sticky="w")
        self.add_category_button = ttk.Button(frame, text="+", width=3)
        self.add_category_button.grid(row=FIELDS.index("category") * 2 + 1, column=2, padx=4)

        buttons = ttk.Frame(frame)
        buttons.grid(row=len(FIELDS) * 2 + 1, column=0, columnspan=3, pady=8)
        ttk.Button(buttons, text="저장", command=self.save).pack(side="left")
        ttk.Button(buttons, text="새로 입력", command=self.cancel).pack(side="left", padx=4)
        self.delete_button = ttk.Button(buttons, text="삭제", command=self.delete)
        self.delete_button.pack(side="left")
        self.new()

    # 상태 ---------------------------------------------------------------
    def _current(self) -> tuple[str, ...]:
        return tuple(self.vars[name].get() for name in FIELDS)

    def _settle(self, tx_id: str | None) -> None:
        """지금 값을 저장된 상태로 삼는다."""
        self.tx_id = tx_id
        self._baseline = self._current()
        self.title_var.set(f"수정: {tx_id}" if tx_id else "새 거래")
        self.delete_button.state(["!disabled" if tx_id else "disabled"])
        for var in self.errors.values():
            var.set("")

    def is_dirty(self) -> bool:
        return self._current() != self._baseline

    def confirm_discard(self) -> bool:
        return not self.is_dirty() or self.app.ask("변경 내용을 버릴까요?")

    def new(self, keep: bool = False) -> None:
        """빈 폼. keep이면 연속 입력을 위해 날짜·타입·카테고리를 남긴다."""
        if not keep:
            self._default_date = self.app.controller.today.isoformat()
            self.vars["date"].set(self._default_date)
            self.vars["type"].set("expense")
            self.vars["category"].set("")
        for name in ("amount", "memo", "tags"):
            self.vars[name].set("")
        self._settle(None)

    def roll_date(self) -> None:
        """손대지 않은 새 폼의 기본 날짜가 지난 날이면 오늘로 바꾼다."""
        if (self.tx_id is None and not self.is_dirty()
                and self.vars["date"].get() == self._default_date
                and self._default_date != self.app.controller.today.isoformat()):
            self.new()

    def cancel(self) -> None:
        if self.confirm_discard():
            self.new()
            self.app.table.select(None)

    def _fill(self, tx: Transaction) -> None:
        for name, value in (("date", tx.date), ("type", tx.type), ("category", tx.category),
                            ("amount", f"{tx.amount:,}"), ("memo", tx.memo),
                            ("tags", ",".join(tx.tags))):
            self.vars[name].set(value)

    def load(self, tx: Transaction) -> None:
        self._fill(tx)
        self._settle(tx.id)

    def copy_from(self, tx: Transaction) -> bool:
        """복사했으면 True. 변경 버리기를 거절하면 False."""
        if not self.confirm_discard():
            return False
        self.new()
        today = self.vars["date"].get()
        self._fill(tx)
        self.vars["date"].set(today)
        return True

    def drop_category(self) -> None:
        """없어진 카테고리를 비운다. 손대지 않은 폼은 계속 손대지 않은 상태로 둔다."""
        clean = not self.is_dirty()
        self.vars["category"].set("")
        if clean:
            self._baseline = self._current()

    def refresh_categories(self) -> None:
        self.entries["category"]["values"] = self.app.controller.categories()

    # 동작 ---------------------------------------------------------------
    def save(self) -> None:
        for var in self.errors.values():
            var.set("")
        values = FormValues(**{name: self.vars[name].get() for name in FIELDS})
        saved: list[Transaction] = []

        def attempt() -> None:
            try:
                saved.append(self.app.controller.save(self.tx_id, values))
            except FormError as error:
                for name, problem in error.errors.items():
                    self.errors[name].set(f"{problem.cause}\n{problem.hint}")
                self.entries[next(iter(error.errors))].focus_set()

        self.app.run_busy(attempt)
        if not saved:
            return
        tx = saved[0]
        outside = "" if self.app.controller.in_view(tx) else f" ({tx.date}, 현재 화면 밖)"
        if self.tx_id:
            self.load(tx)
        else:
            self.new(keep=True)
            self.entries["amount"].focus_set()
        self.app.set_status(f"저장 완료: {tx.id}{outside}")
        self.app.refresh()

    def delete(self) -> None:
        if self.tx_id is None:
            return
        day, category, amount = (self._baseline[FIELDS.index(n)] for n in ("date", "category", "amount"))
        if not self.app.ask(f"{day} {category} {amount}원 거래를 삭제할까요?"):
            return
        tx_id = self.tx_id
        if self.app.run(lambda: self.app.controller.delete(tx_id)):
            self.new()
            self.app.set_status("삭제 완료")
        self.app.refresh()
