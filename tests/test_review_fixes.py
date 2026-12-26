"""최종 검토에서 발견한 문제의 재현 테스트."""
import contextlib
import io
from unittest import mock

from budget_app.decorators import close_logging, logger, setup_logging
from budget_app.repository import TransactionRepository, init_data_dir
from tests.helpers import TempDirCase, run_cli

GOOD = ('{"id": "TX-000001", "type": "expense", "date": "2024-01-10", "amount": 100, '
        '"category": "food", "memo": "", "tags": []}\n')


class CorruptDataTest(TempDirCase):
    def setUp(self):
        super().setUp()
        init_data_dir(self.dir)
        self.path = self.dir / "transactions.jsonl"

    def assert_line_two_reported(self, second: bytes):
        self.path.write_bytes(GOOD.encode() + second + b"\n")
        before = self.path.read_bytes()
        for args in (["list"], ["search"], ["summary", "-month", "2024-01"],
                     ["delete", "-id", "TX-000001"]):
            code, _, err = run_cli(args, self.dir)
            self.assertEqual(code, 1, args)
            self.assertIn("transactions.jsonl 2행", err, args)
        self.assertEqual(self.path.read_bytes(), before)

    def test_broken_json(self):
        self.assert_line_two_reported(b"{broken")

    def test_wrong_encoding(self):
        self.assert_line_two_reported(GOOD.replace('""', '"점심"').strip().encode("cp949"))

    def test_invalid_values(self):
        for old, new in (('"2024-01-10"', '"2024-1-15"'), ('100,', '-100,'), ('100,', '"100",'),
                         ('"tags": []', '"tags": "meal"')):
            with self.subTest(new=new):
                self.assert_line_two_reported(GOOD.replace(old, new).strip().encode())

    def test_invalid_budget(self):
        (self.dir / "budgets.jsonl").write_text('{"month": "2024-01", "amount": 0}\n', encoding="utf-8")
        code, _, err = run_cli(["summary", "-month", "2024-01"], self.dir)
        self.assertEqual(code, 1)
        self.assertIn("budgets.jsonl 1행", err)

    def test_summary_counts_out_of_order_rows(self):
        older = GOOD.replace("000001", "000002").replace("2024-01-10", "2023-12-03")
        self.path.write_text(GOOD + older, encoding="utf-8")
        self.assertIn("총 지출: 100원", run_cli(["summary", "-month", "2024-01"], self.dir)[1])

    def test_stale_meta_does_not_duplicate_ids(self):
        (self.dir / "meta.json").write_text('{"next_seq": 2}', encoding="utf-8")
        self.path.write_text(GOOD + GOOD.replace("000001", "000002"), encoding="utf-8")
        self.assertEqual(TransactionRepository(self.dir).reserve_ids(1), ["TX-000003"])


class RecurringRetryTest(TempDirCase):
    def test_retry_after_partial_failure_does_not_duplicate(self):
        run_cli(["recurring", "add"], self.dir, ["expense", "5", "500", "rent", "", ""])
        import budget_app.recurring as recurring
        real = recurring.write_jsonl
        for failing_call in (1, 2):
            month = f"2024-0{failing_call}"
            calls = []

            def flaky(path, rows):
                calls.append(path)
                if len(calls) == failing_call:
                    raise PermissionError("잠김")
                real(path, rows)

            with mock.patch.object(recurring, "write_jsonl", flaky):
                self.assertEqual(run_cli(["recurring", "apply", "-month", month], self.dir)[0], 1)
            self.assertEqual(run_cli(["recurring", "apply", "-month", month], self.dir)[0], 0)
            run_cli(["recurring", "apply", "-month", month], self.dir)
            dates = [t.date for t in TransactionRepository(self.dir).iter_oldest()]
            self.assertEqual(dates.count(f"{month}-05"), 1, month)


class CsvQuoteTest(TempDirCase):
    def test_unclosed_quote_saves_nothing(self):
        source = self.dir.parent / "q.csv"
        source.write_text("date,type,category,amount,memo,tags\n"
                          '2024-01-01,expense,food,100,"점심,\n'
                          "2024-01-02,expense,food,200,,\n", encoding="utf-8")
        code, _, err = run_cli(["import", "-from", str(source)], self.dir)
        self.assertEqual(code, 1)
        self.assertIn("CSV", err)
        self.assertEqual(list(TransactionRepository(self.dir).iter_oldest()), [])


class LoggingFailureTest(TempDirCase):
    def test_log_write_failure_is_silent(self):
        self.dir.mkdir()
        setup_logging(self.dir)
        handler = logger.handlers[-1]
        handler.stream.close()
        broken = mock.Mock()
        broken.write.side_effect = broken.flush.side_effect = OSError("disk full")
        handler.stream = broken
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            logger.info("x")
            close_logging()
        self.assertEqual(err.getvalue(), "")
