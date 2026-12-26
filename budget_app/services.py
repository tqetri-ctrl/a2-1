"""업무 규칙."""
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import replace as with_changes
from itertools import islice

from budget_app.errors import AppError
from budget_app.models import Budget, SearchFilter, Summary, Transaction, TxType
from budget_app.recurring import RecurringStore
from budget_app.repository import BudgetStore, CategoryStore, TransactionRepository
from budget_app.validators import parse_amount, parse_date, parse_tags, parse_type


def _not_found(tx_id: str) -> AppError:
    return AppError(f"없는 데이터입니다: id={tx_id}", "list 명령으로 id를 확인하세요.")


class TransactionService:
    def __init__(self, repo: TransactionRepository, categories: CategoryStore,
                 recurring: RecurringStore | None = None) -> None:
        self.repo = repo
        self.categories = categories
        self.recurring = recurring

    def add_category(self, name: str) -> None:
        if not self.categories.add(name):
            raise AppError(f"이미 있는 카테고리입니다: {name}", "category list로 확인하세요.")

    def require_category(self, name: str) -> str:
        names = self.categories.list_all()
        if name not in names:
            raise AppError(f"등록되지 않은 카테고리입니다: {name}",
                           f"등록된 목록: {', '.join(names)} / 새로 등록: category add")
        return name

    def remove_category(self, name: str, replace: str | None = None) -> int:
        """삭제하고, replace로 옮긴 거래 수를 반환한다."""
        self.require_category(name)
        if replace is not None:
            if replace == name:
                raise AppError("대체 카테고리가 삭제 대상과 같습니다.", "다른 카테고리를 지정하세요.")
            self.require_category(replace)
        rules = self.recurring.list_all() if self.recurring else []
        rule_uses = any(rule.category == name for rule in rules)
        tx_uses = self.repo.uses_category(name)
        if (tx_uses or rule_uses) and replace is None:
            raise AppError(f"사용 중인 카테고리는 삭제할 수 없습니다: {name}",
                           "category remove -replace <대체 카테고리> 로 거래를 옮기고 삭제하세요.")
        moved = 0
        if tx_uses:
            moved = self.repo.rename_category(name, replace)
        if rule_uses:
            self.recurring.save_all(
                with_changes(rule, category=replace) if rule.category == name else rule
                for rule in rules)
        self.categories.remove(name)
        return moved

    def add(self, type: TxType, date: str, amount: int, category: str, memo: str = "",
            tags: tuple[str, ...] = ()) -> Transaction:
        self.require_category(category)
        tx = Transaction(self.repo.reserve_ids(1)[0], type, date, amount, category, memo, tags)
        self.repo.add_many([tx])
        return tx

    def recent(self, limit: int) -> Iterator[Transaction]:
        return islice(self.repo.iter_newest(), limit)

    def search(self, condition: SearchFilter) -> Iterator[Transaction]:
        return filter(condition.matches, self.repo.iter_newest())

    def update(self, tx_id: str, changes: dict[str, str]) -> Transaction:
        """모든 값이 검증을 통과한 뒤 한 번만 저장한다."""
        if not changes:
            raise AppError("수정할 항목이 없습니다.", "-date -type -category -amount -memo -tags 중 지정하세요.")
        current = self.repo.get(tx_id)
        if current is None:
            raise _not_found(tx_id)
        parsers: dict[str, Callable[[str], object]] = {
            "date": parse_date, "type": parse_type, "amount": parse_amount, "tags": parse_tags,
            "category": lambda text: self.require_category(text.strip()), "memo": str.strip,
        }
        updated = with_changes(current, **{name: parsers[name](text) for name, text in changes.items()})
        self.repo.replace(updated)
        return updated

    def delete(self, tx_id: str) -> None:
        if not self.repo.delete(tx_id):
            raise _not_found(tx_id)


class BudgetService:
    def __init__(self, repo: TransactionRepository, budgets: BudgetStore) -> None:
        self.repo = repo
        self.budgets = budgets

    def set_budget(self, month: str, amount: int) -> None:
        self.budgets.set(Budget(month, amount))

    def summarize(self, month: str, top: int = 3) -> Summary:
        count = income = expense = 0
        by_category: Counter[str] = Counter()
        for tx in self.repo.iter_newest():
            current = tx.date[:7]
            if current < month:  # 최신순이므로 더 과거는 볼 필요가 없다.
                break
            if current != month:
                continue
            count += 1
            if tx.type == "income":
                income += tx.amount
            else:
                expense += tx.amount
                by_category[tx.category] += tx.amount
        ranked = sorted(by_category.items(), key=lambda item: (-item[1], item[0]))[:top]
        budget = self.budgets.get(month)
        return Summary(month, count, income, expense, ranked, budget.amount if budget else None)
