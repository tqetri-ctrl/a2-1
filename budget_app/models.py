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
