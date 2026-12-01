"""Persist Q&A history to a local JSONL file (one record per line)."""
from __future__ import annotations

import json
import time

from .config import PROJECT_ROOT

HISTORY_PATH = PROJECT_ROOT / "history.jsonl"


def append(question: str, answer: str, source: str = "") -> None:
    record = {
        "ts": time.time(),
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "question": question,
        "answer": answer,
        "source": source,
    }
    try:
        with HISTORY_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass


def load(limit: int = 300) -> list[dict]:
    if not HISTORY_PATH.exists():
        return []
    try:
        lines = HISTORY_PATH.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    records = []
    for line in lines[-limit:]:
        try:
            records.append(json.loads(line))
        except ValueError:
            continue
    return records
