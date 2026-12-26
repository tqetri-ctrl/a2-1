"""JSONL 스트리밍 읽기와 원자적 쓰기."""
import json
import os
import tempfile
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TextIO

from budget_app.errors import AppError

Row = dict[str, object]


def _parse(line: str, path: Path, where: str) -> Row:
    try:
        row = json.loads(line)
        if not isinstance(row, dict):
            raise ValueError
    except ValueError:
        raise AppError(
            f"데이터 파일이 손상되었습니다: {path.name} {where}",
            f"{path} 의 해당 줄을 고치거나 data/backups의 백업으로 복구하세요.",
        ) from None
    return row


def read_jsonl(path: Path) -> Iterator[Row]:
    """앞에서부터 한 줄씩 읽는다."""
    if not path.exists():
        return
    with path.open(encoding="utf-8-sig") as file:
        for number, line in enumerate(file, 1):
            if line.strip():
                yield _parse(line, path, f"{number}행")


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


def read_jsonl_reverse(path: Path, block_size: int = 4096) -> Iterator[Row]:
    """끝에서부터 한 줄씩 읽는다. 완성된 줄만 디코딩해 한글이 깨지지 않는다."""
    if not path.exists():
        return
    for raw in _reverse_lines(path, block_size):
        if raw.strip():
            yield _parse(raw.decode("utf-8-sig"), path, "(끝에서 읽는 중)")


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
