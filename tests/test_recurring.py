from budget_app.recurring import RecurringStore
from budget_app.repository import CategoryStore, TransactionRepository
from tests.helpers import TempDirCase, run_cli


class RecurringTest(TempDirCase):
    def add_rule(self, day="31", category="rent"):
        return run_cli(["recurring", "add"], self.dir, ["expense", day, "500", category, "월세", ""])

    def apply(self, month="2024-02"):
        return run_cli(["recurring", "apply", "-month", month], self.dir)

    def test_add_list_remove(self):
        self.assertIn("[저장 완료] id=RC-0001", self.add_rule()[1])
        self.assertIn("RC-0001", run_cli(["recurring", "list"], self.dir)[1])
        self.assertEqual(run_cli(["recurring", "remove", "-id", "RC-0001"], self.dir)[0], 0)
        self.assertIn("데이터 없음", run_cli(["recurring", "list"], self.dir)[1])
        self.assertEqual(run_cli(["recurring", "remove", "-id", "RC-0001"], self.dir)[0], 1)

    def test_apply_clamps_day_and_is_idempotent(self):
        self.add_rule()
        self.assertIn("생성 1건, 건너뜀 0건", self.apply()[1])
        self.assertIn("생성 0건, 건너뜀 1건", self.apply()[1])
        self.assertEqual([t.date for t in TransactionRepository(self.dir).iter_oldest()], ["2024-02-29"])

    def test_invalid_day_reprompts(self):
        inputs = ["expense", "0", "32", "5", "500", "rent", "", ""]
        code, _, err = run_cli(["recurring", "add"], self.dir, inputs)
        self.assertEqual(code, 0)
        self.assertIn("1~31", err)

    def test_category_used_only_by_rule(self):
        self.add_rule()
        self.assertEqual(run_cli(["category", "remove"], self.dir, ["rent"])[0], 1)
        self.assertTrue(CategoryStore(self.dir).exists("rent"))
        self.assertEqual(run_cli(["category", "remove", "-replace", "etc"], self.dir, ["rent"])[0], 0)
        self.assertEqual(RecurringStore(self.dir).list_all()[0].category, "etc")
