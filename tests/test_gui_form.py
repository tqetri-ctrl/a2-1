from unittest import mock

from budget_app.models import Transaction
from tests.gui_helpers import GuiCase


class FormCase(GuiCase):
    def setUp(self):
        super().setUp()
        self.app.refresh()
        self.form = self.app.form
        self.table = self.app.table
        self.repo = self.controller.repo

    def fill(self, **values):
        for name, value in values.items():
            self.form.vars[name].set(value)

    def add(self, **values):
        self.form.new()
        self.fill(**{"category": "food", "amount": "100", **values})
        self.form.save()

    def select(self, tx_id):
        self.table.tree.selection_set(tx_id)
        self.root.update()

    def rows(self):
        return list(self.repo.iter_oldest())


class FormTest(FormCase):
    def test_new_defaults_and_save_keeps_fields(self):
        self.assertEqual((self.form.vars["date"].get(), self.form.vars["type"].get()),
                         ("2024-01-20", "expense"))
        self.assertIn("disabled", self.form.delete_button.state())
        self.add(date="2024-01-05", memo="점심", tags="a", amount="15,000")
        self.assertEqual(self.app.status.get(), "저장 완료: TX-000001")
        got = {name: var.get() for name, var in self.form.vars.items()}
        self.assertEqual(got, dict(date="2024-01-05", type="expense", category="food",
                                   amount="", memo="", tags=""))
        self.assertEqual(self.rows()[0].amount, 15000)
        self.assertEqual(self.table.tree.get_children(), ("TX-000001",))
        self.assertFalse(self.form.is_dirty())

    def test_save_outside_view(self):
        self.add(date="2023-12-01")
        self.assertIn("현재 화면 밖", self.app.status.get())

    def test_select_and_edit(self):
        self.add()
        self.select("TX-000001")
        self.assertEqual(self.form.title_var.get(), "수정: TX-000001")
        self.assertNotIn("disabled", self.form.delete_button.state())
        self.fill(amount="200")
        self.form.save()
        self.assertEqual(self.rows()[0].amount, 200)
        self.assertEqual(self.table.selected_id(), "TX-000001")

    def test_field_errors_keep_values(self):
        self.add(amount="1,5")
        self.assertIn("금액", self.form.errors["amount"].get())
        self.assertEqual(self.form.vars["amount"].get(), "1,5")
        self.assertEqual(self.rows(), [])
        self.fill(amount="15")
        self.form.save()
        self.assertEqual(self.form.errors["amount"].get(), "")

    def test_delete_confirms(self):
        self.add()
        self.select("TX-000001")
        self.answer = False
        self.form.delete()
        self.assertEqual(len(self.rows()), 1)
        self.assertIn("food", self.shown[-1][1])
        self.answer = True
        self.form.delete()
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.app.status.get(), "삭제 완료")
        self.assertIsNone(self.form.tx_id)

    def test_discard_prompt_on_row_change(self):
        self.add()
        self.add(amount="300")
        self.select("TX-000001")
        self.fill(amount="999")
        self.answer = False
        self.select("TX-000002")
        self.assertEqual((self.form.tx_id, self.form.vars["amount"].get()), ("TX-000001", "999"))
        self.assertEqual(self.table.selected_id(), "TX-000001")
        self.answer = True
        self.select("TX-000002")
        self.assertEqual(self.form.tx_id, "TX-000002")

    def test_save_failure_keeps_values(self):
        self.fill(category="food", amount="100")
        with mock.patch("budget_app.storage.os.replace", side_effect=PermissionError("잠김")):
            self.form.save()
        self.assertIn("파일을 처리할 수 없습니다", self.errors())
        self.assertEqual(self.form.vars["amount"].get(), "100")

    def test_deleted_elsewhere(self):
        self.add()
        self.select("TX-000001")
        self.repo.delete("TX-000001")
        self.fill(amount="500")
        self.form.save()
        self.assertIn("없는 데이터", self.errors())
        self.assertEqual(self.form.vars["amount"].get(), "500")

    def test_unusual_memo_is_preserved(self):
        memo = "🍜 줄1\n줄2 " + "가" * 500
        self.repo.add_many([Transaction("TX-000001", "expense", "2024-01-02", 1, "food", memo)])
        self.app.refresh()
        self.select("TX-000001")
        self.fill(amount="2")
        self.form.save()
        self.assertEqual((self.rows()[0].memo, self.rows()[0].amount), (memo, 2))
