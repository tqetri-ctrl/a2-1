"""JSONL 스트리밍 읽기와 원자적 쓰기."""
import json
import os
import tempfile
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, TextIO

from budget_app.errors import AppError

Row = dict[str, object]


# 잘못된 JSON·인코딩·필드 값이 일으키는 예외 (UnicodeDecodeError는 ValueError의 하위)
_BAD_LINE = (ValueError, KeyError, TypeError, AttributeError)


def _parse(raw: bytes, convert: Callable[[Row], Any] | None) -> Any:
    row = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(row, dict):
        raise ValueError
    return row if convert is None else convert(row)


def read_jsonl(path: Path, convert: Callable[[Row], Any] | None = None) -> Iterator[Any]:
    """앞에서부터 한 줄씩 읽는다. convert로 행을 객체로 바꾸며, 잘못된 줄은 행 번호를 알린다."""
    if not path.exists():
        return
    with path.open("rb") as file:
        for number, raw in enumerate(file, 1):
            if not raw.strip():
                continue
            try:
                yield _parse(raw, convert)
            except _BAD_LINE:
                shown = raw.decode("utf-8", "replace").strip()[:200]
                raise AppError(
                    f"데이터 파일이 손상되었습니다: {path.name} {number}행: {shown}",
                    f"{path} 의 {number}행을 고치거나 {path.parent / 'backups'} 의 백업으로 복구하세요.",
                ) from None


def _reverse_lines(path: Path, block_size: int) -> Iterator[bytes]:
    with path.open("rb") as file:
        position = file.seek(0, os.SEEK_END)
        tail = b""
        while position > 0:
            step = min(block_size, position)
            position -= step
            file.seek(position)
            # 첫 조각은 앞 블록에 이어지는 미완성 줄일 수 있어 다음 차례로 넘긴다.
            tail, *lines = (file.read(step) + tail).split(b"\n")
            yield from reversed(lines)
        yield tail


def read_jsonl_reverse(path: Path, convert: Callable[[Row], Any] | None = None,
                       block_size: int = 4096) -> Iterator[Any]:
    """끝에서부터 한 줄씩 읽는다. 완성된 줄만 디코딩해 한글이 깨지지 않는다."""
    if not path.exists():
        return
    for raw in _reverse_lines(path, block_size):
        if not raw.strip():
            continue
        try:
            item = _parse(raw, convert)
        except _BAD_LINE:
            for _ in read_jsonl(path, convert):  # 앞에서 다시 읽어 행 번호와 함께 알린다.
                pass
            raise
        yield item


@contextmanager
def atomic_writer(path: Path) -> Iterator[TextIO]:
    """임시 파일에 모두 쓴 뒤에만 원본을 교체한다."""
    descriptor, temp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with open(descriptor, "w", encoding="utf-8", newline="") as file:
            yield file
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def write_jsonl(path: Path, rows: Iterable[Row]) -> None:
    with atomic_writer(path) as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
