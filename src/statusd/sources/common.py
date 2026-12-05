"""Helpers shared by the source adapters: safe reading, dates, states, priorities."""

from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime, timezone
from pathlib import Path

from statusd.config import Config
from statusd.fmt import clean
from statusd.models import BLOCKED, DONE, IN_PROGRESS, TODO, Item

MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_ITEMS = 50_000
MAX_CELL = 20_000
KEY_RE = re.compile(r"\b([A-Z][A-Z0-9]{1,9}-\d{1,6})\b")
BLOCKER_RE = re.compile(r"\bblocked\s+(?:by|on)\s*:?\s*([^\n.;]{3,90})", re.IGNORECASE)
_MON = {m: i + 1 for i, m in enumerate(
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))}


class SourceError(ValueError):
    pass


def read_text(path: Path) -> str:
    size = path.stat().st_size
    if size > MAX_FILE_BYTES:
        raise SourceError(f"{path}: larger than 20 MiB, refusing to read")
    return path.read_text(encoding="utf-8-sig", errors="replace")


def read_csv(text: str) -> list[dict[str, list[str]]]:
    """Rows as header -> list of values (Jira repeats headers such as ``Labels``)."""
    reader = csv.reader(io.StringIO(text))
    try:
        header = [h.strip() for h in next(reader)]
    except StopIteration:
        return []
    rows: list[dict[str, list[str]]] = []
    for raw in reader:
        if not any(cell.strip() for cell in raw):
            continue
        row: dict[str, list[str]] = {}
        for name, cell in zip(header, raw, strict=False):
            cell = clean(cell)[:MAX_CELL].strip()
            row.setdefault(name.lower(), []).append(cell)
        rows.append(row)
        if len(rows) > MAX_ITEMS:
            raise SourceError(f"more than {MAX_ITEMS} rows")
    return rows


def first(row: dict[str, list[str]], *names: str) -> str:
    """First non-empty value among the given (lower-case) column names."""
    for n in names:
        for v in row.get(n, []):
            if v:
                return v
    return ""


def every(row: dict[str, list[str]], *names: str) -> list[str]:
    out: list[str] = []
    for n in names:
        out.extend(v for v in row.get(n, []) if v)
    return out


def to_date(value: object) -> str:
    """Lenient date parser for tool exports; returns YYYY-MM-DD or ''.

    Handles ISO dates and datetimes, Jira's ``02/Dec/26 4:12 PM``, ``Dec 2, 2026`` and
    JavaScript's ``Wed Dec 02 2026 10:00:00 GMT+0000``.
    """
    s = clean(value).strip()
    if not s:
        return ""
    m = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        return _ymd(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.match(r"(\d{1,2})/([A-Za-z]{3})[a-z]*/(\d{2,4})", s)
    if m:
        y = int(m.group(3))
        return _ymd(y + 2000 if y < 100 else y, _MON.get(m.group(2).lower(), 0), int(m.group(1)))
    m = re.search(r"([A-Za-z]{3})[a-z]*\.? (\d{1,2}),? (\d{4})", s)
    if m and m.group(1).lower() in _MON:
        return _ymd(int(m.group(3)), _MON[m.group(1).lower()], int(m.group(2)))
    m = re.match(r"(\d{1,2}) ([A-Za-z]{3})[a-z]* (\d{4})", s)
    if m and m.group(2).lower() in _MON:
        return _ymd(int(m.group(3)), _MON[m.group(2).lower()], int(m.group(1)))
    return ""


def _ymd(y: int, m: int, d: int) -> str:
    try:
        return date(y, m, d).isoformat()
    except ValueError:
        return ""


def epoch_date(ts: object) -> str:
    try:
        return datetime.fromtimestamp(float(str(ts)), tz=timezone.utc).date().isoformat()
    except (ValueError, OverflowError, OSError):
        return ""


def norm_priority(value: object) -> str:
    v = clean(value).strip().lower()
    v = re.sub(r"^(priority|prio|p)[:/ _-]*", lambda m: "p" if m.group(1) == "p" else "", v)
    table = {
        "urgent": "urgent", "highest": "urgent", "blocker": "urgent", "critical": "urgent",
        "p0": "urgent", "0": "urgent", "1": "urgent",
        "high": "high", "major": "high", "p1": "high", "2": "high",
        "medium": "medium", "normal": "medium", "p2": "medium", "3": "medium",
        "low": "low", "minor": "low", "lowest": "low", "trivial": "low", "p3": "low",
        "p4": "low", "4": "low",
    }
    return table.get(v, "none")


def norm_state(status: str, labels: list[str], cfg: Config, flagged: bool = False) -> str:
    """Map a tool status (plus blocked/in-progress labels) to a normalised state."""
    word = " ".join(clean(status).lower().replace("_", " ").split())
    state = cfg.status_words.get(word)
    if state is None:
        if any(w in word for w in ("done", "complete", "closed", "release", "ship", "deploy")):
            state = DONE
        elif "block" in word or "hold" in word:
            state = BLOCKED
        elif any(w in word for w in ("progress", "review", "dev", "test", "qa")):
            state = IN_PROGRESS
        else:
            state = TODO
    low = {lab.lower() for lab in labels}
    if state in (TODO, IN_PROGRESS) and (flagged or low & set(cfg.blocked_labels)):
        return BLOCKED
    if state == TODO and low & set(cfg.in_progress_labels):
        return IN_PROGRESS
    return state


def find_refs(*texts: str, own: str = "") -> list[str]:
    """Tracker keys (ENG-142) mentioned in titles, bodies or branch names."""
    out: list[str] = []
    for t in texts:
        for k in KEY_RE.findall(clean(t).upper().replace("_", "-") if t else ""):
            if k != own and k not in out:
                out.append(k)
    return out[:20]


def find_blocker(*texts: str) -> str:
    for t in texts:
        m = BLOCKER_RE.search(clean(t))
        if m:
            return " ".join(m.group(1).split()).rstrip(" ,")
    return ""


def to_float(value: object) -> float | None:
    try:
        f = float(clean(value).strip())
    except ValueError:
        return None
    return f if 0 <= f < 10_000 else None


def finish(item: Item) -> Item:
    item.title = " ".join(clean(item.title).split())[:300] or item.key
    item.labels = [" ".join(clean(lab).split())[:60] for lab in item.labels if lab][:30]
    item.assignee = " ".join(clean(item.assignee).split())[:80]
    return item
