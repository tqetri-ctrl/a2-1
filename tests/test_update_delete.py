from budget_app.repository import TransactionRepository
from tests.helpers import TempDirCase, run_cli


class UpdateDeleteTest(TempDirCase):
    def setUp(self):
        super().setUp()
        for date in ("2024-01-10", "2024-01-20"):
            run_cli(["add"], self.dir, [date, "expense", "food", "100", "memo", "a"])
        self.repo = TransactionRepository(self.dir)

    def test_update_one_field(self):
        before = self.repo.get("TX-000001")
        code, out, _ = run_cli(["update", "-id", "TX-000001", "-amount", "20000"], self.dir)
        self.assertEqual(code, 0)
        self.assertIn("[수정 완료] id=TX-000001", out)
        after = self.repo.get("TX-000001")
        self.assertEqual((after.amount, after.date, after.memo), (20000, before.date, "memo"))

    def test_update_date_reorders_and_clears_text(self):
        run_cli(["update", "-id", "TX-000002", "-date", "2024-01-01", "-memo", "", "-tags", ""], self.dir)
        self.assertEqual([t.id for t in self.repo.iter_newest()], ["TX-000001", "TX-000002"])
        self.assertEqual((self.repo.get("TX-000002").memo, self.repo.get("TX-000002").tags), ("", ()))

    def test_invalid_change_saves_nothing(self):
        for bad in (["-amount", "5", "-date", "bad"], ["-category", "nope"], ["-amount", "-5"], []):
            self.assertEqual(run_cli(["update", "-id", "TX-000001", *bad], self.dir)[0], 1, bad)
        self.assertEqual(self.repo.get("TX-000001").amount, 100)

    def test_missing_id(self):
        for args in (["update", "-id", "TX-9", "-amount", "1"], ["delete", "-id", "TX-9"]):
            code, _, err = run_cli(args, self.dir)
            self.assertEqual(code, 1)
            self.assertIn("없는 데이터", err)

    def test_delete(self):
        code, out, _ = run_cli(["delete", "--id", "TX-000002"], self.dir)
        self.assertEqual(code, 0)
        self.assertIn("[삭제 완료] id=TX-000002", out)
        self.assertIsNone(self.repo.get("TX-000002"))
        _, out, _ = run_cli(["add"], self.dir, ["2024-01-01", "expense", "food", "1", "", ""])
        self.assertIn("TX-000003", out)
