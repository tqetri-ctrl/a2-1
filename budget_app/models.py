"""데이터 구조."""
from dataclasses import asdict, dataclass
from typing import Literal

TxType = Literal["income", "expense"]


@dataclass(frozen=True)
class Transaction:
    id: str
    type: TxType
    date: str
    amount: int
    category: str
    memo: str = ""
    tags: tuple[str, ...] = ()

    @property
    def sort_key(self) -> tuple[str, int]:
        """저장·조회 순서: 날짜, 그다음 id 순번."""
        return self.date, int(self.id.removeprefix("TX-"))

    def to_dict(self) -> dict[str, object]:
        return {**asdict(self), "tags": list(self.tags)}

    @classmethod
    def from_dict(cls, data: dict) -> "Transaction":
        """필드가 없거나 형식이 다르면 KeyError/TypeError/ValueError."""
        tx = cls(**{**data, "tags": tuple(data.get("tags", ()))})
        text = (tx.id, tx.date, tx.category, tx.memo, *tx.tags)
        if (tx.type not in ("income", "expense") or type(tx.amount) is not int
                or not all(isinstance(value, str) for value in text)):
            raise ValueError("필드 형식 오류")
        tx.sort_key  # id 형식 확인
        return tx


@dataclass(frozen=True)
class Budget:
    month: str
    amount: int


@dataclass(frozen=True)
class SearchFilter:
    """지정한 조건을 모두 만족(AND)해야 한다. 기간은 양 끝을 포함한다."""

    date_from: str | None = None
    date_to: str | None = None
    category: str | None = None
    type: TxType | None = None
    query: str | None = None
    tag: str | None = None

    def matches(self, tx: Transaction) -> bool:
        return ((self.date_from is None or tx.date >= self.date_from)
                and (self.date_to is None or tx.date <= self.date_to)
                and (self.category is None or tx.category == self.category)
                and (self.type is None or tx.type == self.type)
                and (self.query is None or self.query.casefold() in tx.memo.casefold())
                and (self.tag is None or self.tag in tx.tags))


@dataclass(frozen=True)
class Summary:
    month: str
    count: int
    income: int
    expense: int
    top: list[tuple[str, int]]
    budget: int | None

    @property
    def balance(self) -> int:
        return self.income - self.expense

    @property
    def usage(self) -> float | None:
        return None if self.budget is None else round(self.expense / self.budget * 100, 1)

    @property
    def over(self) -> int:
        return 0 if self.budget is None else max(0, self.expense - self.budget)


@dataclass(frozen=True)
class RecurringRule:
    """매월 day일에 생성하는 거래. applied는 이미 생성한 달."""

    id: str
    type: TxType
    day: int
    amount: int
    category: str
    memo: str = ""
    tags: tuple[str, ...] = ()
    applied: tuple[str, ...] = ()

    @classmethod
    def from_dict(cls, data: dict) -> "RecurringRule":
        rule = cls(**{**data, "tags": tuple(data.get("tags", ())),
                      "applied": tuple(data.get("applied", ()))})
        if (rule.type not in ("income", "expense") or type(rule.day) is not int
                or not 1 <= rule.day <= 31 or type(rule.amount) is not int):
            raise ValueError("필드 형식 오류")
        int(rule.id.removeprefix("RC-"))
        return rule
