"""The words every surface shares: the finding (used as the title), one sentence of
context, and the key figures. Pure functions of the diff."""

from __future__ import annotations

from statusd.diff import TOOL_NAMES
from statusd.fmt import join_words, long_date, plural, short_date
from statusd.models import (
    AMBER,
    GREEN,
    NEWLY_BLOCKED,
    RAG_WORD,
    RED,
    SHIPPED,
    SLIPPED,
    STARTED,
    Diff,
)


def new_risks(diff: Diff) -> int:
    return len(diff.signals)


def figures(diff: Diff) -> list[tuple[str, str]]:
    """(value, label) pairs shown large under the finding."""
    return [
        (str(diff.count(SHIPPED)), "shipped"),
        (str(diff.count(STARTED)), "started"),
        (str(diff.count(NEWLY_BLOCKED)), "newly blocked"),
        (str(diff.count(SLIPPED)), "slipped"),
        (str(new_risks(diff)), "new risks"),
    ]


def _shipped_tail(diff: Diff) -> str:
    n = diff.count(SHIPPED)
    if n == 0:
        return "nothing shipped this week"
    return f"{plural(n, 'item')} shipped this week"


def finding(diff: Diff) -> str:
    """The headline: the workstream that needs attention, then what shipped."""
    ws = diff.workstreams
    if not ws:
        return "No work items found in either snapshot"
    reds = [w.name for w in ws if w.rag == RED]
    ambers = [w.name for w in ws if w.rag == AMBER]
    tail = _shipped_tail(diff)
    if len(reds) == 1:
        return f"{reds[0]} is red; {tail}"
    if reds:
        return f"{len(reds)} workstreams are red; {tail}"
    if len(ambers) == 1:
        return f"{ambers[0]} is amber; {tail}"
    if ambers:
        return f"{len(ambers)} workstreams are amber; {tail}"
    return f"All {plural(len(ws), 'workstream')} green; {tail}"


def tools(diff: Diff) -> list[str]:
    names = []
    for line in diff.last.sources + diff.this.sources:
        tool = TOOL_NAMES.get(line.split(":", 1)[0], "")
        if tool and tool not in names:
            names.append(tool)
    order = ["Linear", "Jira", "GitHub", "Slack"]
    return sorted(names, key=lambda t: order.index(t) if t in order else 9)


def period(diff: Diff) -> str:
    a, b = diff.last.as_of, diff.this.as_of
    if a and b and a[:4] == b[:4]:
        return f"{short_date(a)} to {long_date(b)}"
    return f"{long_date(a)} to {long_date(b)}"


def context(diff: Diff) -> str:
    """One plain sentence under the finding."""
    if not diff.workstreams:
        return "statusd found no tickets, issues or pull requests to compare."
    srcs = join_words(tools(diff)) or "your exports"
    parts = [plural(diff.count(SHIPPED), "item") + " shipped",
             f"{diff.count(STARTED)} started", f"{diff.count(NEWLY_BLOCKED)} newly blocked",
             f"{diff.count(SLIPPED)} slipped", plural(new_risks(diff), "new risk")]
    flag = RAG_WORD[diff.rag].lower()
    n = len(diff.workstreams)
    return (f"Across {plural(n, 'workstream')} in {srcs}, {period(diff)}: "
            f"{join_words(parts)}. Overall signal: {flag}.")


def overall_word(diff: Diff) -> str:
    return RAG_WORD.get(diff.rag, RAG_WORD[GREEN])


def finding_parts(diff: Diff) -> tuple[str, str]:
    """The finding split at the semicolon: ('Enterprise SSO is red', '9 items shipped ...')."""
    text = finding(diff)
    head, _, tail = text.partition("; ")
    return head, tail[:1].upper() + tail[1:] if tail else ""
