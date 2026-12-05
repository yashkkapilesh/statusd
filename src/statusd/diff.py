"""The diff engine: what changed between two snapshots, deterministically.

Same two snapshots in, same changes, signals and flags out. No model, no network.
"""

from __future__ import annotations

import re

from statusd.config import Config
from statusd.fmt import parse_date, short_date
from statusd.models import (
    ADDED,
    BLOCKED,
    CANCELLED,
    CHANGE_KINDS,
    DESCOPED,
    DONE,
    IN_PROGRESS,
    NEWLY_BLOCKED,
    PRIORITY_RANK,
    REOPENED,
    REPRIORITISED,
    SHIPPED,
    SLIPPED,
    STARTED,
    TODO,
    UNBLOCKED,
    Change,
    Diff,
    Disagreement,
    Item,
    Signal,
    Snapshot,
)

TOOL_NAMES = {"github": "GitHub", "linear": "Linear", "jira": "Jira", "slack": "Slack"}


def linked_prs(snap: Snapshot) -> dict[str, list[Item]]:
    """Tracker item uid -> pull requests that reference its key."""
    by_key = {i.key: i for i in snap.items.values() if i.kind != "pr"}
    out: dict[str, list[Item]] = {}
    for pr in snap.items.values():
        if pr.kind != "pr":
            continue
        for ref in pr.refs:
            target = by_key.get(ref)
            if target:
                out.setdefault(target.uid, []).append(pr)
    for prs in out.values():
        prs.sort(key=lambda p: p.key)
    return out


def _folded(snap: Snapshot) -> set[str]:
    """PRs that implement a tracker item: reported through that item, not on their own."""
    keys = {i.key for i in snap.items.values() if i.kind != "pr"}
    return {i.uid for i in snap.items.values() if i.kind == "pr" and set(i.refs) & keys}


def item_changes(b: Item | None, a: Item | None) -> list[Change]:
    """All changes for one item between the last snapshot (b) and this one (a)."""
    if a is None:
        if b is not None and b.is_open:
            return [Change(DESCOPED, b, b, "no longer in the export")]
        return []
    if b is None:
        out = [Change(ADDED, a, None, "new this week")]
        if a.state == DONE:
            out.append(Change(SHIPPED, a, None, "added and finished this week"))
        elif a.state == IN_PROGRESS:
            out.append(Change(STARTED, a, None, "added and started this week"))
        elif a.state == BLOCKED:
            out.append(Change(NEWLY_BLOCKED, a, None, a.blocker))
        return out
    out = []
    if a.state == DONE and b.state != DONE:
        out.append(Change(SHIPPED, a, b, f"{b.status} → {a.status}"))
    elif b.state == DONE and a.is_open:
        out.append(Change(REOPENED, a, b, f"{b.status} → {a.status}"))
    elif a.state == CANCELLED and b.is_open:
        out.append(Change(DESCOPED, a, b, f"{b.status} → {a.status}"))
    elif a.state == IN_PROGRESS and b.state == TODO:
        out.append(Change(STARTED, a, b, f"{b.status} → {a.status}"))
    if a.state == BLOCKED and b.state != BLOCKED:
        out.append(Change(NEWLY_BLOCKED, a, b, a.blocker))
    elif b.state == BLOCKED and a.state in (TODO, IN_PROGRESS):
        out.append(Change(UNBLOCKED, a, b, f"{b.status} → {a.status}"))
    if a.is_open and b.is_open:
        da, db = parse_date(a.due), parse_date(b.due)
        if da and db and da > db:
            days = (da - db).days
            out.append(Change(SLIPPED, a, b, f"due {short_date(db)} → {short_date(da)} "
                                             f"(+{days} day{'s' if days != 1 else ''})"))
        if a.priority != b.priority:
            up = PRIORITY_RANK.get(a.priority, 4) < PRIORITY_RANK.get(b.priority, 4)
            out.append(Change(REPRIORITISED, a, b,
                              f"{b.priority} → {a.priority} ({'up' if up else 'down'})"))
    return out


def _risk_weight(text: str, cfg: Config) -> tuple[int, list[str]]:
    low = " " + text.lower().replace("’", "'") + " "
    for neg in sorted(cfg.negations, key=len, reverse=True):
        low = low.replace(neg, " ")
    total, terms = 0, []
    for term in sorted(cfg.risk_terms, key=len, reverse=True):
        pattern = re.compile(r"(?<![\w'])" + re.escape(term) + r"(?![\w'])")
        if pattern.search(low):
            total += cfg.risk_terms[term]
            terms.append(term)
            low = pattern.sub(" ", low)
    return total, terms


