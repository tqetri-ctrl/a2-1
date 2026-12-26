from dataclasses import replace

from budget_app.models import Transaction
from budget_app.repository import TransactionRepository, init_data_dir
from tests.helpers import TempDirCase, run_cli

HEADER = "date,type,category,amount,memo,tags\n"


class CsvTest(TempDirCase):
    def setUp(self):
        super().setUp()
        init_data_dir(self.dir)
        self.repo = TransactionRepository(self.dir)
        self.file = self.dir.parent / "x.csv"

    def seed(self):
        self.repo.add_many([
            Transaction("TX-000001", "expense", "2024-01-15", 15000, "food", '점심, "특"\n둘째줄', ("a", "b")),
            Transaction("TX-000002", "income", "2024-02-01", 5, "salary"),
        ])

    def export(self, *options, out=None):
        return run_cli(["export", "-out", str(out or self.file), *options], self.dir)

    def load(self, data_dir=None):
        return run_cli(["import", "-from", str(self.file)], data_dir or self.dir)

    def test_round_trip(self):
        self.seed()
        code, out, _ = self.export("-from", "2024-01-01")
        self.assertEqual(code, 0)
        self.assertIn("(2 records)", out)
        other = self.dir.parent / "other"
        self.assertIn("imported=2, skipped=0", self.load(other)[1])
        strip = lambda repo: [replace(t, id="") for t in repo.iter_oldest()]
        self.assertEqual(strip(TransactionRepository(other)), strip(self.repo))

    def test_export_conditions(self):
        self.seed()
        self.assertIn("(1 records)", self.export("-month", "2024-01")[1])
        self.assertIn("(0 records)", self.export("-month", "2024-01", "-from", "2024-02-01")[1])

    def test_export_needs_condition(self):
        self.assertEqual(self.export()[0], 1)
        self.assertFalse(self.file.exists())

    def test_export_refuses_data_file(self):
        self.seed()
        target = self.dir / "transactions.jsonl"
        before = target.read_bytes()
        self.assertEqual(self.export("-month", "2024-01", out=target)[0], 1)
        self.assertEqual(target.read_bytes(), before)

    def test_import_skips_bad_rows(self):
        self.file.write_text(HEADER + "2024-01-01,expense,food,1,,\nbad,expense,food,1,,\n"
                             "2024-01-02,expense,food,2\n2024-01-03,expense,nope,1,,\n"
                             '2024-01-04,income,salary,3,m,"x,y"\n', encoding="utf-8")
        code, out, err = self.load()
        self.assertEqual(code, 0)
        self.assertIn("[완료] imported=3, skipped=2", out)
        self.assertIn("3행", err)
        self.assertIn("5행", err)

    def test_bad_files_save_nothing(self):
        self.assertEqual(self.load()[0], 1)
        for content in ("date,type,category\n2024-01-01,expense,food\n".encode(),
                        (HEADER + "2024-01-01,expense,food,1,점심,\n").encode("cp949")):
            self.file.write_bytes(content)
            code, _, err = self.load()
            self.assertEqual(code, 1)
            self.assertNotIn("Traceback", err)
        self.assertEqual(list(self.repo.iter_oldest()), [])

    def test_bom(self):
        self.file.write_text(HEADER + "2024-01-01,expense,food,1,,\n", encoding="utf-8-sig")
        self.assertIn("imported=1", self.load()[1])
