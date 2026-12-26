"""반복 내역 (월급/월세처럼 매월 생성)."""
from calendar import monthrange
from collections.abc import Iterable
from dataclasses import asdict, replace
from pathlib import Path
from typing import TYPE_CHECKING

from budget_app.models import RecurringRule, TxType
from budget_app.repository import decode
from budget_app.storage import read_jsonl, write_jsonl

if TYPE_CHECKING:
    from budget_app.services import TransactionService


class RecurringStore:
    def __init__(self, data_dir: Path) -> None:
        self.path = data_dir / "recurring.jsonl"

    def list_all(self) -> list[RecurringRule]:
        return list(decode(read_jsonl(self.path), RecurringRule.from_dict, self.path))

    def save_all(self, rules: Iterable[RecurringRule]) -> None:
        write_jsonl(self.path, (asdict(rule) for rule in rules))

    def add(self, type: TxType, day: int, amount: int, category: str, memo: str = "",
            tags: tuple[str, ...] = ()) -> RecurringRule:
        rules = self.list_all()
        number = max((int(rule.id.removeprefix("RC-")) for rule in rules), default=0) + 1
        rule = RecurringRule(f"RC-{number:04d}", type, day, amount, category, memo, tags)
        self.save_all([*rules, rule])
        return rule

    def remove(self, rule_id: str) -> bool:
        rules = self.list_all()
        kept = [rule for rule in rules if rule.id != rule_id]
        if len(kept) == len(rules):
            return False
        self.save_all(kept)
        return True


def apply_month(month: str, store: RecurringStore,
                service: "TransactionService") -> tuple[int, int]:
    """(생성, 건너뜀) 건수. 없는 날짜는 말일로, 같은 달은 한 번만 생성한다."""
    rules = store.list_all()
    last_day = monthrange(int(month[:4]), int(month[5:]))[1]
    created = 0
    for index, rule in enumerate(rules):
        if month in rule.applied:
            continue
        service.add(rule.type, f"{month}-{min(rule.day, last_day):02d}", rule.amount,
                    rule.category, rule.memo, rule.tags)
        rules[index] = replace(rule, applied=(*rule.applied, month))
        store.save_all(rules)  # 중간에 실패해도 생성한 달은 남도록 건마다 저장
        created += 1
    return created, len(rules) - created
