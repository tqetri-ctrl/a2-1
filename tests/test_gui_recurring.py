from budget_app.gui.dialogs import RecurringDialog
from tests.test_gui_form import FormCase


class RecurringDialogTest(FormCase):
    def setUp(self):
        super().setUp()
        self.dialog = RecurringDialog(self.app)

    def add_rule(self, day="31"):
        for name, value in dict(day=day, amount="1,000", category="rent").items():
            self.dialog.vars[name].set(value)
        self.dialog.add()

    def test_add_apply_twice(self):
        self.add_rule()
        self.assertEqual(self.dialog.tree.get_children(), ("RC-0001",))
        self.controller.set_month("2024-02")
        self.dialog.apply()
        self.assertEqual(self.app.status.get(), "생성 1건, 건너뜀 0건")
        self.assertEqual([t.date for t in self.rows()], ["2024-02-29"])
        self.dialog.apply()
        self.assertEqual(self.app.status.get(), "생성 0건, 건너뜀 1건")

    def test_bad_day(self):
        self.add_rule("32")
        self.assertIn("1~31", self.dialog.error_var.get())
        self.assertEqual(self.controller.rules(), [])

    def test_remove_confirms(self):
        self.add_rule()
        self.dialog.tree.selection_set("RC-0001")
        self.answer = False
        self.dialog.remove()
        self.assertEqual(len(self.controller.rules()), 1)
        self.answer = True
        self.dialog.remove()
        self.assertEqual(self.controller.rules(), [])
