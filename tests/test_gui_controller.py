from datetime import date

from budget_app.errors import AppError
from budget_app.gui.controller import Controller, FormError, FormValues, normalize_amount
from budget_app.models import Transaction
from budget_app.repository import TransactionRepository, init_data_dir
from tests.helpers import TempDirCase


def values(day="2024-01-15", amount="100", **other):
    base = dict(date=day, type="expense", category="food", amount=amount, memo="m", tags="a,b")
    return FormValues(**{**base, **other})


class ControllerTest(TempDirCase):
    def setUp(self):
        super().setUp()
        init_data_dir(self.dir)
        self.c = Controller(self.dir, lambda: date(2024, 1, 20))
        self.repo = TransactionRepository(self.dir)

    def test_months(self):
        self.assertEqual(self.c.month, "2024-01")
        self.c.shift_month(-1)
        self.assertEqual(self.c.month, "2023-12")
        self.c.set_month("2024-12")
        self.c.shift_month(1)
        self.assertEqual(self.c.month, "2025-01")
        with self.assertRaises(AppError):
            self.c.set_month("2024-13")
        self.assertEqual(self.c.month, "2025-01")
        self.c.this_month()
        self.assertEqual(self.c.month, "2024-01")

    def test_paging(self):
        self.repo.add_many([Transaction(f"TX-{i:06d}", "expense", "2024-01-01", i, "food")
                            for i in range(1, 202)])
        page = self.c.page()
        self.assertEqual((len(page.rows), page.has_more), (200, True))
        self.c.more()
        page = self.c.page()
        self.assertEqual((len(page.rows), page.has_more), (201, False))
        self.c.shift_month(-1)
        self.assertEqual(self.c.limit, 200)

    def test_search_covers_all_months(self):
        self.c.save(None, values("2023-05-05", type="income", category="salary"))
        self.c.save(None, values())
        self.assertEqual(len(self.c.page().rows), 1)
        self.c.set_search("", "", "income", "", "", "")
        self.assertTrue(self.c.is_searching)
        self.assertEqual([t.date for t in self.c.page().rows], ["2023-05-05"])
        with self.assertRaises(AppError):
            self.c.set_search("2024-02-01", "2024-01-01", "", "", "", "")
        self.assertEqual(self.c.condition.type, "income")
        self.c.clear_search()
        self.assertFalse(self.c.is_searching)

    def test_amount_commas(self):
        self.assertEqual(normalize_amount(" 15,000 "), "15000")
        self.assertEqual(normalize_amount("1,5"), "1,5")
        self.assertEqual(self.c.save(None, values(amount="1,234,567")).amount, 1234567)
        with self.assertRaises(FormError) as caught:
            self.c.save(None, values(amount="1,5"))
        self.assertEqual(set(caught.exception.errors), {"amount"})

    def test_form_errors_save_nothing(self):
        with self.assertRaises(FormError) as caught:
            self.c.save(None, values("bad", amount="0"))
        self.assertEqual(set(caught.exception.errors), {"date", "amount"})
        self.assertEqual(list(self.repo.iter_oldest()), [])

    def test_save_update_delete(self):
        tx = self.c.save(None, values())
        self.assertEqual(tx.tags, ("a", "b"))
        self.c.page()
        updated = self.c.save(tx.id, values(amount="200", memo="새", tags=""))
        self.assertEqual((updated.amount, updated.memo, updated.tags), (200, "새", ()))
        self.assertEqual(self.c.get(tx.id), updated)
        self.c.delete(tx.id)
        self.assertIsNone(self.c.get(tx.id))
        with self.assertRaises(AppError):
            self.c.delete(tx.id)
        with self.assertRaises(AppError):
            self.c.save(tx.id, values())