def _workstream_of_text(text: str, channel: str, snap: Snapshot, cfg: Config) -> str:
    by_key = {i.key.upper(): i for i in snap.items.values()}
    for key in re.findall(r"\b[A-Za-z][A-Za-z0-9]{0,9}-\d{1,6}\b|\b[\w.-]*#\d+\b", text):
        item = by_key.get(key.upper())
        if item:
            return item.workstream
    if channel in cfg.channels:
        return cfg.channels[channel]
    names = sorted({i.workstream for i in snap.items.values()} | set(cfg.workstreams))
    low = text.lower()
    for name in names:
        aliases = [name, *cfg.workstreams.get(name, [])]
        for alias in aliases:
            if len(alias) >= 3 and re.search(r"(?<!\w)" + re.escape(alias.lower()) + r"(?!\w)",
                                             low):
                return name
    return "Unassigned"


def risk_signals(last: Snapshot, this: Snapshot, cfg: Config) -> list[Signal]:
    out: list[Signal] = []
    lo, hi = parse_date(last.as_of), parse_date(this.as_of)
    for m in this.messages:
        d = parse_date(m.date)
        if not d or (lo and d <= lo) or (hi and d > hi):
            continue
        weight, terms = _risk_weight(m.text, cfg)
        if weight < cfg.signal_min_weight:
            continue
        out.append(Signal(workstream=_workstream_of_text(m.text, m.channel, this, cfg),
                          where=f"#{m.channel}", date=m.date, text=m.text, terms=terms,
                          weight=weight))
    risk = set(cfg.risk_labels)
    for uid, a in this.items.items():
        b = last.items.get(uid)
        new = [lab for lab in a.labels if lab.lower() in risk and
               (b is None or lab.lower() not in {x.lower() for x in b.labels})]
        if new and a.is_open:
            out.append(Signal(workstream=a.workstream,
                              where=f"{TOOL_NAMES.get(a.source, a.source)} {a.key}",
                              date=a.updated or this.as_of,
                              text=f"Labelled “{new[0]}”: {a.title}",
                              terms=[new[0].lower()], weight=2))
    out.sort(key=lambda s: (s.workstream, s.date, s.where, s.text))
    return out


def disagreements(this: Snapshot) -> list[Disagreement]:
    out = []
    for uid, prs in sorted(linked_prs(this).items()):
        item = this.items[uid]
        tool = TOOL_NAMES.get(item.source, item.source)
        merged = [p for p in prs if p.state == DONE]
        open_ = [p for p in prs if p.is_open]
        if item.is_open and merged and not open_:
            p = merged[-1]
            when = f" on {short_date(p.merged)}" if p.merged else ""
            out.append(Disagreement(item, p, f"{item.key} is still “{item.status}” in "
                                             f"{tool}, but PR {p.key} merged{when}."))
        elif item.state == DONE and open_ and not merged:
            p = open_[0]
            out.append(Disagreement(item, p, f"{item.key} is “{item.status}” in {tool}, "
                                             f"but PR {p.key} is still {p.status.lower()}."))
    return out


def compute_diff(last: Snapshot, this: Snapshot, cfg: Config) -> Diff:
    """Compare two snapshots. Workstream flags and registers are added by :mod:`statusd.rag`
    and :mod:`statusd.registers` (see :func:`statusd.engine.run`)."""
    diff = Diff(last=last, this=this)
    skip = _folded(this) | _folded(last)
    for uid in sorted(set(last.items) | set(this.items)):
        if uid in skip:
            continue
        diff.changes.extend(item_changes(last.items.get(uid), this.items.get(uid)))
    order = {k: i for i, k in enumerate(CHANGE_KINDS)}
    diff.changes.sort(key=lambda c: (order[c.kind], c.item.workstream,
                                     PRIORITY_RANK.get(c.item.priority, 4), c.item.uid))
    as_of = parse_date(this.as_of)
    for uid, item in sorted(this.items.items()):
        if uid in skip or not item.is_open:
            continue
        due = parse_date(item.due)
        if as_of and due and due < as_of:
            diff.overdue.append(item)
        upd = parse_date(item.updated)
        if (as_of and upd and item.state == IN_PROGRESS
                and (as_of - upd).days > cfg.stale_days):
            diff.stalled.append(item)
    diff.signals = risk_signals(last, this, cfg)
    diff.disagreements = disagreements(this)
    return diff
