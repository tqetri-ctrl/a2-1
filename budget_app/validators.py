"""입력 문자열을 검증해 값으로 바꾼다. 실패하면 AppError."""
import re
from datetime import date

from budget_app.errors import AppError
from budget_app.models import TxType


def parse_date(text: str) -> str:
    value = text.strip()
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value, re.ASCII):
            raise ValueError
        date.fromisoformat(value)
    except ValueError:
        raise AppError("날짜 형식이 올바르지 않습니다 (YYYY-MM-DD).", "예: 2024-01-15") from None
    return value


def parse_month(text: str) -> str:
    value = text.strip()
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", value, re.ASCII):
        raise AppError("월 형식이 올바르지 않습니다 (YYYY-MM).", "예: 2024-01")
    return value


def parse_positive_int(text: str) -> int:
    value = text.strip()
    if not re.fullmatch(r"[0-9]{1,18}", value) or int(value) == 0:
        raise AppError(f"1 이상의 정수가 아닙니다: {text!r}", "쉼표 없이 숫자만 입력하세요. 예: 10")
    return int(value)


def parse_amount(text: str) -> int:
    try:
        return parse_positive_int(text)
    except AppError:
        raise AppError("금액은 0보다 큰 정수여야 합니다.", "쉼표 없이 숫자만 입력하세요. 예: 15000") from None


def parse_type(text: str) -> TxType:
    value = text.strip().lower()
    if value == "income":
        return "income"
    if value == "expense":
        return "expense"
    raise AppError(f"허용되지 않은 타입입니다: {text!r}", "income 또는 expense를 입력하세요.")


def parse_name(text: str) -> str:
    value = text.strip()
    if not value or "," in value:
        raise AppError("이름이 비어 있거나 쉼표가 들어 있습니다.", "예: food")
    return value


def parse_day(text: str) -> int:
    value = text.strip()
    if not re.fullmatch(r"[0-9]{1,2}", value) or not 1 <= int(value) <= 31:
        raise AppError("일자는 1~31이어야 합니다.", "예: 25")
    return int(value)


def parse_tags(text: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(tag for part in text.split(",") if (tag := part.strip())))
