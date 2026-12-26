from budget_app.models import Transaction
from budget_app.repository import CategoryStore, TransactionRepository
from tests.helpers import TempDirCase, run_cli


class CategoryTest(TempDirCase):
    def category(self, action, name, *options):
        return run_cli(["category", action, *options], self.dir, [name])

    def use_food(self):
        run_cli(["category", "list"], self.dir)
        repo = TransactionRepository(self.dir)
        repo.add_many([Transaction(repo.reserve_ids(1)[0], "expense", "2024-01-01", 1, "food")])
        return repo

    def test_add_and_list(self):
        code, out, _ = self.category("add", "pet")
        self.assertEqual(code, 0)
        self.assertIn("[저장 완료] category=pet", out)
        self.assertIn("- pet", run_cli(["category", "list"], self.dir)[1])

    def test_invalid_add_and_remove(self):
        self.assertEqual(self.category("add", "food")[0], 1)
        self.assertEqual(self.category("add", "  ")[0], 1)
        self.assertEqual(self.category("remove", "nope")[0], 1)

    def test_remove_in_use_is_blocked(self):
        repo = self.use_food()
        code, _, err = self.category("remove", "food")
        self.assertEqual(code, 1)
        self.assertIn("-replace", err)
        self.assertTrue(CategoryStore(self.dir).exists("food"))
        self.assertTrue(repo.uses_category("food"))

    def test_remove_with_replace(self):
        repo = self.use_food()
        code, out, _ = self.category("remove", "food", "-replace", "etc")
        self.assertEqual(code, 0)
        self.assertIn("[삭제 완료] category=food", out)
        self.assertEqual([t.category for t in repo.iter_oldest()], ["etc"])
        self.assertFalse(CategoryStore(self.dir).exists("food"))

    def test_bad_replacement(self):
        self.use_food()
        for target in ("nope", "food"):
            self.assertEqual(self.category("remove", "food", "-replace", target)[0], 1)
        self.assertTrue(CategoryStore(self.dir).exists("food"))
