"""Terminal output: the finding in bold, one aligned row per workstream, then the registers.

Fits 80 columns. Colour only when asked (``color=True``; the CLI turns it off for pipes and
``NO_COLOR``): the signal word in its lamp colour, the finding in bold, nothing else.
"""

from __future__ import annotations

import textwrap

from statusd import story
from statusd.fmt import truncate
from statusd.models import NEWLY_BLOCKED, RAG_WORD, SHIPPED, SLIPPED, STARTED, Diff

WIDTH = 80
_ANSI = {"red": "1;31", "amber": "1;33", "green": "1;32"}


def _wrap(text: str, width: int, indent: str = "", hang: str = "") -> list[str]:
    return textwrap.wrap(" ".join(text.split()), width, initial_indent=indent,
                         subsequent_indent=hang or indent, break_long_words=True,
                         break_on_hyphens=False) or [indent]


def render_text(diff: Diff, color: bool = False, register: str = "all") -> str:
    def sgr(code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if color else text

    tools = ", ".join(story.tools(diff))
    head = f"statusd  {story.period(diff)}  {tools}"
    lines = [head if len(head) <= WIDTH else truncate(head, WIDTH), ""]
    lines.extend(sgr("1", line) for line in _wrap(story.finding(diff), WIDTH))
    lines.extend(_wrap(story.context(diff), WIDTH))
    lines.append("")
    if register in ("all", "summary"):
        lines.append(f"  {'Signal':<8}{'Workstream':<26}{'Shipped':>8}{'Started':>8}"
                     f"{'Blocked':>8}{'Slipped':>8}{'Points':>8}")
        for w in diff.workstreams:
            word = f"{RAG_WORD[w.rag]:<8}"
            lines.append(
                f"  {sgr(_ANSI[w.rag], word)}{truncate(w.name, 24):<26}"
                f"{w.changes.get(SHIPPED, 0):>8}{w.changes.get(STARTED, 0):>8}"
                f"{w.changes.get(NEWLY_BLOCKED, 0):>8}{w.changes.get(SLIPPED, 0):>8}{w.points:>8}")
        lines.append("")
    regs = diff.registers
    if register in ("all", "exec"):
        lines.append(sgr("1", "Exec") + "  (3 lines)")
        for line in regs.exec:
            lines.extend(_wrap(line, WIDTH, "  "))
        lines.append("")
    if register in ("all", "eng"):
        lines.append(sgr("1", "Engineering"))
        for heading, bullets in regs.eng:
            lines.append("  " + heading)
            for b in bullets:
                lines.extend(_wrap(b, WIDTH, "    - ", "      "))
        lines.append("")
    if register in ("all", "cs"):
        lines.append(sgr("1", "Sales and CS"))
        for heading, bullets in regs.cs:
            lines.append("  " + heading)
            for b in bullets:
                lines.extend(_wrap(b, WIDTH, "    - ", "      "))
        lines.append("")
    for note in diff.notes + diff.this.warnings + diff.last.warnings:
        lines.extend(_wrap("note: " + note, WIDTH))
    if regs.polished_by:
        lines.extend(_wrap(f"Wording polished by {regs.polished_by}; numbers verified against "
                           "the deterministic draft.", WIDTH))
    return "\n".join(lines).rstrip() + "\n"
