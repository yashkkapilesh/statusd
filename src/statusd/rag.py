"""Red / amber / green per workstream, from risk points with a reason for every point.

The rubric is a table (:data:`RULES`) so the README, the HTML report and the tests all read
the same numbers. A workstream is red at ``red_at`` points (default 5), amber at
``amber_at`` (default 2), otherwise green. The overall flag is the worst workstream.
"""

from __future__ import annotations

import math
from datetime import timedelta

from statusd.config import Config
from statusd.diff import linked_prs
from statusd.fmt import parse_date, plural, short_date, truncate
from statusd.models import (
    AMBER,
    BLOCKED,
    GREEN,
    NEWLY_BLOCKED,
    RAG_ORDER,
    RED,
    REOPENED,
    SHIPPED,
    STARTED,
    STATES,
    Diff,
    Reason,
    Workstream,
)

# rule id, points, what it means (shown in the report's rubric table)
RULES: tuple[tuple[str, str, str], ...] = (
    ("target-missed", "+4", "the workstream's target date has passed with items still open"),
    ("target-at-risk", "+3", "at this week's pace the open items finish after the target date"),
    ("newly-blocked", "+2", "an item became blocked (+1 more if it is high or urgent priority)"),
    ("still-blocked", "+1", "an item was blocked last week and still is"),
    ("slipped", "+1", "an item's due date moved later"),
    ("overdue", "+1", "an open item is past its due date"),
    ("risk-signal", "+1", "a risk raised in Slack or a new risk label (at most +3)"),
    ("stalled", "+1", "in progress with no update for 7+ days (at most +2)"),
    ("reopened", "+1", "shipped work was reopened"),
    ("scope-growth", "+1", "new items exceed 30% of last week's open items"),
    ("no-progress", "+1", "items are open but nothing shipped or started"),
)


def _rag(points: int, cfg: Config) -> str:
    if points >= cfg.red_at:
        return RED
    if points >= cfg.amber_at:
        return AMBER
    return GREEN


def _label(key: str, title: str, n: int = 48) -> str:
    return f"{key} {truncate(title, n)}"


