"""One update, three audiences: exec (3 lines), engineering (detail), sales/CS (impact).

Every sentence comes from a template filled with facts from the diff, so the registers never
disagree with each other or with the numbers. An optional LLM pass (``--llm``) may polish the
wording afterwards but is rejected if it changes, adds or drops a number.
"""

from __future__ import annotations

import re

from statusd.diff import linked_prs
from statusd.fmt import join_words, plural, short_date, truncate
from statusd.models import (
    ADDED,
    AMBER,
    CHANGE_LABELS,
    DESCOPED,
    GREEN,
    NEWLY_BLOCKED,
    PRIORITY_RANK,
    RAG_WORD,
    RED,
    REOPENED,
    REPRIORITISED,
    SHIPPED,
    SLIPPED,
    STARTED,
    UNBLOCKED,
    Change,
    Diff,
    Item,
    Registers,
    Workstream,
)

_PREFIX = re.compile(
    r"^\s*(?:(?:feat|fix|chore|docs|refactor|perf|test|build|ci|style)(?:\([^)]*\))?!?:\s*"
    r"|\[[^\]]{1,30}\]\s*|[A-Z][A-Z0-9]{1,9}-\d+[:\s-]+)+")
_SUFFIX = re.compile(r"\s*\((?:#\d+|[A-Z][A-Z0-9]{1,9}-\d+)\)\s*$")
ENG_ORDER = (SHIPPED, STARTED, NEWLY_BLOCKED, UNBLOCKED, SLIPPED, REOPENED, ADDED, DESCOPED,
             REPRIORITISED)


def plain_title(item: Item) -> str:
    """A customer-readable title: no conventional-commit prefixes, tags or ticket keys."""
    t = _SUFFIX.sub("", _PREFIX.sub("", item.title)).strip() or item.title
    return t[:1].upper() + t[1:]


def _is_bug(item: Item) -> bool:
    return item.issue_type.lower() == "bug" or any(lab.lower() == "bug" for lab in item.labels)


def _rank(c: Change) -> tuple:
    return (not c.item.customer_facing, _is_bug(c.item), PRIORITY_RANK.get(c.item.priority, 4),
            c.item.uid)


def _ask(w: Workstream) -> str:
    rule = w.reasons[0].rule if w.reasons else ""
    if rule in ("target-missed", "target-at-risk") and w.target:
        return f"decide whether to move the {short_date(w.target)} date or cut scope"
    if rule in ("newly-blocked", "still-blocked"):
        key = w.reasons[0].text.split(" ", 1)[0]
        return f"help unblock {key}"
    if rule == "risk-signal":
        return "review the risk raised in " + w.reasons[0].text.split(",", 1)[0]
    if rule in ("slipped", "overdue"):
        return "confirm the new dates with the owners"
    if rule == "stalled":
        return "check in on the stalled work"
    return "keep an eye on it next week"


def exec_lines(diff: Diff) -> list[str]:
    n = len(diff.workstreams)
    line1 = (f"{RAG_WORD[diff.rag]}: {diff.count(SHIPPED)} shipped, {diff.count(STARTED)} "
             f"started, {diff.count(NEWLY_BLOCKED)} newly blocked and {diff.count(SLIPPED)} "
             f"slipped across {plural(n, 'workstream')}.")
    shipped = sorted(diff.of(SHIPPED), key=_rank)
    if shipped:
        top = [f"{plain_title(c.item)} ({c.item.workstream})" for c in shipped[:2]]
        more = len(shipped) - len(top)
        line2 = "Shipped: " + join_words(top) + (f", plus {more} more." if more else ".")
    else:
        line2 = (f"Nothing shipped this week; {plural(diff.count(STARTED), 'item')} started.")
    worst = next((w for w in diff.workstreams if w.rag != GREEN), None)
    if worst is None:
        line3 = "Risk: none flagged; every workstream is green."
    else:
        clauses: list[str] = []
        for r in worst.reasons:
            if r.short not in clauses:
                clauses.append(r.short)
            if len(clauses) == 2:
                break
        why = join_words(clauses) or "see the engineering update"
        line3 = (f"Risk: {worst.name} is {RAG_WORD[worst.rag].lower()}: {why}. "
                 f"Ask: {_ask(worst)}.")
    return [line1, line2, line3]


def _item_line(c: Change, prs: dict[str, list[Item]]) -> str:
    it = c.item
    text = f"{it.key} {it.title}"
    via = [p.key for p in prs.get(it.uid, []) if p.state == "done"]
    if c.kind == SHIPPED and via:
        text += f" (PR {', '.join(via)})"
    if c.kind in (NEWLY_BLOCKED,) and c.detail:
        text += f": {c.detail}"
    elif c.kind in (SLIPPED, REPRIORITISED):
        text += f", {c.detail}"
    elif c.kind == DESCOPED:
        text += f" ({c.detail})"
    return text


