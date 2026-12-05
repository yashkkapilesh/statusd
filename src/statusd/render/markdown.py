"""Markdown: paste into a doc, a PR, a Notion page or a GitHub job summary."""

from __future__ import annotations

from statusd import story
from statusd.badge import badge_markdown
from statusd.fmt import md, short_date
from statusd.models import NEWLY_BLOCKED, RAG_WORD, SHIPPED, SLIPPED, STARTED, Diff


def render_markdown(diff: Diff, register: str = "all") -> str:
    out = [f"# {md(story.finding(diff))}", "", md(story.context(diff)), "",
           badge_markdown(diff), ""]
    if register in ("all", "summary"):
        out += ["| Signal | Workstream | Shipped | Started | Blocked | Slipped | Points | Target |",
                "|---|---|--:|--:|--:|--:|--:|---|"]
        for w in diff.workstreams:
            out.append(f"| {RAG_WORD[w.rag]} | {md(w.name)} | {w.changes.get(SHIPPED, 0)} | "
                       f"{w.changes.get(STARTED, 0)} | {w.changes.get(NEWLY_BLOCKED, 0)} | "
                       f"{w.changes.get(SLIPPED, 0)} | {w.points} | {short_date(w.target)} |")
        out.append("")
    regs = diff.registers
    if register in ("all", "exec"):
        out += ["## Exec", ""] + [md(line) + "  " for line in regs.exec] + [""]
    if register in ("all", "eng"):
        out += ["## Engineering", ""]
        for heading, bullets in regs.eng:
            out += [f"### {md(heading)}", ""] + [f"- {md(b)}" for b in bullets] + [""]
    if register in ("all", "cs"):
        out += ["## Sales and CS", ""]
        for heading, bullets in regs.cs:
            out += [f"### {md(heading)}", ""] + [f"- {md(b)}" for b in bullets] + [""]
    if diff.disagreements and register == "all":
        out += ["## Where the tools disagree", ""]
        out += [f"- {md(d.message)}" for d in diff.disagreements] + [""]
    if regs.polished_by:
        out += [f"_Wording polished by {md(regs.polished_by)}; numbers verified._", ""]
    out.append("<sub>Generated locally by [statusd](https://github.com/yashkkapilesh/statusd). "
               "Same exports in, same update out.</sub>")
    return "\n".join(out) + "\n"
