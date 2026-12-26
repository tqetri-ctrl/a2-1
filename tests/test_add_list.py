import contextlib
import io

from budget_app.cli import main
from budget_app.formatters import pad
from budget_app.repository import TransactionRepository
from tests.helpers import TempDirCase, run_cli


def answers(date="2024-01-15", type_="expense", category="food", amount="15000",
            memo="점심", tags="meal"):
    return [date, type_, category, amount, memo, tags]


class AddListTest(TempDirCase):
    def add(self, inputs):
        return run_cli(["add"], self.dir, inputs)

    def transactions(self):
        return list(TransactionRepository(self.dir).iter_oldest())

    def test_add(self):
        code, out, _ = self.add(answers())
        self.assertEqual(code, 0)
        self.assertIn("[저장 완료] id=TX-000001", out)
        self.assertEqual(self.transactions()[0].tags, ("meal",))

    def test_reprompts_each_invalid_field(self):
        inputs = ["2024-13-40", "2024-01-15", "xx", "expense", "nope", "food",
                  "0", "15000", "", ""]
        code, _, err = self.add(inputs)
        self.assertEqual(code, 0)
        for message in ("날짜", "타입", "카테고리", "금액"):
            self.assertIn(message, err)
        self.assertIn("category add", err)

    def test_eof_saves_nothing(self):
        self.assertEqual(self.add(["2024-01-15"])[0], 1)
        self.assertEqual(self.transactions(), [])

    def test_list_newest_with_limit(self):
        for date in ("2024-01-10", "2024-01-20", "2024-01-15"):
            self.add(answers(date=date))
        _, out, _ = run_cli(["list", "-limit", "2"], self.dir)
        rows = [line for line in out.splitlines() if line.startswith("TX-")]
        self.assertEqual([line.split(" | ")[1] for line in rows], ["2024-01-20", "2024-01-15"])

    def test_list_empty_and_bad_limit(self):
        self.assertIn("데이터 없음", run_cli(["list"], self.dir)[1])
        self.assertEqual(run_cli(["list", "--limit", "0"], self.dir)[0], 1)

    def test_list_reads_only_the_tail(self):
        self.add(answers())
        path = self.dir / "transactions.jsonl"
        path.write_bytes(b"broken\n" * 2000 + path.read_bytes())
        self.assertEqual(run_cli(["list", "-limit", "1"], self.dir)[0], 0)

    def test_unencodable_memo_on_cp949_console(self):
        self.add(answers(memo="🍜"))
        console = io.TextIOWrapper(io.BytesIO(), encoding="cp949")
        with contextlib.redirect_stdout(console):
            code = main(["list", "-data-dir", str(self.dir)])
        self.assertEqual(code, 0)

    def test_pad_counts_wide_characters(self):
        self.assertEqual(pad("점심", 6), "점심  ")
