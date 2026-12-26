from budget_app.models import SearchFilter, Transaction
from budget_app.repository import CategoryStore, TransactionRepository, init_data_dir
from budget_app.services import TransactionService
from tests.helpers import TempDirCase, run_cli


class SearchTest(TempDirCase):
    def setUp(self):
        super().setUp()
        init_data_dir(self.dir)
        TransactionRepository(self.dir).add_many([
            Transaction("TX-000001", "expense", "2024-01-01", 1, "food", "Lunch 김밥", ("meal",)),
            Transaction("TX-000002", "income", "2024-01-15", 2, "salary", "월급"),
            Transaction("TX-000003", "expense", "2024-02-01", 3, "transport", "버스", ("mealx",)),
        ])

    def ids(self, *options):
        code, out, _ = run_cli(["search", *options], self.dir)
        self.assertEqual(code, 0)
        return [line.split(" | ")[0] for line in out.splitlines() if line.startswith("TX-")]

    def test_each_condition(self):
        self.assertEqual(self.ids(), ["TX-000003", "TX-000002", "TX-000001"])
        self.assertEqual(self.ids("-from", "2024-01-15"), ["TX-000003", "TX-000002"])
        self.assertEqual(self.ids("-to", "2024-01-15"), ["TX-000002", "TX-000001"])
        self.assertEqual(self.ids("-category", "food"), ["TX-000001"])
        self.assertEqual(self.ids("-type", "income"), ["TX-000002"])
        self.assertEqual(self.ids("-q", "lunch"), ["TX-000001"])
        self.assertEqual(self.ids("-tag", "meal"), ["TX-000001"])

    def test_combined_and_empty(self):
        self.assertEqual(self.ids("-from", "2024-01-01", "-to", "2024-01-01", "-category", "food",
                                  "-type", "expense", "-q", "김밥", "-tag", "meal"), ["TX-000001"])
        self.assertIn("데이터 없음", run_cli(["search", "-q", "없음"], self.dir)[1])

    def test_reversed_range(self):
        self.assertEqual(run_cli(["search", "-from", "2024-02-01", "-to", "2024-01-01"], self.dir)[0], 1)

    def test_search_is_lazy(self):
        service = TransactionService(TransactionRepository(self.dir), CategoryStore(self.dir))
        result = service.search(SearchFilter())
        self.assertIs(iter(result), result)
        self.assertEqual(next(result).id, "TX-000003")
