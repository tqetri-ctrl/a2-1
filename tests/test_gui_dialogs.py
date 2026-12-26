from unittest import mock

from budget_app.gui.dialogs import BudgetDialog, CategoryDialog
from tests.test_gui_form import FormCase


class CategoryDialogTest(FormCase):
    def setUp(self):
        super().setUp()
        self.dialog = CategoryDialog(self.app)

    def pick(self, name):
        index = self.dialog.listbox.get(0, "end").index(name)
        self.dialog.listbox.selection_clear(0, "end")
        self.dialog.listbox.selection_set(index)
        self.dialog.on_pick()

    def test_add(self):
        self.dialog.name_var.set("pet")
        self.dialog.add()
        self.assertIn("pet", self.dialog.listbox.get(0, "end"))
        self.assertIn("pet", self.form.entries["category"]["values"])
        self.dialog.name_var.set("pet")
        self.dialog.add()
        self.assertIn("이미 있는", self.errors())

    def test_remove_in_use_moves(self):
        self.add()
        self.select("TX-000001")
        self.pick("food")
        self.dialog.remove()
        self.assertEqual(len(self.rows()), 1)
        self.assertIn("food", self.controller.categories())
        self.dialog.replace_var.set("etc")
        self.answer = False
        self.dialog.remove()
        self.assertIn("food", self.controller.categories())
        self.answer = True
        self.dialog.remove()
        self.assertNotIn("food", self.controller.categories())
        self.assertIn("1건", self.shown[-1][1])
        self.assertEqual(self.rows()[0].category, "etc")
        self.assertEqual(self.form.vars["category"].get(), "etc")

    def test_rule_only_usage_needs_target(self):
        self.controller.rule_store.add("expense", 1, 10, "rent")
        self.pick("rent")
        self.dialog.remove()
        self.assertIn("rent", self.controller.categories())
        self.assertTrue(self.dialog.replace_box.winfo_manager())

    def test_budget(self):
        dialog = BudgetDialog(self.app)
        dialog.amount_var.set("500,000")
        dialog.save()
        self.assertIn("500,000원", self.app.summary_panel.budget_var.get())
        self.assertEqual(dialog.tree.set("2024-01", "amount"), "500,000")
        dialog.amount_var.set("0")
        dialog.save()
        self.assertTrue(self.errors())

    def test_not_found_hint(self):
        self.add()
        self.select("TX-000001")
        self.repo.delete("TX-000001")
        self.form.save()
        self.assertIn("F5", self.errors())


class DialogPlacementTest(FormCase):
    def test_opens_over_main_window(self):
        with mock.patch.object(self.root, "winfo_rootx", return_value=300), \
                mock.patch.object(self.root, "winfo_rooty", return_value=200):
            dialog = BudgetDialog(self.app)
        self.root.update()
        want = "+380+260"
        self.assertTrue(dialog.geometry().endswith(want), dialog.geometry())

    def test_amount_hint_allows_commas(self):
        self.add(amount="abc")
        hint = self.form.errors["amount"].get()
        self.assertIn("15,000", hint)
        self.assertNotIn("쉼표 없이", hint)
