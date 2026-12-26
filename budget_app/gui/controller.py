"""화면 상태와 동작. 위젯을 모르며 검증과 업무 규칙은 기존 모듈을 사용한다."""
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from itertools import islice
from pathlib import Path
from typing import TypeVar

from budget_app.backup import create_backup
from budget_app.csv_io import (ImportResult, check_export_target, export_csv, export_range,
                               import_csv)
from budget_app.errors import AppError
from budget_app.models import Budget, RecurringRule, SearchFilter, Summary, Transaction
from budget_app.recurring import RecurringStore, apply_month
from budget_app.repository import BudgetStore, CategoryStore, TransactionRepository
from budget_app.services import BudgetService, TransactionService
from budget_app.validators import (parse_amount, parse_date, parse_day, parse_month,
                                   parse_name, parse_tags, parse_type)

PAGE_SIZE = 200
T = TypeVar("T")


@dataclass(frozen=True)
class FormValues:
    date: str
    type: str
    category: str
    amount: str
    memo: str = ""
    tags: str = ""


class FormError(Exception):
    """입력 칸별 오류."""

    def __init__(self, errors: dict[str, AppError]) -> None:
        super().__init__(", ".join(errors))
        self.errors = errors


@dataclass(frozen=True)
class Page:
    rows: list[Transaction]
    has_more: bool


def normalize_amount(text: str) -> str:
    """자리가 맞는 천 단위 쉼표만 없앤다. '1,5'는 그대로 두어 검증에서 걸리게 한다."""
    value = text.strip()
    if re.fullmatch(r"[0-9]{1,3}(,[0-9]{3})+", value):
        return value.replace(",", "")
    return value


def parse_screen_amount(text: str) -> int:
    """화면 입력용: 천 단위 쉼표를 허용하고, 안내 문구도 그에 맞춘다."""
    try:
        return parse_amount(normalize_amount(text))
    except AppError as error:
        raise AppError(error.cause, "숫자를 입력하세요. 예: 15000 또는 15,000") from None


def check_fields(checks: dict[str, Callable[[], object]]) -> None:
    """모든 칸을 검사해 오류를 한꺼번에 알린다."""
    errors: dict[str, AppError] = {}
    for name, check in checks.items():
        try:
            check()
        except AppError as error:
            errors[name] = error
    if errors:
        raise FormError(errors)


def screen_hint(action: Callable[[], T], hint: str, cause: str | None = None) -> T:
    """콘솔 명령이 섞인 안내를 화면에 맞는 문구로 바꾼다."""
    try:
        return action()
    except AppError as error:
        raise AppError(cause or error.cause, hint) from None


