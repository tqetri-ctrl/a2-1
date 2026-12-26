from budget_app.models import Budget, Transaction
from tests.gui_helpers import GuiCase


class SummaryPanelTest(GuiCase):
    def setUp(self):
        super().setUp()
        rows = [("income", "salary", 3000000), ("expense", "rent", 150000),
                ("expense", "food", 45000), ("expense", "transport", 20000)]
        self.controller.repo.add_many([Transaction(f"TX-{i:06d}", kind, "2024-01-10", amount, category)
                                       for i, (kind, category, amount) in enumerate(rows, 1)])
        self.panel = self.app.summary_panel

    def budget(self, amount):
        self.controller.budget_store.set(Budget("2024-01", amount))
        self.app.refresh()

    def test_totals_and_budget(self):
        self.budget(500000)
        self.assertEqual(self.panel.totals_var.get(), "수입 3,000,000  지출 215,000  잔액 2,785,000")
        self.assertEqual(self.panel.budget_var.get(), "43.0% (500,000원)")
        self.assertEqual(float(self.panel.bar["value"]), 43.0)
        self.assertEqual(self.panel.top_var.get(),
                         "지출 TOP 3:  rent 150,000 · food 45,000 · transport 20,000")

    def test_over_budget(self):
        self.budget(100000)
        self.assertEqual(float(self.panel.bar["value"]), 100.0)
        self.assertIn("예산을 115,000원 초과했습니다", self.panel.budget_var.get())
        self.assertIn("Over", str(self.panel.bar["style"]))

    def test_month_buttons_and_input(self):
        self.app.refresh()
        self.assertEqual(self.panel.budget_var.get(), "예산 없음")
        self.panel.previous_button.invoke()
        self.assertEqual(self.panel.month_var.get(), "2023-12")
        self.assertEqual(self.panel.top_var.get(), "데이터 없음")
        self.assertIn("수입 0 ", self.panel.totals_var.get())
        self.panel.this_button.invoke()
        self.assertEqual(self.panel.month_var.get(), "2024-01")
        self.panel.month_var.set("bad")
        self.panel.go_month()
        self.assertIn("월 형식", self.errors())
        self.assertEqual((self.controller.month, self.panel.month_var.get()), ("2024-01", "2024-01"))
        self.assertTrue(self.panel.month_entry.bind("<Return>"))
