"""매매일지: logs/journal.csv 에 한 줄씩 추가한다 (logs/ 는 gitignore 대상)."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

FIELDS = ["logged_at", "kind", "date", "ticker", "side", "qty", "price", "fee", "note"]


class Journal:
    def __init__(self, path: Path):
        self.path = path

    def write(self, kind: str, **row) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        new = not self.path.exists()
        with self.path.open("a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
            if new:
                w.writeheader()
            w.writerow(
                {"logged_at": datetime.now().isoformat(timespec="seconds"), "kind": kind, **row}
            )