def score_workstreams(diff: Diff, cfg: Config) -> None:
    this, last = diff.this, diff.last
    prs = linked_prs(this)
    folded = {p.uid for ps in prs.values() for p in ps}
    names: set[str] = {i.workstream for u, i in this.items.items() if u not in folded}
    names |= {s.workstream for s in diff.signals}
    names |= {c.item.workstream for c in diff.changes}
    ws_map = {n: Workstream(name=n, counts={s: 0 for s in STATES}) for n in names}
    for uid, item in this.items.items():
        if uid in folded:
            continue
        w = ws_map[item.workstream]
        w.counts[item.state] += 1
        tool = item.source
        if tool not in w.sources:
            w.sources.append(tool)
    for c in diff.changes:
        w = ws_map[c.item.workstream]
        w.changes[c.kind] = w.changes.get(c.kind, 0) + 1

    def add(ws: str, pts: int, rule: str, text: str, short: str = "") -> None:
        ws_map[ws].reasons.append(Reason(pts, text, rule, short or text))

    for c in diff.changes:
        ws, it = c.item.workstream, c.item
        if c.kind == NEWLY_BLOCKED:
            extra = 1 if it.priority in ("urgent", "high") else 0
            why = f": {c.detail}" if c.detail else ""
            add(ws, 2 + extra, "newly-blocked", f"{_label(it.key, it.title)} is newly blocked{why}",
                f"{it.key} is newly blocked")
        elif c.kind == "slipped":
            add(ws, 1, "slipped", f"{_label(it.key, it.title)}: {c.detail}",
                f"{it.key} slipped ({c.detail})")
        elif c.kind == REOPENED:
            add(ws, 1, "reopened", f"{_label(it.key, it.title)} was reopened",
                f"{it.key} was reopened")
    for uid, it in sorted(this.items.items()):
        b = last.items.get(uid)
        if uid not in folded and it.state == BLOCKED and b is not None and b.state == BLOCKED:
            why = f": {it.blocker}" if it.blocker else ""
            add(it.workstream, 1, "still-blocked",
                f"{_label(it.key, it.title)} is still blocked{why}", f"{it.key} is still blocked")
    for it in diff.overdue:
        add(it.workstream, 1, "overdue",
            f"{_label(it.key, it.title)} was due {short_date(it.due)} and is still open",
            f"{it.key} is overdue")
    stalled_n: dict[str, int] = {}
    for it in diff.stalled:
        stalled_n[it.workstream] = stalled_n.get(it.workstream, 0) + 1
        if stalled_n[it.workstream] <= 2:
            add(it.workstream, 1, "stalled",
                f"{_label(it.key, it.title)} has had no update since {short_date(it.updated)}",
                f"{it.key} has stalled")
    sig_n: dict[str, int] = {}
    for s in diff.signals:
        sig_n[s.workstream] = sig_n.get(s.workstream, 0) + 1
        if sig_n[s.workstream] <= 3:
            add(s.workstream, 1, "risk-signal",
                f"{s.where}, {short_date(s.date)}: “{truncate(s.text, 90)}”",
                f"a risk was raised in {s.where}")

    as_of = parse_date(this.as_of)
    weeks = max(diff.days, 1) / 7
    for name, w in ws_map.items():
        last_open = sum(1 for u, i in last.items.items()
                        if i.workstream == name and i.is_open and u not in folded)
        added = w.changes.get("added", 0)
        if last_open and added / last_open > cfg.scope_growth and added >= 2:
            add(name, 1, "scope-growth",
                f"{plural(added, 'new item')} against {last_open} open last week",
                f"scope grew by {plural(added, 'item')}")
        shipped = w.changes.get(SHIPPED, 0)
        if w.open and not shipped and not w.changes.get(STARTED, 0):
            add(name, 1, "no-progress", f"{plural(w.open, 'item')} open, nothing shipped "
                                        "or started this week",
                "nothing moved")
        target = cfg.targets.get(name) or _milestone_due(diff, name)
        w.target = target
        tdate = parse_date(target)
        if not (tdate and as_of and w.open):
            continue
        pace = shipped / weeks
        if tdate < as_of:
            add(name, 4, "target-missed",
                f"Target {short_date(tdate)} has passed with {plural(w.open, 'item')} open",
                f"the {short_date(tdate)} target has passed")
            continue
        if pace > 0:
            finish = as_of + timedelta(days=math.ceil(w.open / pace * 7))
            w.forecast = finish.isoformat()
            if finish > tdate:
                add(name, 3, "target-at-risk",
                    f"At this week's pace ({_pace(pace)}), {plural(w.open, 'open item')} "
                    f"finish around {short_date(finish)}, after the {short_date(tdate)} target",
                    f"the {short_date(tdate)} target is at risk (forecast {short_date(finish)})")
        elif (tdate - as_of).days <= 28:
            add(name, 3, "target-at-risk",
                f"Nothing shipped this week; {plural(w.open, 'item')} open and the "
                f"{short_date(tdate)} target is {plural((tdate - as_of).days, 'day')} away",
                f"the {short_date(tdate)} target is at risk")

    for w in ws_map.values():
        w.reasons.sort(key=lambda r: (-r.points, r.rule, r.text))
        w.points = sum(r.points for r in w.reasons)
        w.rag = _rag(w.points, cfg)
    diff.workstreams = sorted(
        (w for w in ws_map.values() if w.total or w.reasons),
        key=lambda w: (RAG_ORDER[w.rag], -w.points, w.name == "Unassigned", w.name.lower()))
    diff.rag = min((w.rag for w in diff.workstreams), key=RAG_ORDER.get, default=GREEN)


def _pace(pace: float) -> str:
    n = round(pace, 1)
    txt = f"{n:g}"
    return f"{txt} item a week" if txt == "1" else f"{txt} items a week"


def _milestone_due(diff: Diff, name: str) -> str:
    dues = sorted({i.due for i in diff.this.items.values()
                   if i.workstream == name and i.source == "github" and i.due})
    return dues[-1] if dues else ""
