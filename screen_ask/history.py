"""Session-based Q&A history.

A session is one line of work: several screenshots and questions that belong
together. Each turn keeps the thumbnail of the screenshot it was asked about,
so a past answer can be inspected later.
"""
from __future__ import annotations

import json
import time

from .config import PROJECT_ROOT

HISTORY_PATH = PROJECT_ROOT / "history.jsonl"
THUMB_DIR = PROJECT_ROOT / "captures"
THUMB_SIZE = 320


def _ensure_dirs() -> None:
    try:
        THUMB_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass


def save_thumbnail(image, session_id: str, turn: int) -> str:
    """Write a small JPEG next to the history file; return its path."""
    _ensure_dirs()
    path = THUMB_DIR / f"{session_id}_{turn}.jpg"
    try:
        img = image.convert("RGB")
        img.thumbnail((THUMB_SIZE, THUMB_SIZE))
        img.save(path, "JPEG", quality=82)
        return str(path)
    except Exception:
        return ""


def new_session_id() -> str:
    return time.strftime("%Y%m%d-%H%M%S")


def append(
    session_id: str,
    question: str,
    answer: str,
    thumb: str = "",
    turn: int = 0,
) -> None:
    """Append one turn to the session log (JSONL, one turn per line)."""
    record = {
        "session": session_id,
        "ts": time.time(),
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "turn": turn,
        "question": question,
        "answer": answer,
        "thumb": thumb,
    }
    try:
        with HISTORY_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass


def sessions(limit: int = 100) -> list[dict]:
    """Group turns by session, newest session first."""
    if not HISTORY_PATH.exists():
        return []
    try:
        lines = HISTORY_PATH.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []

    grouped: dict[str, list[dict]] = {}
    order: list[str] = []
    renames: dict[str, str] = {}
    for line in lines:
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        sid = rec.get("session") or "unknown"
        if rec.get("rename"):
            renames[sid] = rec["rename"]
            continue
        if sid not in grouped:
            grouped[sid] = []
            order.append(sid)
        grouped[sid].append(rec)

    out = []
    for sid in reversed(order[-limit:]):
        turns = sorted(grouped[sid], key=lambda r: (r.get("turn", 0), r.get("ts", 0)))
        if not turns:
            continue
        first_q = (turns[0].get("question") or "").replace("\n", " ")
        out.append({
            "session": sid,
            "time": turns[0].get("time", ""),
            "title": renames.get(sid) or first_q[:60] or "(无标题)",
            "turns": turns,
        })
    return out


def rename_session(session_id: str, title: str) -> None:
    """Store a user-chosen label; later reads prefer it over the first question."""
    record = {
        "session": session_id,
        "ts": time.time(),
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "rename": title.strip()[:60],
    }
    try:
        with HISTORY_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass


def day_label(time_text: str) -> str:
    """'2026-12-02 13:36:14' -> '今天' / '昨天' / '12月1日'."""
    import datetime

    try:
        d = datetime.datetime.strptime(time_text[:10], "%Y-%m-%d").date()
    except ValueError:
        return "更早"
    today = datetime.date.today()
    delta = (today - d).days
    if delta == 0:
        return "今天"
    if delta == 1:
        return "昨天"
    if delta < 7:
        return f"{delta} 天前"
    return f"{d.month}月{d.day}日"


def load_session(session_id: str) -> list[dict]:
    for s in sessions():
        if s["session"] == session_id:
            return s["turns"]
    return []
