"""화면 출력 형식 (표 정렬)."""
from unicodedata import east_asian_width

from budget_app.models import Transaction


def pad(text: str, width: int) -> str:
    """한글처럼 두 칸을 차지하는 문자를 고려해 오른쪽을 채운다."""
    used = sum(2 if east_asian_width(char) in "WF" else 1 for char in text)
    return text + " " * max(0, width - used)


def format_row(tx: Transaction) -> str:
    """폭을 고정해, 전체를 모으지 않고 한 줄씩 출력할 수 있게 한다."""
    note = " ".join([tx.memo.replace("\n", " "), *(f"#{tag}" for tag in tx.tags)]).strip()
    return " | ".join([
        tx.id, tx.date, pad(tx.type, 7), pad(tx.category, 10), f"{tx.amount:>10}", note,
    ]).rstrip()
