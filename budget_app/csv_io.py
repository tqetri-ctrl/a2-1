"""CSV 가져오기/내보내기. 스키마: date,type,category,amount,memo,tags (UTF-8, 헤더 포함)."""
import csv
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from budget_app.errors import AppError
from budget_app.models import Transaction
from budget_app.repository import CategoryStore, TransactionRepository
from budget_app.storage import atomic_writer
from budget_app.validators import parse_amount, parse_date, parse_tags, parse_type

CSV_COLUMNS = ("date", "type", "category", "amount", "memo", "tags")
REQUIRED_COLUMNS = CSV_COLUMNS[:4]


@dataclass
class ImportResult:
    imported: int = 0
    skipped: int = 0
    errors: list[str] = field(default_factory=list)


def export_csv(path: Path, rows: Iterable[Transaction]) -> int:
    count = 0
    with atomic_writer(path) as file:
        writer = csv.writer(file)
        writer.writerow(CSV_COLUMNS)
        for tx in rows:
            writer.writerow([tx.date, tx.type, tx.category, tx.amount, tx.memo, ",".join(tx.tags)])
            count += 1
    return count


def import_csv(path: Path, repo: TransactionRepository, categories: CategoryStore) -> ImportResult:
    """파일을 끝까지 검사한 뒤 유효한 행만 한 번에 저장한다."""
    if not path.is_file():
        raise AppError(f"파일을 찾을 수 없습니다: {path}", "-from 에 CSV 파일 경로를 지정하세요.")
    names = set(categories.list_all())
    result = ImportResult()
    valid: list[dict] = []
    try:
        with path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file, restval="", strict=True)
            missing = [name for name in REQUIRED_COLUMNS if name not in (reader.fieldnames or [])]
            if missing:
                raise AppError(f"CSV 헤더에 필수 열이 없습니다: {', '.join(missing)}",
                               f"첫 줄은 {','.join(CSV_COLUMNS)} 형식이어야 합니다.")
            for row in reader:
                try:
                    category = row["category"].strip()
                    if category not in names:
                        raise AppError(f"등록되지 않은 카테고리입니다: {category}", "category add")
                    valid.append({
                        "type": parse_type(row["type"]), "date": parse_date(row["date"]),
                        "amount": parse_amount(row["amount"]), "category": category,
                        "memo": row.get("memo", ""), "tags": parse_tags(row.get("tags", "")),
                    })
                except AppError as error:
                    result.skipped += 1
                    result.errors.append(f"{reader.line_num}행: {error.cause}")
    except csv.Error as error:
        raise AppError(f"CSV 형식이 올바르지 않습니다: {error}", "따옴표와 쉼표를 확인하세요.") from None
    if valid:
        ids = repo.reserve_ids(len(valid))
        repo.add_many([Transaction(tx_id, **values) for tx_id, values in zip(ids, valid)])
    result.imported = len(valid)
    return result