def eng_sections(diff: Diff) -> list[tuple[str, list[str]]]:
    prs = linked_prs(diff.this)
    folded = {p.uid for ps in prs.values() for p in ps}
    out = []
    for w in diff.workstreams:
        bullets: list[str] = []
        for kind in ENG_ORDER:
            for c in (c for c in diff.of(kind) if c.item.workstream == w.name):
                if kind == ADDED and any(
                        x.item.uid == c.item.uid and x.kind != ADDED for x in diff.changes):
                    continue  # reported under shipped / started / blocked already
                bullets.append(f"{CHANGE_LABELS[kind]}: {_item_line(c, prs)}")
        for it in sorted(diff.this.items.values(), key=lambda i: i.uid):
            b = diff.last.items.get(it.uid)
            if (it.workstream == w.name and it.state == "blocked" and b is not None
                    and b.state == "blocked" and it.uid not in folded):
                why = f": {it.blocker}" if it.blocker else ""
                bullets.append(f"Still blocked: {it.key} {it.title}{why}")
        for it in diff.overdue:
            if it.workstream == w.name:
                bullets.append(f"Overdue: {it.key} {it.title}, was due {short_date(it.due)}")
        for it in diff.stalled:
            if it.workstream == w.name:
                bullets.append(f"Stalled: {it.key} {it.title}, no update since "
                               f"{short_date(it.updated)}")
        for d in diff.disagreements:
            if d.item.workstream == w.name:
                bullets.append(f"Tools disagree: {d.message}")
        for s in diff.signals:
            if s.workstream == w.name:
                bullets.append(f"Raised in {s.where}, {short_date(s.date)}: "
                               f"“{truncate(s.text, 160)}”")
        if w.forecast and w.target:
            bullets.append(f"Forecast: about {short_date(w.forecast)} at this week's pace "
                           f"(target {short_date(w.target)})")
        if w.reasons:
            pts: dict[str, int] = {}
            for r in w.reasons:
                pts[r.rule] = pts.get(r.rule, 0) + r.points
            parts = [f"{rule.replace('-', ' ')} +{n}" for rule, n in pts.items()]
            bullets.append(f"Flag: {RAG_WORD[w.rag]}, {plural(w.points, 'point')} "
                           f"({', '.join(parts)})")
        if not bullets:
            bullets.append(f"No change this week; {plural(w.open, 'item')} open")
        out.append((f"{w.name}: {RAG_WORD[w.rag].lower()}", bullets))
    return out


def cs_sections(diff: Diff) -> list[tuple[str, list[str]]]:
    out: list[tuple[str, list[str]]] = []
    shipped = [c for c in sorted(diff.of(SHIPPED), key=_rank) if c.item.customer_facing]
    if shipped:
        out.append(("Now available", [
            (f"Fix for \u201c{plain_title(c.item)}\u201d" if _is_bug(c.item)
             else plain_title(c.item)) + f" ({c.item.workstream})" for c in shipped]))
    later = []
    for c in diff.of(SLIPPED):
        if c.item.customer_facing:
            later.append(f"{plain_title(c.item)}: now expected {short_date(c.item.due)} "
                         f"(was {short_date(c.before.due if c.before else '')})")
    for w in diff.workstreams:
        rules = {r.rule for r in w.reasons}
        if w.rag in (RED, AMBER) and rules & {"target-missed", "target-at-risk"} and w.target:
            later.append(f"{w.name}: the {short_date(w.target)} date is at risk; hold off "
                         "on committing dates to customers until next week's update")
    for c in diff.of(DESCOPED):
        if c.item.customer_facing:
            later.append(f"{plain_title(c.item)}: taken out of the current plan")
    if later:
        out.append(("Later than planned", later))
    working = []
    for kind, word in ((STARTED, "in progress"), (NEWLY_BLOCKED, "delayed by a dependency"),
                       (UNBLOCKED, "moving again")):
        for c in sorted(diff.of(kind), key=_rank):
            if c.item.customer_facing:
                title = (f"Fix for \u201c{plain_title(c.item)}\u201d" if _is_bug(c.item)
                         else plain_title(c.item))
                working.append(f"{title} ({word})")
    if working:
        out.append(("Being worked on", working))
    internal = sum(1 for c in diff.changes
                   if c.kind in (SHIPPED, STARTED, NEWLY_BLOCKED, SLIPPED)
                   and not c.item.customer_facing)
    if not out:
        out.append(("Nothing customer-facing changed",
                    ["No customer-facing work shipped, started or moved this week."]))
    if internal:
        out.append(("Not listed", [f"{plural(internal, 'internal change')} (infrastructure, "
                                   "refactors, tooling) with no customer impact."]))
    return out


def build_registers(diff: Diff) -> Registers:
    return Registers(exec=exec_lines(diff), eng=eng_sections(diff), cs=cs_sections(diff))
