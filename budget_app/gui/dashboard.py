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


ALL = "전체"
TYPE_LABELS = {"income": "수입", "expense": "지출"}
TYPE_VALUES = {label: value for value, label in TYPE_LABELS.items()}


class SearchPanel:
    def __init__(self, parent: ttk.Frame, app: App) -> None:
        self.app = app
        names = ("date_from", "date_to", "type", "category", "query", "tag")
        self.vars = {name: tk.StringVar(parent) for name in names}
        frame = ttk.LabelFrame(parent, text="검색", padding=6)
        frame.pack(fill="x", pady=(0, 6))

        def field(row: int, column: int, label: str, name: str, box: bool = False) -> ttk.Entry:
            ttk.Label(frame, text=label).grid(row=row, column=column * 2, sticky="e", padx=(8, 4), pady=2)
            if box:
                widget: ttk.Entry = ttk.Combobox(frame, textvariable=self.vars[name], width=11,
                                                 state="readonly")
            else:
                widget = ttk.Entry(frame, textvariable=self.vars[name], width=13)
                widget.bind("<Return>", lambda event: self.search())
            widget.grid(row=row, column=column * 2 + 1, sticky="w")
            return widget

        self.first_entry = field(0, 0, "시작일", "date_from")
        field(0, 1, "종료일", "date_to")
        self.type_box = field(0, 2, "타입", "type", box=True)
        self.category_box = field(1, 0, "카테고리", "category", box=True)
        field(1, 1, "메모", "query")
        field(1, 2, "태그", "tag")
        self.type_box["values"] = (ALL, *TYPE_VALUES)
        ttk.Button(frame, text="검색", command=self.search).grid(row=0, column=6, padx=8)
        ttk.Button(frame, text="초기화", command=self.reset).grid(row=1, column=6, padx=8)
        self._clear_fields()

    def _clear_fields(self) -> None:
        for name, var in self.vars.items():
            var.set(ALL if name in ("type", "category") else "")

    def search(self) -> None:
        values = {name: var.get() for name, var in self.vars.items()}
        category = "" if values["category"] == ALL else values["category"]
        kind = TYPE_VALUES.get(values["type"], "")
        if self.app.run(lambda: self.app.controller.set_search(
                values["date_from"], values["date_to"], kind, category,
                values["query"], values["tag"])):
            self.app.refresh()

    def reset(self) -> None:
        self._clear_fields()
        self.app.controller.clear_search()
        self.app.refresh()

    def refresh(self) -> None:
        self.category_box["values"] = (ALL, *self.app.controller.categories())


class TransactionTable:
    COLUMNS = (("date", "날짜", 90, "w"), ("type", "타입", 50, "center"),
               ("category", "카테고리", 90, "w"), ("amount", "금액", 100, "e"),
               ("memo", "메모", 180, "w"), ("tags", "태그", 90, "w"))

    def __init__(self, parent: ttk.Frame, app: App) -> None:
        self.app = app
        self.count_var = tk.StringVar(parent)
        footer = ttk.Frame(parent)
        footer.pack(side="bottom", fill="x", pady=4)
        ttk.Label(footer, textvariable=self.count_var).pack(side="left")
        self.more_button = ttk.Button(footer, text="더 보기", command=self.more)
        self.more_button.pack(side="right")

        body = ttk.Frame(parent)
        body.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(body, columns=[name for name, *_ in self.COLUMNS],
                                 show="headings", selectmode="browse")
        scale = max(1.0, parent.winfo_fpixels("1i") / 96)
        for name, title, width, anchor in self.COLUMNS:
            self.tree.heading(name, text=title)
            self.tree.column(name, width=int(width * scale), anchor=anchor, stretch=name == "memo")
        self.tree.tag_configure("income", foreground="#1d4ed8")
        self.menu = tk.Menu(self.tree, tearoff=False)
        scroll = ttk.Scrollbar(body, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)

    def selected_id(self) -> str | None:
        selection = self.tree.selection()
        return selection[0] if selection else None

    def select(self, tx_id: str | None) -> None:
        if tx_id and self.tree.exists(tx_id):
            self.tree.selection_set(tx_id)
            self.tree.focus(tx_id)
            self.tree.see(tx_id)
        else:
            self.tree.selection_remove(*self.tree.selection())

    def more(self) -> None:
        self.app.controller.more()
        self.app.refresh()

    def clear(self) -> None:
        self.tree.delete(*self.tree.get_children())
        self.count_var.set("")
        self.more_button.state(["disabled"])

    def refresh(self) -> None:
        selected = self.selected_id()
        self.clear()
        page = self.app.controller.page()
        for tx in page.rows:
            values = (tx.date, TYPE_LABELS[tx.type], tx.category, f"{tx.amount:,}",
                      " ".join(tx.memo.splitlines()), ",".join(tx.tags))
            self.tree.insert("", "end", iid=tx.id, values=values, tags=(tx.type,))
        if selected:
            self.select(selected)
        elif self.tree.get_children():  # 키보드로 표에 들어왔을 때 ↑↓가 바로 동작하게 한다.
            self.tree.focus(self.tree.get_children()[0])
        scope = "전체 기간" if self.app.controller.is_searching else self.app.controller.month
        more = "+" if page.has_more else ""
        self.count_var.set(f"{len(page.rows)}건{more} 표시 · {scope}")
        if page.has_more:
            self.more_button.state(["!disabled"])
