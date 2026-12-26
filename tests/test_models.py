import unittest

from budget_app.errors import AppError
from budget_app.models import Transaction
from budget_app.validators import (parse_amount, parse_date, parse_month, parse_name,
                                   parse_positive_int, parse_tags, parse_type)


def tx(tx_id: str) -> Transaction:
    return Transaction(tx_id, "expense", "2024-01-15", 100, "food", "점심", ("meal",))


class ValidatorTest(unittest.TestCase):
    def test_bad_values_raise(self):
        cases = {
            parse_date: ("2024-13-40", "2024-02-30", "20240115", "2024-1-5", "", "２０２４-01-15"),
            parse_month: ("2024-13", "2024-1", "2024-01-01", ""),
            parse_amount: ("0", "-5", "1.5", "1,000", "abc", "", "１２"),
            parse_positive_int: ("0", "-1", "x"),
            parse_type: ("xx", ""),
            parse_name: ("", "   ", "a,b"),
        }
        for parse, values in cases.items():
            for bad in values:
                with self.subTest(parse=parse.__name__, value=bad), self.assertRaises(AppError):
                    parse(bad)

    def test_good_values(self):
        self.assertEqual(parse_date(" 2024-02-29 "), "2024-02-29")
        self.assertEqual(parse_month("2024-01"), "2024-01")
        self.assertEqual(parse_amount("15000"), 15000)
        self.assertEqual(parse_type(" Expense "), "expense")
        self.assertEqual(parse_name(" food "), "food")
        self.assertEqual(parse_tags("meal, ,lunch,meal"), ("meal", "lunch"))


class ModelTest(unittest.TestCase):
    def test_round_trip(self):
        self.assertEqual(Transaction.from_dict(tx("TX-000001").to_dict()), tx("TX-000001"))

    def test_sort_key_uses_numeric_id(self):
        self.assertGreater(tx("TX-1000000").sort_key, tx("TX-999999").sort_key)
