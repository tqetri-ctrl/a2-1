from unittest import mock

from tests.test_gui_form import FormCase


class KeysTest(FormCase):
    def press(self, key):
        self.app.shortcuts[key]()

    def test_shortcuts(self):
        self.assertEqual(set(self.app.shortcuts), {
            "<Control-n>", "<Control-s>", "<Control-f>", "<Escape>",
            "<Alt-Left>", "<Alt-Right>", "<F5>"})
        for key in self.app.shortcuts:
            self.assertTrue(self.root.bind(key), key)
        self.fill(category="food", amount="100")
        self.press("<Control-s>")
        self.assertEqual(len(self.rows()), 1)
        self.press("<Alt-Left>")
        self.assertEqual(self.controller.month, "2023-12")
        self.press("<Alt-Right>")
        self.assertEqual(self.controller.month, "2024-01")
        self.select("TX-000001")
        self.press("<Control-n>")
        self.assertIsNone(self.form.tx_id)
        self.assertIsNone(self.table.selected_id())
        self.repo.delete("TX-000001")
        self.press("<F5>")
        self.assertEqual(self.table.tree.get_children(), ())

    def test_delete_key_only_on_table(self):
        self.assertTrue(self.table.tree.bind("<Delete>"))
        self.assertFalse(self.root.bind("<Delete>"))
        self.assertFalse(self.form.entries["amount"].bind("<Delete>"))
        self.add()
        self.select("TX-000001")
        self.app.delete_selected()
        self.assertEqual(self.rows(), [])

    def test_copy_from_menu(self):
        self.add(date="2024-01-02", memo="점심", amount="700")
        self.select("TX-000001")
        labels = [self.table.menu.entrycget(i, "label") for i in range(3)]
        self.assertEqual(labels, ["수정", "삭제", "같은 내용으로 새로 입력"])
        self.table.menu.invoke(2)
        self.root.update()
        self.assertIsNone(self.form.tx_id)
        self.assertIsNone(self.table.selected_id())
        got = [self.form.vars[n].get() for n in ("date", "category", "amount", "memo")]
        self.assertEqual(got, ["2024-01-20", "food", "700", "점심"])

    def test_right_click_selects_row(self):
        self.add()
        with mock.patch.object(self.table.tree, "identify_row", return_value="TX-000001"), \
                mock.patch.object(self.table.menu, "tk_popup") as popup:
            self.app.context_menu(mock.Mock(y=1, x_root=1, y_root=1))
        self.assertEqual(self.form.tx_id, "TX-000001")
        popup.assert_called_once()

    def test_close_asks_when_dirty(self):
        self.fill(amount="1")
        self.answer = False
        self.app.close()
        self.assertTrue(self.root.winfo_exists())
        self.assertIn("버릴까요", self.shown[-1][1])
