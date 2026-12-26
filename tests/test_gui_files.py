from unittest import mock

from budget_app.gui.dialogs import ExportDialog, backup_now, import_csv_dialog
from tests.test_gui_form import FormCase


class FilesTest(FormCase):
    def setUp(self):
        super().setUp()
        self.files = mock.patch("budget_app.gui.dialogs.filedialog").start()
        self.out = self.dir.parent / "out.csv"

    def test_export_month(self):
        self.add()
        self.files.asksaveasfilename.return_value = str(self.out)
        ExportDialog(self.app).export()
        self.assertIn("food", self.out.read_text(encoding="utf-8"))
        self.assertEqual(self.app.status.get(), "out.csv (1 records)")

    def test_export_needs_period_before_asking_file(self):
        dialog = ExportDialog(self.app)
        dialog.mode_var.set("range")
        dialog.export()
        self.assertIn("기간", self.errors())
        self.assertNotIn("-month", self.errors())
        self.files.asksaveasfilename.assert_not_called()

    def test_export_refuses_data_file(self):
        self.add()
        data = self.dir / "transactions.jsonl"
        before = data.read_bytes()
        self.files.asksaveasfilename.return_value = str(data)
        ExportDialog(self.app).export()
        self.assertIn("데이터 파일", self.errors())
        self.assertNotIn("-out", self.errors())
        self.assertEqual(data.read_bytes(), before)

    def test_import(self):
        source = self.dir.parent / "in.csv"
        source.write_text("date,type,category,amount\n2024-01-03,expense,food,5\nbad,expense,food,5\n",
                          encoding="utf-8")
        self.files.askopenfilename.return_value = str(source)
        dialog = import_csv_dialog(self.app)
        text = dialog.text.get("1.0", "end")
        self.assertIn("imported=1, skipped=1", text)
        self.assertIn("3행", text)
        self.assertEqual(len(self.table.tree.get_children()), 1)

    def test_cancel_does_nothing(self):
        self.files.askopenfilename.return_value = ""
        self.assertIsNone(import_csv_dialog(self.app))
        self.files.asksaveasfilename.return_value = ""
        ExportDialog(self.app).export()
        self.assertEqual((self.app.status.get(), self.shown), ("", []))

    def test_backup(self):
        backup_now(self.app)
        self.assertTrue(self.app.status.get().startswith("백업: "))
        self.assertTrue(any((self.dir / "backups").iterdir()))

    def test_bottom_buttons(self):
        labels = [child["text"] for child in self.app.bottom.winfo_children() if "text" in child.keys()
                  and child.winfo_class() == "TButton"]
        self.assertEqual(labels, ["카테고리", "반복 내역", "가져오기", "내보내기", "백업"])
