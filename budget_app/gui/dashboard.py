"""요약, 검색, 거래 표."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from budget_app.gui.app import App


class SummaryPanel:
    def __init__(self, parent: ttk.Frame, app: App) -> None:
        self.app = app
        self.month_var = tk.StringVar(parent, app.controller.month)
        self.totals_var = tk.StringVar(parent)
        self.budget_var = tk.StringVar(parent)
        self.top_var = tk.StringVar(parent)

        first = ttk.Frame(parent)
        first.pack(fill="x")
        self.previous_button = ttk.Button(first, text="◀", width=3, command=lambda: self.shift(-1))
        self.previous_button.pack(side="left")
        self.month_entry = ttk.Entry(first, textvariable=self.month_var, width=9, justify="center")
        self.month_entry.pack(side="left", padx=4)
        self.month_entry.bind("<Return>", lambda event: self.go_month())
        ttk.Button(first, text="▶", width=3, command=lambda: self.shift(1)).pack(side="left")
        self.this_button = ttk.Button(first, text="이번 달", command=self.this_month)
        self.this_button.pack(side="left", padx=8)
        ttk.Label(first, textvariable=self.totals_var).pack(side="left", padx=16)

        second = ttk.Frame(parent)
        second.pack(fill="x", pady=6)
        ttk.Label(second, text="예산").pack(side="left")
        self.bar = ttk.Progressbar(second, length=280, maximum=100, style="Under.Horizontal.TProgressbar")
        self.bar.pack(side="left", padx=8)
        ttk.Label(second, textvariable=self.budget_var).pack(side="left")
        self.budget_button = ttk.Button(second, text="예산 설정")
        self.budget_button.pack(side="left", padx=8)

        ttk.Label(parent, textvariable=self.top_var).pack(anchor="w")

    def shift(self, delta: int) -> None:
        if self.app.run(lambda: self.app.controller.shift_month(delta)):
            self.app.refresh()

    def this_month(self) -> None:
        self.app.controller.this_month()
        self.app.refresh()

    def go_month(self) -> None:
        if self.app.run(lambda: self.app.controller.set_month(self.month_var.get())):
            self.app.refresh()
        else:
            self.month_var.set(self.app.controller.month)

    def refresh(self) -> None:
        self.month_var.set(self.app.controller.month)
        for var in (self.totals_var, self.budget_var, self.top_var):
            var.set("")
        self.bar["value"] = 0
        summary = self.app.controller.summary()
        self.totals_var.set(f"수입 {summary.income:,}  지출 {summary.expense:,}  잔액 {summary.balance:,}")
        if summary.budget is None:
            self.budget_var.set("예산 없음")
        else:
            text = f"{summary.usage}% ({summary.budget:,}원)"
            if summary.over:
                text += f"  예산을 {summary.over:,}원 초과했습니다"
            self.budget_var.set(text)
            self.bar["value"] = min(summary.usage or 0, 100)
        self.bar["style"] = f"{'Over' if summary.over else 'Under'}.Horizontal.TProgressbar"
        if not summary.count:
            self.top_var.set("데이터 없음")
        elif summary.top:
            ranked = " · ".join(f"{name} {amount:,}" for name, amount in summary.top)
            self.top_var.set(f"지출 TOP {len(summary.top)}:  {ranked}")
