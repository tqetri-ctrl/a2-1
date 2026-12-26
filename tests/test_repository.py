from budget_app.errors import AppError
from budget_app.models import Budget, Transaction
from budget_app.repository import (DEFAULT_CATEGORIES, BudgetStore, CategoryStore,
                                   TransactionRepository, init_data_dir)
from tests.helpers import TempDirCase


class RepositoryTest(TempDirCase):
    def setUp(self):
        super().setUp()
        init_data_dir(self.dir)
        self.repo = TransactionRepository(self.dir)

    def add(self, date, category="food"):
        tx = Transaction(self.repo.reserve_ids(1)[0], "expense", date, 100, category)
        self.repo.add_many([tx])
        return tx

    def dates(self):
        return [t.date for t in self.repo.iter_newest()]

    def test_init_creates_files_once(self):
        for name in ("transactions", "categories", "budgets"):
            self.assertTrue((self.dir / f"{name}.jsonl").exists())
        self.assertEqual(CategoryStore(self.dir).list_all(), list(DEFAULT_CATEGORIES))
        self.assertEqual(init_data_dir(self.dir), [])

    def test_order_by_date_then_id(self):
        for date in ("2024-01-15", "2024-01-10", "2024-01-20"):
            self.add(date)
        later = self.add("2024-01-15")
        self.assertEqual(self.dates(), ["2024-01-20", "2024-01-15", "2024-01-15", "2024-01-10"])
        self.assertEqual(list(self.repo.iter_newest())[1].id, later.id)

    def test_deleted_id_is_not_reused(self):
        last = self.add("2024-01-01")
        self.assertTrue(self.repo.delete(last.id))
        self.assertNotEqual(self.repo.reserve_ids(1)[0], last.id)

    def test_ids_recover_without_meta(self):
        self.add("2024-01-01")
        (self.dir / "meta.json").unlink()
        self.assertEqual(self.repo.reserve_ids(1), ["TX-000002"])

    def test_replace_keeps_order_and_missing_id_does_not_rewrite(self):
        first = self.add("2024-01-01")
        self.add("2024-01-05")
        moved = Transaction(first.id, "expense", "2024-01-09", 100, "food")
        self.assertTrue(self.repo.replace(moved))
        self.assertEqual(self.dates(), ["2024-01-09", "2024-01-05"])
        self.assertEqual(self.repo.get(first.id), moved)
        path = self.dir / "transactions.jsonl"
        stamp = path.stat().st_mtime_ns
        self.assertFalse(self.repo.delete("TX-999999"))
        self.assertFalse(self.repo.replace(Transaction("TX-999999", "expense", "2024-01-01", 1, "food")))
        self.assertEqual(path.stat().st_mtime_ns, stamp)

    def test_category_usage_and_rename(self):
        self.add("2024-01-01")
        self.assertTrue(self.repo.uses_category("food"))
        self.assertEqual(self.repo.rename_category("food", "etc"), 1)
        self.assertFalse(self.repo.uses_category("food"))

    def test_budget_overwrite(self):
        store = BudgetStore(self.dir)
        store.set(Budget("2024-01", 100))
        store.set(Budget("2024-01", 200))
        self.assertEqual(store.list_all(), [Budget("2024-01", 200)])
        self.assertEqual(store.get("2024-01").amount, 200)
        self.assertIsNone(store.get("2024-02"))

    def test_hand_edited_row_reports_file(self):
        path = self.dir / "transactions.jsonl"
        path.write_text('{"id": "TX-000001", "date": "2024-01-01"}\n', encoding="utf-8")
        with self.assertRaises(AppError) as caught:
            self.repo.delete("TX-000001")
        self.assertIn("transactions.jsonl", caught.exception.cause)
        self.assertIn("TX-000001", path.read_text(encoding="utf-8"))
