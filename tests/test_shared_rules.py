from pathlib import Path

from budget_app.csv_io import check_export_target, export_range
from budget_app.errors import AppError
from budget_app.validators import parse_day
from tests.helpers import TempDirCase


class SharedRulesTest(TempDirCase):
    def test_export_range(self):
        self.assertEqual(export_range("2024-01", None, None), ("2024-01-01", "2024-01-31"))
        self.assertEqual(export_range("2024-01", "2024-01-10", None), ("2024-01-10", "2024-01-31"))
        self.assertEqual(export_range(None, None, "2024-01-10"), (None, "2024-01-10"))
        for bad in ((None, None, None), (None, "2024-02-01", "2024-01-01"), ("bad", None, None)):
            with self.assertRaises(AppError):
                export_range(*bad)

    def test_export_target(self):
        self.dir.mkdir()
        for name in ("Transactions.JSONL", "meta.json"):
            with self.assertRaises(AppError):
                check_export_target(self.dir / name, self.dir)
        check_export_target(self.dir / "a.csv", self.dir)
        check_export_target(Path(self.dir.parent / "x.jsonl"), self.dir)

    def test_parse_day(self):
        self.assertEqual(parse_day("31"), 31)
        for bad in ("0", "32", "x", ""):
            with self.assertRaises(AppError):
                parse_day(bad)
