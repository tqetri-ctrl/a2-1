"""최종 검토에서 나온 결함의 재현 테스트."""
from datetime import date
from unittest import mock

from budget_app.gui.dialogs import CategoryDialog, ExportDialog, RecurringDialog
from budget_app.models import Transaction
from tests.test_gui_form import FormCase


class ReviewFindingsTest(FormCase):
    def test_broken_early_line_shows_one_popup(self):
        self.repo.add_many([Transaction(f"TX-{i:06d}", "expense", "2024-01-05", i, "food")
                            for i in range(1, 203)])
        self.app.refresh()
        path = self.dir / "transactions.jsonl"
        lines = path.read_bytes().split(b"\n")
        lines[0] = b"{broken"
        path.write_bytes(b"\n".join(lines))
        popups = []

        def count(exc_type, exc, tb):
            popups.append(exc)
            if len(popups) > 3:
                self.table.tree.delete(*self.table.tree.get_children())  # 무한 반복을 끊는다.

        self.app.show_error = count
        self.select("TX-000202")
        for _ in range(5):
            self.root.update()
        self.assertEqual(len(popups), 1)
        self.assertEqual(self.table.tree.get_children(), ())

    def test_f5_updates_clean_form(self):
        self.add(memo="옛")
        self.select("TX-000001")
        self.repo.replace(Transaction("TX-000001", "expense", "2024-01-20", 100, "food", "콘솔"))
        self.app.shortcuts["<F5>"]()
        self.assertEqual(self.form.vars["memo"].get(), "콘솔")
        self.fill(memo="내 수정")
        self.app.shortcuts["<F5>"]()
        self.assertEqual(self.form.vars["memo"].get(), "내 수정")

    def test_export_mode_follows_text_not_keys(self):
        dialog = ExportDialog(self.app)
        entries = [w for w in dialog.body.winfo_children() if w.winfo_class() == "TEntry"]
        self.assertEqual([w.bind("<Key>") for w in entries], ["", ""])
        self.assertEqual(dialog.mode_var.get(), "month")
        dialog.from_var.set("2024-01-01")
        self.assertEqual(dialog.mode_var.get(), "range")

    def test_no_console_hints(self):
        self.fill(amount="1")
        self.form.save()
        hint = self.form.errors["category"].get()
        self.assertIn("카테고리를 선택", hint)
        self.assertNotIn("category add", hint)
        rules = RecurringDialog(self.app)
        rules.vars["day"].set("1")
        rules.vars["amount"].set("1")
        rules.add()
        self.assertNotIn("category add", rules.error_var.get())
        categories = CategoryDialog(self.app)
        categories.name_var.set("food")
        categories.add()
        self.assertNotIn("category list", self.errors())
        self.assertIn("이미 있는", self.errors())

    def test_today_is_not_fixed_at_startup(self):
        self.controller.clock = lambda: date(2024, 2, 1)
        self.app.roll_date()
        self.assertEqual(self.form.vars["date"].get(), "2024-02-01")
        self.app.summary_panel.this_month()
        self.assertEqual(self.controller.month, "2024-02")
        self.assertTrue(self.root.bind("<FocusIn>"))

    def test_date_rollover_keeps_typed_values(self):
        self.fill(amount="5")
        self.controller.clock = lambda: date(2024, 2, 1)
        self.app.roll_date()
        self.assertEqual(self.form.vars["date"].get(), "2024-01-20")

    def test_discard_is_asked_once_even_if_events_run(self):
        self.add()
        self.add(amount="300")
        self.select("TX-000001")
        self.fill(amount="9")
        asked = []

        def ask(text):  # 실제 메시지 상자처럼 대기 중인 이벤트를 처리한다.
            asked.append(text)
            self.root.update()
            return False

        self.app.ask = ask
        with mock.patch.object(self.table.tree, "identify_row", return_value="TX-000002"), \
                mock.patch.object(self.table.menu, "tk_popup"):
            self.app.context_menu(mock.Mock(y=1, x_root=1, y_root=1))
        self.root.update()
        self.assertEqual(len(asked), 1)
        self.assertEqual(self.table.selected_id(), "TX-000001")
