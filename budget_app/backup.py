"""타임스탬프 폴더로 데이터 파일을 복사한다."""
import shutil
from datetime import datetime
from itertools import count
from pathlib import Path


def create_backup(data_dir: Path, now: datetime) -> Path:
    stamp = now.strftime("%Y%m%d-%H%M%S")
    for number in count():
        target = data_dir / "backups" / (f"{stamp}-{number}" if number else stamp)
        if not target.exists():
            break
    target.mkdir(parents=True)
    for source in [*data_dir.glob("*.jsonl"), data_dir / "meta.json"]:
        if source.exists():
            shutil.copy2(source, target / source.name)
    return target
