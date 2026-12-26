"""검토에서 미뤄 둔 작은 문제의 재현 테스트."""
from unittest import mock

from budget_app.errors import AppError
from budget_app.gui.dialogs import CategoryDialog, ExportDialog, RecurringDialog
from budget_app.models import Transaction
from budget_app.validators import parse_day
from tests.test_gui_form import FormCase


class MinorFindingsTest(FormCase):
    def test_refused_copy_keeps_selection(self):
        self.add()
        self.select("TX-000001")
        self.fill(amount="9")
        self.answer = False
        self.app.copy_selected()
        self.assertEqual(self.table.selected_id(), "TX-000001")

    def test_removed_category_leaves_form_clean(self):
        self.add()  # 저장 후 카테고리 food가 남는다.
        self.controller.remove_category("food", "etc")
        self.app.reload()
        self.assertEqual(self.form.vars["category"].get(), "")
        self.assertFalse(self.form.is_dirty())

    def test_unchanged_memo_keeps_whitespace(self):
        memo = "  들여쓰기\n끝\n"
        self.repo.add_many([Transaction("TX-000001", "expense", "2024-01-02", 1, "food", memo)])
        self.app.refresh()
        self.select("TX-000001")
        self.fill(amount="2")
        self.form.save()
        self.assertEqual((self.rows()[0].memo, self.rows()[0].amount), (memo, 2))
        self.form.save()  # 바꾼 것이 없어도 오류가 아니다.
        self.assertEqual(self.errors(), "")

    def test_broken_categories_open_no_window(self):
        (self.dir / "categories.jsonl").write_text("{broken\n", encoding="utf-8")
        for dialog in (CategoryDialog, RecurringDialog):
            with self.assertRaises(AppError):
                dialog(self.app)
        self.assertEqual([w for w in self.root.winfo_children() if w.winfo_class() == "Toplevel"], [])

    def test_broken_categories_popup_on_save(self):
        (self.dir / "categories.jsonl").write_text("{broken\n", encoding="utf-8")
        self.fill(category="food", amount="1")
        self.form.save()
        self.assertIn("1행", self.errors())
        self.assertEqual(self.form.errors["category"].get(), "")

    def test_rule_delete_prompt_describes_rule(self):
        self.controller.rule_store.add("expense", 25, 650000, "rent")
        dialog = RecurringDialog(self.app)
        dialog.tree.selection_set("RC-0001")
        self.answer = False
        dialog.remove()
        for part in ("RC-0001", "25일", "rent", "650,000"):
            self.assertIn(part, self.shown[-1][1])

    def test_caps_lock_shortcuts(self):
        for key in ("<Control-N>", "<Control-S>", "<Control-F>"):
            self.assertTrue(self.root.bind(key), key)

    def test_wait_cursor_on_slow_work(self):
        out = self.dir.parent / "o.csv"
        dialog = CategoryDialog(self.app)
        dialog.listbox.selection_set(0)
        export = ExportDialog(self.app)
        rules = RecurringDialog(self.app)
        files = mock.patch("budget_app.gui.dialogs.filedialog").start()
        files.asksaveasfilename.return_value = str(out)
        for work in (dialog.remove, rules.apply, export.export):
            with mock.patch.object(self.app, "busy") as busy:
                work()
            self.assertEqual(busy.mock_calls, [mock.call(True), mock.call(False)], work)

    def test_day_accepts_what_console_did(self):
        self.assertEqual((parse_day("031"), parse_day("２５")), (31, 25))


class PopupSettingsTest(FormCase):
    """삭제 확인의 기본값과 팝업의 부모 창."""

    def test_default_no_and_parent(self):
        box = mock.patch("budget_app.gui.app.messagebox").start()
        self.app.ask("?")
        self.assertEqual(box.askyesno.call_args.kwargs, {"default": "no", "parent": self.root})
        holder = object()
        with mock.patch.object(self.root, "grab_current", return_value=holder):
            self.app.ask("?")
            self.app.show_error(AppError, AppError("원인", "힌트"), None)
        self.assertIs(box.askyesno.call_args.kwargs["parent"], holder)
        self.assertIs(box.showerror.call_args.kwargs["parent"], holder)
