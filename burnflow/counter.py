from __future__ import annotations

from datetime import date
from pathlib import Path


def next_daily_sequence(counter_file: Path, current_date: date) -> int:
    date_key = current_date.strftime("%Y%m%d")
    existing = counter_file.read_text(encoding="utf-8").strip()

    if not existing:
        counter_file.write_text(f"{date_key}|1", encoding="utf-8")
        return 1

    stored_date, _, stored_value = existing.partition("|")
    if stored_date != date_key:
        counter_file.write_text(f"{date_key}|1", encoding="utf-8")
        return 1

    next_value = int(stored_value or "0") + 1
    counter_file.write_text(f"{date_key}|{next_value}", encoding="utf-8")
    return next_value
