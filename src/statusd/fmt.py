"""Small formatting and escaping helpers shared by every renderer."""

from __future__ import annotations

import html
import re
from datetime import date

_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def clean(text: object) -> str:
    """Drop control characters that would make XML/HTML ill-formed."""
    return _CTRL.sub("", "" if text is None else str(text))


def esc(text: object) -> str:
    """Escape for HTML/SVG text and attribute contexts."""
    return html.escape(clean(text), quote=True)


def md(text: object) -> str:
    """Make text safe inside Markdown (tables, lists): no pipes, no newlines, no raw HTML."""
    out = clean(text).replace("\n", " ").replace("|", "\\|")
    return out.replace("<", "&lt;").replace(">", "&gt;").strip()


def parse_date(value: object) -> date | None:
    """Parse the leading ``YYYY-MM-DD`` of an ISO date or datetime; None if absent."""
    m = re.match(r"\s*(\d{4})-(\d{2})-(\d{2})", clean(value))
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def short_date(value: object) -> str:
    """'2026-12-15' -> '15 Dec'; empty for missing values."""
    d = value if isinstance(value, date) else parse_date(value)
    return f"{d.day} {_MONTHS[d.month - 1]}" if d else ""


def long_date(value: object) -> str:
    """'2026-12-15' -> '15 Dec 2026'."""
    d = value if isinstance(value, date) else parse_date(value)
    return f"{d.day} {_MONTHS[d.month - 1]} {d.year}" if d else clean(value)


def plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


def join_words(parts: list[str]) -> str:
    """['a', 'b', 'c'] -> 'a, b and c'."""
    parts = [p for p in parts if p]
    if len(parts) <= 1:
        return "".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def truncate(text: object, max_chars: int) -> str:
    """Collapse whitespace and cut to ``max_chars`` with an ellipsis."""
    s = " ".join(clean(text).split())
    if len(s) <= max_chars:
        return s
    return s[: max(0, max_chars - 1)].rstrip(" ,;:-") + "…"
