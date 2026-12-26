from budget_app.errors import AppError
from budget_app.storage import read_jsonl, read_jsonl_reverse, write_jsonl
from tests.helpers import TempDirCase


class StorageTest(TempDirCase):
    def setUp(self):
        super().setUp()
        self.dir.mkdir()
        self.path = self.dir / "a.jsonl"
        self.rows = [{"n": i, "memo": "점심" * (i % 5)} for i in range(50)]

    def test_missing_file_is_empty(self):
        self.assertEqual(list(read_jsonl(self.path)), [])
        self.assertEqual(list(read_jsonl_reverse(self.path)), [])

    def test_reverse_read_small_blocks(self):
        write_jsonl(self.path, self.rows)
        self.assertEqual(list(read_jsonl_reverse(self.path, block_size=7)), self.rows[::-1])
        self.assertEqual(list(read_jsonl(self.path)), self.rows)

    def test_no_trailing_newline_and_bom(self):
        self.path.write_bytes(b'\xef\xbb\xbf{"n": 1}\n\n{"n": 2}')
        self.assertEqual(list(read_jsonl(self.path)), [{"n": 1}, {"n": 2}])
        self.assertEqual(list(read_jsonl_reverse(self.path)), [{"n": 2}, {"n": 1}])

    def test_failed_write_keeps_original(self):
        write_jsonl(self.path, self.rows)
        before = self.path.read_bytes()

        def broken():
            yield {"n": 1}
            raise RuntimeError("중단")

        with self.assertRaises(RuntimeError):
            write_jsonl(self.path, broken())
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual([p.name for p in self.dir.iterdir()], ["a.jsonl"])

    def test_rewrite_from_itself(self):
        write_jsonl(self.path, self.rows)
        write_jsonl(self.path, read_jsonl(self.path))
        self.assertEqual(list(read_jsonl(self.path)), self.rows)

    def test_corrupted_line_reports_file_and_line(self):
        self.path.write_text('{"n": 1}\n{"id":\n', encoding="utf-8")
        with self.assertRaises(AppError) as caught:
            list(read_jsonl(self.path))
        self.assertIn("a.jsonl", caught.exception.cause)
        self.assertIn("2행", caught.exception.cause)
        with self.assertRaises(AppError):
            list(read_jsonl_reverse(self.path))

    def test_non_object_line(self):
        self.path.write_text('[1]\n', encoding="utf-8")
        with self.assertRaises(AppError):
            list(read_jsonl(self.path))
