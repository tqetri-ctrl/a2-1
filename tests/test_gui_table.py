from budget_app.models import Transaction
from tests.gui_helpers import GuiCase


class TableTest(GuiCase):
    def setUp(self):
        super().setUp()
        self.table = self.app.table
        self.search = self.app.search_panel

    def add(self, count=1, **other):
        base = dict(type="expense", date="2024-01-15", amount=45000, category="food")
        start = len(list(self.controller.repo.iter_oldest()))
        self.controller.repo.add_many([Transaction(f"TX-{start + i:06d}", **{**base, **other})
                                       for i in range(1, count + 1)])

    def column(self, name):
        return [self.table.tree.set(i, name) for i in self.table.tree.get_children()]

    def test_month_view(self):
        self.add(date="2024-01-01", memo="줄1\n줄2")
        self.add(date="2024-01-20", tags=("a", "b"))
        self.add(date="2023-12-31")
        self.app.refresh()
        self.assertEqual(self.column("date"), ["2024-01-20", "2024-01-01"])
        self.assertEqual(self.column("amount")[0], "45,000")
        self.assertEqual(self.column("type")[0], "지출")
        self.assertEqual(self.column("memo")[1], "줄1 줄2")
        self.assertEqual(self.column("tags")[0], "a,b")
        self.assertEqual(self.table.count_var.get(), "2건 표시 · 2024-01")

    def test_search_and_reset(self):
        self.add()
        self.add(date="2023-05-05", type="income", category="salary")
        self.app.refresh()
        self.search.vars["type"].set("수입")
        self.search.search()
        self.assertEqual(self.column("date"), ["2023-05-05"])
        self.assertEqual(self.table.count_var.get(), "1건 표시 · 전체 기간")
        self.search.reset()
        self.assertEqual(self.column("date"), ["2024-01-15"])
        self.assertEqual(self.search.vars["type"].get(), "전체")
        self.assertIn("salary", self.search.category_box["values"])

    def test_more(self):
        self.add(201)
        self.app.refresh()
        self.assertEqual(self.table.count_var.get(), "200건+ 표시 · 2024-01")
        self.table.more_button.invoke()
        self.assertEqual(self.table.count_var.get(), "201건 표시 · 2024-01")
        self.assertIn("disabled", self.table.more_button.state())

    def test_corrupted_file_clears_table(self):
        self.add()
        self.app.refresh()
        path = self.dir / "transactions.jsonl"
        path.write_bytes(path.read_bytes() + b"{broken\n")
        before = path.read_bytes()
        self.app.refresh()
        self.assertEqual(self.table.tree.get_children(), ())
        self.assertEqual(len(self.shown), 1)
        self.assertIn("2행", self.errors())
        self.assertEqual(path.read_bytes(), before)
