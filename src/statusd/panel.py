"""The signal box panel: one track per workstream, sections by state, a lamp at the end.

Shared by the HTML report (as HTML/CSS, so it reflows on phones) and the SVG share card.
"""

from __future__ import annotations

from dataclasses import dataclass

from statusd.fmt import join_words, plural
from statusd.models import (
    BLOCKED,
    DONE,
    IN_PROGRESS,
    NEWLY_BLOCKED,
    SHIPPED,
    SLIPPED,
    STARTED,
    TODO,
    Diff,
    Workstream,
)

# Track sections, left to right: where the route has been, where it is, what lies ahead.
SECTIONS = ("done", "shipped", "progress", "blocked", "todo")
SECTION_LABEL = {"done": "Done before", "shipped": "Shipped this week", "progress": "In progress",
                 "blocked": "Blocked", "todo": "To do"}


@dataclass
class Track:
    ws: Workstream
    sections: list[tuple[str, int]]  # (section, items)
    summary: str  # "1 shipped, 1 started, 1 newly blocked"
    why: str  # the top reasons in a clause, or a calm line for green

    @property
    def items(self) -> int:
        return sum(n for _, n in self.sections)


def sections(w: Workstream) -> list[tuple[str, int]]:
    shipped = min(w.changes.get(SHIPPED, 0), w.counts.get(DONE, 0))
    out = [("done", w.counts.get(DONE, 0) - shipped), ("shipped", shipped),
           ("progress", w.counts.get(IN_PROGRESS, 0)), ("blocked", w.counts.get(BLOCKED, 0)),
           ("todo", w.counts.get(TODO, 0))]
    return [(k, n) for k, n in out if n > 0]


def summary(w: Workstream) -> str:
    parts = []
    for kind, word in ((SHIPPED, "shipped"), (STARTED, "started"),
                       (NEWLY_BLOCKED, "newly blocked"), (SLIPPED, "slipped")):
        n = w.changes.get(kind, 0)
        if n:
            parts.append(f"{n} {word}")
    if not parts:
        return f"No movement, {plural(w.open, 'item')} open"
    return ", ".join(parts)


def why(w: Workstream) -> str:
    clauses: list[str] = []
    for r in w.reasons:
        if r.short not in clauses:
            clauses.append(r.short)
        if len(clauses) == 2:
            break
    if clauses:
        text = join_words(clauses)
        return text[:1].upper() + text[1:]
    if w.open == 0:
        return "All work in this stream is finished"
    return "On track: nothing blocked, slipped or flagged"


def tracks(diff: Diff) -> list[Track]:
    return [Track(w, sections(w), summary(w), why(w)) for w in diff.workstreams]
