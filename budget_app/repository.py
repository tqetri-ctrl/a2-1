"""파일 저장소. 거래 파일은 (날짜, id 순번) 오름차순을 유지한다."""
import heapq
import json
from collections.abc import Iterable, Iterator
from dataclasses import asdict, replace as with_changes
from operator import attrgetter
from pathlib import Path

from budget_app.errors import AppError
from budget_app.models import Budget, Transaction
from budget_app.storage import Row, atomic_writer, read_jsonl, read_jsonl_reverse, write_jsonl

DEFAULT_CATEGORIES = ("food", "transport", "rent", "salary", "etc")
_sort_key = attrgetter("sort_key")


class TransactionRepository:
    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / "transactions.jsonl"
        self.meta_path = data_dir / "meta.json"

    def iter_oldest(self) -> Iterator[Transaction]:
        return read_jsonl(self.path, Transaction.from_dict)

    def iter_newest(self) -> Iterator[Transaction]:
        return read_jsonl_reverse(self.path, Transaction.from_dict)

    def reserve_ids(self, count: int) -> list[str]:
        """번호를 먼저 확정해, 저장에 실패해도 번호가 재사용되지 않게 한다."""
        # meta.json이 뒤처져도(손으로 고침, 백업 복구) 파일에 있는 번호는 다시 쓰지 않는다.
        highest = max((tx.sort_key[1] for tx in self.iter_oldest()), default=0)
        start = max(self._next_seq(), highest + 1)
        with atomic_writer(self.meta_path) as file:
            json.dump({"next_seq": start + count}, file)
        return [f"TX-{number:06d}" for number in range(start, start + count)]

    def _next_seq(self) -> int:
        if not self.meta_path.exists():
            return 1
        try:
            return int(json.loads(self.meta_path.read_text(encoding="utf-8"))["next_seq"])
        except (KeyError, TypeError, ValueError):
            raise AppError("meta.json이 손상되었습니다.",
                           f"{self.meta_path} 를 지우면 다시 만들어집니다.") from None

    def _write(self, transactions: Iterable[Transaction]) -> None:
        write_jsonl(self.path, (tx.to_dict() for tx in transactions))

    def add_many(self, transactions: list[Transaction]) -> None:
        new = sorted(transactions, key=_sort_key)
        self._write(heapq.merge(self.iter_oldest(), new, key=_sort_key))

    def get(self, tx_id: str) -> Transaction | None:
        found = None
        for tx in self.iter_oldest():  # 끝까지 읽어 파일을 닫는다 (Windows는 열린 파일을 교체 불가)
            if tx.id == tx_id:
                found = tx
        return found

    def _without(self, tx_id: str) -> Iterator[Transaction]:
        return (tx for tx in self.iter_oldest() if tx.id != tx_id)

    def replace(self, transaction: Transaction) -> bool:
        if self.get(transaction.id) is None:
            return False
        self._write(heapq.merge(self._without(transaction.id), [transaction], key=_sort_key))
        return True

    def delete(self, tx_id: str) -> bool:
        if self.get(tx_id) is None:
            return False
        self._write(self._without(tx_id))
        return True

    def uses_category(self, name: str) -> bool:
        return sum(tx.category == name for tx in self.iter_oldest()) > 0

    def rename_category(self, old: str, new: str) -> int:
        count = 0

        def renamed() -> Iterator[Transaction]:
            nonlocal count
            for tx in self.iter_oldest():
                if tx.category == old:
                    count += 1
                    tx = with_changes(tx, category=new)
                yield tx

        self._write(renamed())
        return count


class CategoryStore:
    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / "categories.jsonl"

    def list_all(self) -> list[str]:
        return list(read_jsonl(self.path, lambda row: str(row["name"])))

    def exists(self, name: str) -> bool:
        return name in self.list_all()

    def add(self, name: str) -> bool:
        names = self.list_all()
        if name in names:
            return False
        self.save([*names, name])
        return True

    def remove(self, name: str) -> bool:
        names = self.list_all()
        if name not in names:
            return False
        self.save([other for other in names if other != name])
        return True

    def save(self, names: Iterable[str]) -> None:
        write_jsonl(self.path, ({"name": name} for name in names))


class BudgetStore:
    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / "budgets.jsonl"

    def list_all(self) -> list[Budget]:
        return sorted(read_jsonl(self.path, Budget.from_dict), key=attrgetter("month"))

    def get(self, month: str) -> Budget | None:
        return next((budget for budget in self.list_all() if budget.month == month), None)

    def set(self, budget: Budget) -> None:
        others = [old for old in self.list_all() if old.month != budget.month]
        write_jsonl(self.path, (asdict(item) for item in [*others, budget]))


def init_data_dir(data_dir: Path) -> list[str]:
    """없는 데이터 파일을 만들고 빈 카테고리는 기본값으로 채운다. 만든 파일명을 반환한다."""
    data_dir.mkdir(parents=True, exist_ok=True)
    created = []
    for name in ("transactions.jsonl", "categories.jsonl", "budgets.jsonl"):
        if not (data_dir / name).exists():
            (data_dir / name).touch()
            created.append(name)
    categories = CategoryStore(data_dir)
    if not categories.list_all():
        categories.save(DEFAULT_CATEGORIES)
    return created
