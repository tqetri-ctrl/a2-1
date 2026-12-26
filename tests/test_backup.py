from datetime import datetime

from budget_app.backup import create_backup
from budget_app.repository import init_data_dir
from tests.helpers import TempDirCase, run_cli


class BackupTest(TempDirCase):
    def test_backup(self):
        init_data_dir(self.dir)
        (self.dir / "meta.json").write_text('{"next_seq": 5}', encoding="utf-8")
        now = datetime(2024, 1, 2, 3, 4, 5)
        first = create_backup(self.dir, now)
        second = create_backup(self.dir, now)
        self.assertEqual(first.name, "20240102-030405")
        self.assertEqual(second.name, "20240102-030405-1")
        for name in ("transactions.jsonl", "categories.jsonl", "budgets.jsonl", "meta.json"):
            self.assertEqual((first / name).read_bytes(), (self.dir / name).read_bytes())

    def test_command(self):
        code, out, _ = run_cli(["backup"], self.dir)
        self.assertEqual(code, 0)
        self.assertIn("[완료] 백업:", out)
