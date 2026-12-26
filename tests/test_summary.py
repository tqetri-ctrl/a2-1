from budget_app.models import Transaction
from budget_app.repository import TransactionRepository, init_data_dir
from tests.helpers import TempDirCase, run_cli


class SummaryTest(TempDirCase):
    def setUp(self):
        super().setUp()
        init_data_dir(self.dir)
        rows = [("income", "salary", 3000000, "2024-01-25"), ("expense", "rent", 150000, "2024-01-01"),
                ("expense", "food", 45000, "2024-01-31"), ("expense", "transport", 20000, "2024-01-12"),
                ("expense", "food", 999, "2023-12-31"), ("expense", "food", 999, "2024-02-01")]
        TransactionRepository(self.dir).add_many(
            [Transaction(f"TX-{i:06d}", kind, date, amount, category)
             for i, (kind, category, amount, date) in enumerate(rows, 1)])

    def run_ok(self, *args):
        code, out, _ = run_cli(list(args), self.dir)
        self.assertEqual(code, 0)
        return out

    def budget(self, amount):
        return self.run_ok("budget", "set", "-month", "2024-01", "-amount", str(amount))

    def test_mission_example(self):
        self.assertIn("[저장 완료] 2024-01 예산 500000원", self.budget(500000))
        out = self.run_ok("summary", "-month", "2024-01")
        self.assertIn("총 수입: 3000000원\n총 지출: 215000원\n잔액: 2785000원\n"
                      "예산: 500000원 (사용률 43.0%)", out)
        self.assertIn("지출 TOP 3\n1) rent 150000원\n2) food 45000원\n3) transport 20000원", out)
        self.assertNotIn("[경고]", out)

    def test_top_option(self):
        out = self.run_ok("summary", "--month", "2024-01", "--top", "1")
        self.assertIn("1) rent", out)
        self.assertNotIn("2) ", out)

    def test_budget_boundary(self):
        self.budget(215000)
        out = self.run_ok("summary", "-month", "2024-01")
        self.assertIn("100.0%", out)
        self.assertNotIn("[경고]", out)
        self.budget(214999)
        self.assertIn("[경고] 예산을 1원 초과했습니다.", self.run_ok("summary", "-month", "2024-01"))

    def test_empty_month(self):
        self.assertIn("데이터 없음", self.run_ok("summary", "-month", "2025-01"))
        self.run_ok("budget", "set", "-month", "2025-01", "-amount", "10")
        self.assertIn("예산: 10원", self.run_ok("summary", "-month", "2025-01"))

    def test_budget_list_and_validation(self):
        self.assertIn("데이터 없음", self.run_ok("budget", "list"))
        self.budget(100)
        self.assertIn("2024-01: 100원", self.run_ok("budget", "list"))
        for month, amount in (("2024-01", "0"), ("2024-13", "1")):
            self.assertEqual(run_cli(["budget", "set", "-month", month, "-amount", amount], self.dir)[0], 1)