class Controller:
    def __init__(self, data_dir: Path, clock: Callable[[], date] = date.today) -> None:
        self.data_dir = data_dir
        self.clock = clock
        self.month = self.today.strftime("%Y-%m")
        self.condition = SearchFilter()
        self.limit = PAGE_SIZE
        self.repo = TransactionRepository(data_dir)
        self.category_store = CategoryStore(data_dir)
        self.rule_store = RecurringStore(data_dir)
        self.budget_store = BudgetStore(data_dir)
        self.service = TransactionService(self.repo, self.category_store, self.rule_store)
        self.budget_service = BudgetService(self.repo, self.budget_store)

    @property
    def today(self) -> date:
        return self.clock()

    # 보기 ---------------------------------------------------------------
    @property
    def is_searching(self) -> bool:
        return self.condition != SearchFilter()

    def set_month(self, text: str) -> None:
        self.month = parse_month(text)
        self.limit = PAGE_SIZE

    def shift_month(self, delta: int) -> None:
        year, month = map(int, self.month.split("-"))
        year, index = divmod(year * 12 + month - 1 + delta, 12)
        self.set_month(f"{year:04d}-{index + 1:02d}")

    def this_month(self) -> None:
        self.set_month(self.today.strftime("%Y-%m"))

    def set_search(self, date_from: str, date_to: str, type: str, category: str,
                   query: str, tag: str) -> None:
        start = parse_date(date_from) if date_from.strip() else None
        end = parse_date(date_to) if date_to.strip() else None
        if start and end and start > end:
            raise AppError("시작일이 종료일보다 늦습니다.", "시작일에 더 이른 날짜를 입력하세요.")
        self.condition = SearchFilter(
            date_from=start, date_to=end, category=category or None,
            type=parse_type(type) if type else None,
            query=query or None, tag=tag.strip() or None,
        )
        self.limit = PAGE_SIZE

    def clear_search(self) -> None:
        self.condition = SearchFilter()
        self.limit = PAGE_SIZE

    def more(self) -> None:
        self.limit += PAGE_SIZE

    def page(self) -> Page:
        condition = self.condition if self.is_searching else SearchFilter(
            date_from=f"{self.month}-01", date_to=f"{self.month}-31")
        # 리스트로 만든 뒤 제너레이터 참조를 버려 파일이 닫히게 한다.
        rows = list(islice(self.service.search(condition), self.limit + 1))
        return Page(rows[:self.limit], len(rows) > self.limit)

    def summary(self) -> Summary:
        return self.budget_service.summarize(self.month, top=3)

    def categories(self) -> list[str]:
        return self.category_store.list_all()

    def in_view(self, tx: Transaction) -> bool:
        return self.condition.matches(tx) if self.is_searching else tx.date[:7] == self.month

    # 카테고리와 예산 ----------------------------------------------------
    def add_category(self, name: str) -> None:
        value = parse_name(name)
        screen_hint(lambda: self.service.add_category(value), "목록에서 확인하세요.")

    def category_usage(self, name: str) -> tuple[int, int]:
        """(거래 수, 반복 규칙 수)."""
        return (sum(tx.category == name for tx in self.repo.iter_oldest()),
                sum(rule.category == name for rule in self.rule_store.list_all()))

    def remove_category(self, name: str, replace: str | None = None) -> int:
        return self.service.remove_category(name, replace)

    def set_budget(self, amount_text: str) -> None:
        self.budget_service.set_budget(self.month, parse_screen_amount(amount_text))

    def budgets(self) -> list[Budget]:
        return self.budget_store.list_all()

    # 반복 내역 ----------------------------------------------------------
    def rules(self) -> list[RecurringRule]:
        return self.rule_store.list_all()

    def add_rule(self, day: str, values: FormValues) -> RecurringRule:
        self.categories()  # 파일 손상은 칸 오류가 아니라 팝업으로 알린다.
        check_fields({
            "day": lambda: parse_day(day),
            "type": lambda: parse_type(values.type),
            "category": lambda: self._check_category(values.category),
            "amount": lambda: parse_screen_amount(values.amount),
        })
        return self.rule_store.add(parse_type(values.type), parse_day(day), parse_screen_amount(values.amount),
                                   values.category.strip(), values.memo.strip(), parse_tags(values.tags))

    def remove_rule(self, rule_id: str) -> None:
        if not self.rule_store.remove(rule_id):
            raise AppError(f"없는 반복 내역입니다: {rule_id}", "창을 다시 열어 확인하세요.")

    def apply_rules(self) -> tuple[int, int]:
        return apply_month(self.month, self.rule_store, self.service)

    # 파일 ---------------------------------------------------------------
    def import_file(self, path: Path) -> ImportResult:
        if not path.is_file():
            raise AppError(f"파일을 찾을 수 없습니다: {path}", "파일을 다시 선택하세요.")
        return import_csv(path, self.repo, self.category_store)

    def export_period(self, month: str | None, date_from: str | None,
                      date_to: str | None) -> tuple[str | None, str | None]:
        try:
            return export_range(month, date_from, date_to)
        except AppError as error:  # 콘솔 옵션 이름이 없는 안내로 바꾼다.
            raise AppError(error.cause, "시작일과 종료일을 확인하세요.") from None

    def export_file(self, path: Path, month: str | None, date_from: str | None,
                    date_to: str | None) -> int:
        start, end = self.export_period(month, date_from, date_to)
        try:
            check_export_target(path, self.data_dir)
        except AppError as error:
            raise AppError(error.cause, "다른 파일 이름을 지정하세요.") from None
        return export_csv(path, self.service.search(SearchFilter(date_from=start, date_to=end)))

    def backup(self) -> Path:
        return create_backup(self.data_dir, datetime.now())

    # 거래 ---------------------------------------------------------------
    def get(self, tx_id: str) -> Transaction | None:
        return self.repo.get(tx_id)

    def save(self, tx_id: str | None, values: FormValues) -> Transaction:
        self.categories()  # 파일 손상은 칸 오류가 아니라 팝업으로 알린다.
        check_fields({
            "date": lambda: parse_date(values.date),
            "type": lambda: parse_type(values.type),
            "category": lambda: self._check_category(values.category),
            "amount": lambda: parse_screen_amount(values.amount),
        })
        if tx_id is None:
            return self.service.add(
                parse_type(values.type), parse_date(values.date), parse_screen_amount(values.amount),
                values.category.strip(), values.memo.strip(), parse_tags(values.tags))
        current = self._require(tx_id)
        amount = normalize_amount(values.amount)
        shown = {
            "date": current.date, "type": current.type, "category": current.category,
            "amount": str(current.amount), "memo": current.memo, "tags": ",".join(current.tags),
        }
        entered = {
            "date": values.date, "type": values.type, "category": values.category,
            "amount": amount, "memo": values.memo, "tags": values.tags,
        }
        # 바꾼 칸만 저장해, 손대지 않은 메모의 공백·줄바꿈이 다듬어지지 않게 한다.
        changes = {name: text for name, text in entered.items() if text != shown[name]}
        return self.service.update(tx_id, changes) if changes else current

    def delete(self, tx_id: str) -> None:
        self._require(tx_id)
        self.service.delete(tx_id)

    def _check_category(self, name: str) -> None:
        value = name.strip()
        screen_hint(lambda: self.service.require_category(value), "목록에서 고르거나 [+]로 추가하세요.",
                    None if value else "카테고리를 선택하세요.")

    def _require(self, tx_id: str) -> Transaction:
        current = self.repo.get(tx_id)
        if current is None:
            raise AppError(f"없는 데이터입니다: id={tx_id}", "F5로 다시 읽어 주세요.")
        return current
