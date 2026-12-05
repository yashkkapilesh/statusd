"""Self-contained HTML report (no JavaScript, strict CSP, embedded fonts).

Layout: a slate signal-box field holding the finding, the key figures, the panel of
workstream tracks with their signal lamps and the three printed slips (exec, engineering,
sales/CS). Details follow on white: what changed, why each signal is set, where the tools
disagree, risks raised in Slack, the full engineering update and the rubric.
"""

from __future__ import annotations

from statusd import __version__, story
from statusd import theme as T
from statusd.badge import badge_markdown
from statusd.diff import TOOL_NAMES
from statusd.fmt import esc, plural, short_date, truncate
from statusd.models import (
    ADDED,
    CHANGE_LABELS,
    DESCOPED,
    NEWLY_BLOCKED,
    RAG_WORD,
    REOPENED,
    REPRIORITISED,
    SHIPPED,
    SLIPPED,
    STARTED,
    UNBLOCKED,
    Change,
    Diff,
)
from statusd.panel import SECTION_LABEL, SECTIONS, Track, tracks
from statusd.rag import RULES

from .presentation import enhance_report

CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:"
MAX_SEGMENTS = 40  # above this a track draws one section per state instead of one per item
GROUPS = (
    ("Shipped", (SHIPPED,)),
    ("Started", (STARTED,)),
    ("Blocked and unblocked", (NEWLY_BLOCKED, UNBLOCKED)),
    ("Slipped", (SLIPPED,)),
    ("Scope: added, descoped, reopened, reprioritised", (ADDED, DESCOPED, REOPENED, REPRIORITISED)),
)
SLIP_FOR = {
    "exec": ("Exec", "For leadership. Three lines."),
    "eng": ("Engineering", "For the team. What moved, per workstream."),
    "cs": ("Sales and CS", "For customer-facing teams. Impact only."),
}

LIGHT = {
    "paper": T.PAPER, "ink": T.INK, "ink-2": T.INK_2, "rule": T.RULE, "panel": "#F7F8FA",
    "field": T.SLATE, "field-2": T.ON_SLATE_2, "field-rule": T.SLATE_LINE, "housing": T.LAMP_OFF,
    "slip": "#FFFFFF", "slip-ink": T.INK, "slip-ink-2": T.INK_2, "slip-rule": "#D9DEE5",
    "red": T.LAMP["red"], "amber": T.LAMP["amber"], "green": T.LAMP["green"],
    "red-ink": T.LAMP_INK["red"], "amber-ink": T.LAMP_INK["amber"],
    "green-ink": T.LAMP_INK["green"], "focus": T.INK,
}
DARK = {
    "paper": "#121212", "ink": "#F2F2F2", "ink-2": "#B8B8B8", "rule": "#2E2E2E", "panel": "#1A1A1A",
    "field": T.SLATE_DEEP, "field-2": "#C3CDDA", "field-rule": "#3A4A61", "housing": "#060B16",
    "slip": "#EEF1F5", "slip-ink": T.INK, "slip-ink-2": "#4A4F57", "slip-rule": "#CDD3DB",
    "red-ink": "#FF8A7E", "amber-ink": "#FFC65C", "green-ink": "#5FE39B", "focus": "#F2F2F2",
}


def _vars(tokens: dict[str, str]) -> str:
    return ";".join(f"--{k}:{v}" for k, v in tokens.items())


def _css() -> str:
    dark = _vars(DARK)
    return T.font_face_css(mono=True) + f"""
:root{{{_vars(LIGHT)};color-scheme:light}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{dark};color-scheme:dark}}}}
:root[data-theme=dark]{{{dark};color-scheme:dark}}
*,*::before,*::after{{box-sizing:border-box}}
html{{-webkit-text-size-adjust:100%;text-size-adjust:100%}}
body{{margin:0;background:var(--paper);color:var(--ink);font:400 16px/1.55 {T.SANS};
-webkit-font-smoothing:antialiased}}
a{{color:inherit;text-underline-offset:3px;text-decoration-thickness:1px}}
a:focus-visible{{outline:2px solid var(--focus);outline-offset:2px}}
.mono,code,pre{{font-family:{T.MONO};font-size:13px}}
.wrap{{width:min(1120px,100% - 2*max(5vw,16px));margin-inline:auto}}
.skip{{position:absolute;left:-9999px}}.skip:focus{{left:16px;top:16px;background:var(--paper);padding:8px 12px;z-index:9}}
h1,h2,h3,h4{{margin:0}}
h2{{font-size:24px;line-height:1.25;font-weight:700;letter-spacing:-.01em}}
h3{{font-size:16px;line-height:1.4;font-weight:700}}
p{{margin:0}}
.small{{font-size:13px;line-height:1.5;color:var(--ink-2)}}
.num{{font-variant-numeric:tabular-nums}}

/* The signal box: finding, figures, panel and slips on one slate field. */
.box{{background:var(--field);color:#fff;padding:56px 0 72px}}
.meta{{font-size:13px;color:var(--field-2);overflow-wrap:anywhere}}
h1{{font-size:52px;line-height:1.05;letter-spacing:-.02em;font-weight:800;margin:12px 0 16px;max-width:22ch;text-wrap:balance}}
h1 .sub{{display:block;color:var(--field-2);font-weight:700}}
.context{{max-width:66ch;color:#fff}}
.lede{{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:32px 64px;align-items:start}}
.master{{display:flex;flex-direction:column;align-items:center;gap:12px;margin-top:8px}}
.master .signal{{gap:12px;padding:12px;border-radius:40px}}
.master .lamp{{width:48px;height:48px}}
.master .lamp.on.l-red{{box-shadow:0 0 36px 6px rgba(255,77,61,.5)}}
.master .lamp.on.l-amber{{box-shadow:0 0 36px 6px rgba(255,176,32,.45)}}
.master .lamp.on.l-green{{box-shadow:0 0 36px 6px rgba(43,214,123,.4)}}
.master p{{font-size:13px;color:var(--field-2);text-align:center}}
.master p b{{display:block;font-size:20px;line-height:1.2;color:#fff;font-weight:800}}
.figures{{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));margin:32px 0 0;padding:0}}
.figures div{{display:flex;flex-direction:column-reverse;justify-content:flex-end;padding:12px 24px 0 0;margin-right:24px;border-top:1px solid var(--field-rule);min-width:0}}
.figures dd{{margin:0;font-size:52px;line-height:1;font-weight:800;letter-spacing:-.02em;font-variant-numeric:tabular-nums}}
.figures dt{{font-size:13px;color:var(--field-2);margin-top:8px}}

.panelhead{{display:flex;flex-wrap:wrap;gap:12px 32px;align-items:baseline;justify-content:space-between;margin-top:56px;padding-bottom:12px;border-bottom:1px solid var(--field-rule)}}
.panelhead h2{{color:#fff}}
.legend{{display:flex;flex-wrap:wrap;gap:8px 20px;list-style:none;margin:0;padding:0;font-size:13px;color:var(--field-2)}}
.legend li{{display:flex;align-items:center;gap:8px}}
.legend .seg{{width:22px;flex:0 0 22px}}
.legend .s-todo{{background:linear-gradient(#64748B,#64748B) center/100% 2px no-repeat}}
.legend .s-todo::after{{left:10px}}
.tracks{{list-style:none;margin:0;padding:0}}
.track{{display:grid;grid-template-columns:minmax(0,1fr) 40px 96px;grid-template-areas:"head sig flag" "line sig flag" "why sig flag";column-gap:24px;row-gap:8px;align-items:center;padding:20px 0;border-bottom:1px solid var(--field-rule)}}
.tk-head{{grid-area:head;display:flex;flex-wrap:wrap;gap:4px 16px;align-items:baseline;min-width:0}}
.tk-head h3{{font-size:20px;line-height:1.2;color:#fff}}
.tk-sum{{font-size:13px;color:var(--field-2)}}
.tk-line{{grid-area:line;position:relative;display:flex;gap:4px;height:14px;align-items:center;min-width:0}}
.tk-line::before{{content:"";position:absolute;left:0;right:0;top:6px;height:2px;background:#64748B}}
.seg{{position:relative;flex:1 1 0;min-width:2px;height:14px}}
.s-done{{background:rgba(255,255,255,.42)}}
.s-shipped{{background:#fff}}
.s-progress{{background:var(--field);box-shadow:inset 0 0 0 2px #fff}}
.s-blocked{{background:var(--red)}}
.s-todo{{background:transparent}}
.s-todo::after{{content:"";position:absolute;left:0;right:0;top:4px;height:6px;border-left:2px solid #64748B}}
.tk-why{{grid-area:why;font-size:13px;color:var(--field-2);min-width:0}}
.signal{{grid-area:sig;justify-self:center;display:flex;flex-direction:column;gap:5px;padding:6px;background:var(--housing);border-radius:20px;position:relative}}
.lamp{{width:20px;height:20px;border-radius:50%;background:#1C2638;box-shadow:inset 0 0 0 1px #2A3650}}
.lamp.on.l-red{{background:var(--red);box-shadow:0 0 14px 2px rgba(255,77,61,.55)}}
.lamp.on.l-amber{{background:var(--amber);box-shadow:0 0 14px 2px rgba(255,176,32,.5)}}
.lamp.on.l-green{{background:var(--green);box-shadow:0 0 14px 2px rgba(43,214,123,.45)}}
.tk-flag{{grid-area:flag;display:flex;flex-direction:column}}
.tk-flag b{{font-size:20px;line-height:1.2;font-weight:800;color:#fff}}
.tk-flag span{{font-size:13px;color:var(--field-2)}}

/* Three printed slips: same update, three audiences. */
.slipshead{{margin-top:64px;display:flex;flex-wrap:wrap;gap:4px 24px;align-items:baseline}}
.slipshead h2{{color:#fff}}
.slipshead p{{font-size:13px;color:var(--field-2)}}
.slips{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.3fr) minmax(0,1fr);gap:24px;margin-top:24px;align-items:start}}
.slip{{position:relative;align-self:start;background:var(--slip);color:var(--slip-ink);padding:24px 24px 0;min-width:0}}
.slip header{{padding-bottom:12px;border-bottom:2px solid var(--slip-ink)}}
.slip header h3{{font-size:24px;line-height:1.2;letter-spacing:-.01em}}
.slip header p{{font-size:13px;color:var(--slip-ink-2);margin-top:2px}}
.slip ol,.slip ul{{margin:0;padding:0;list-style:none}}
.slip .lines li{{padding:12px 0;border-bottom:1px solid var(--slip-rule)}}
.slip .lines li:first-child{{font-weight:700}}
.slip .lines li:last-child{{border-bottom:0}}
.slip h4{{font-size:16px;line-height:1.35;margin-top:16px;display:flex;justify-content:space-between;gap:12px;align-items:baseline}}
.slip h4 small{{font-size:13px;font-weight:700;white-space:nowrap}}
.slip .bul li{{font-size:13px;line-height:1.5;padding:4px 0 4px 14px;position:relative;overflow-wrap:anywhere}}
.slip .bul li::before{{content:"";position:absolute;left:0;top:12px;width:6px;height:1px;background:var(--slip-ink)}}
.slip .bul .more{{color:var(--slip-ink-2);padding-left:0}}.slip .bul .more::before{{display:none}}
.slip .k{{font-family:{T.MONO};font-size:12.5px}}
.r-red{{color:var(--red-ink)}}.r-amber{{color:var(--amber-ink)}}.r-green{{color:var(--green-ink)}}
.slip .r-red{{color:{T.LAMP_INK["red"]}}}.slip .r-amber{{color:{T.LAMP_INK["amber"]}}}.slip .r-green{{color:{T.LAMP_INK["green"]}}}
.stub{{position:relative;margin:24px -24px 0;border-top:2px dashed var(--slip-rule);display:flex;justify-content:space-between;gap:12px;padding:12px 24px 14px;font-size:13px;color:var(--slip-ink-2)}}
.stub::before,.stub::after{{content:"";position:absolute;width:18px;height:18px;border-radius:50%;background:var(--field);top:-10px}}
.stub::before{{left:-9px}}.stub::after{{right:-9px}}
.stub b{{color:var(--slip-ink);font-weight:700}}

/* Details on white. */
main section{{padding:64px 0 0}}
.lead{{max-width:70ch;margin-top:8px;color:var(--ink-2)}}
.group{{margin-top:32px}}
.group h3 span{{font-weight:400;color:var(--ink-2)}}
.scroll{{overflow-x:auto;margin-top:12px}}
table{{border-collapse:collapse;width:100%;font-size:13px;line-height:1.45}}
th{{text-align:left;font-weight:400;color:var(--ink-2);padding:8px 16px 8px 0;border-bottom:1px solid var(--ink);white-space:nowrap}}
td{{padding:10px 16px 10px 0;border-bottom:1px solid var(--rule);vertical-align:top}}
td.r,th.r{{text-align:right;font-variant-numeric:tabular-nums}}
td .mono{{white-space:nowrap}}
td.t{{min-width:0}}
.tc,.tr{{table-layout:fixed;min-width:760px}}
.tc col.c1{{width:120px}}.tc col.c3{{width:170px}}.tc col.c4{{width:72px}}.tc col.c5{{width:112px}}.tc col.c6{{width:220px}}
.tr col.c1{{width:72px}}.tr col.c3{{width:150px}}
.tc td,.tr td{{overflow-wrap:anywhere}}
.ws{{margin-top:32px}}
.ws h3{{display:flex;gap:12px;align-items:baseline;flex-wrap:wrap}}
.ws h3 small{{font-size:13px;font-weight:400;color:var(--ink-2)}}
.dot{{display:inline-block;width:12px;height:12px;border-radius:50%;flex:0 0 12px;align-self:center}}
.d-red{{background:var(--red)}}.d-amber{{background:var(--amber)}}.d-green{{background:var(--green)}}
.list{{list-style:none;margin:12px 0 0;padding:0;max-width:80ch}}
.list li{{padding:12px 0;border-top:1px solid var(--rule)}}
.list li:last-child{{border-bottom:1px solid var(--rule)}}
.list q{{quotes:"\\201C" "\\201D"}}
.engfull{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:8px 48px;margin-top:8px}}
.engfull ul{{margin:8px 0 0;padding-left:18px;font-size:13px}}
.engfull li{{margin:4px 0;overflow-wrap:anywhere}}
pre{{overflow-x:auto;background:var(--panel);border:1px solid var(--rule);padding:12px 16px;line-height:1.5;margin:12px 0 0}}
.note{{margin-top:12px;max-width:70ch}}
footer{{margin-top:80px;padding:24px 0 40px;border-top:1px solid var(--rule)}}
.lockup{{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;color:var(--ink-2)}}
.lockup b{{color:var(--ink);font-weight:700}}
.privacy{{margin-top:8px}}

@media (min-width:861px){{.slips>.slip:first-child{{position:sticky;top:24px}}}}
@media (max-width:860px){{
 h1{{font-size:44px}}
 .slips{{grid-template-columns:minmax(0,1fr)}}
}}
@media (max-width:560px){{
 .box{{padding-top:40px}}
 h1{{font-size:36px}}
 .figures{{grid-template-columns:repeat(3,minmax(0,1fr));row-gap:16px}}
 .figures dd{{font-size:40px}}
 .figures div{{margin-right:16px;padding-right:0}}
 .track{{grid-template-columns:minmax(0,1fr) 32px;grid-template-areas:"head sig" "line sig" "why sig" "flag flag";column-gap:16px}}
 .tk-flag{{flex-direction:row;gap:8px;align-items:baseline}}
 .tk-flag b{{font-size:16px}}
 .lamp{{width:16px;height:16px}}
 .slip{{padding:20px 20px 0}}
 .lede{{grid-template-columns:minmax(0,1fr) auto;gap:16px}}
 .master .signal{{gap:6px;padding:6px}}.master .lamp{{width:20px;height:20px}}
 .master p{{display:none}}
}}
@media (prefers-reduced-motion:reduce){{*{{transition:none!important;animation:none!important}}}}
"""


def _figures(diff: Diff) -> str:
    return "".join(f"<div><dt>{esc(label)}</dt><dd>{esc(value)}</dd></div>"
                   for value, label in story.figures(diff))


def _segments(t: Track) -> str:
    if t.items <= MAX_SEGMENTS:
        return "".join(f'<span class="seg s-{kind}"></span>' * n for kind, n in t.sections)
    return "".join(f'<span class="seg s-{kind}" style="flex:{n} {n} 0"></span>'
                   for kind, n in t.sections)


def _track(t: Track) -> str:
    w = t.ws
    aria = ", ".join(f"{n} {SECTION_LABEL[k].lower()}" for k, n in t.sections) or "no items"
    lamps = "".join(f'<span class="lamp l-{c}{" on" if c == w.rag else ""}"></span>'
                    for c in ("red", "amber", "green"))
    return f"""<li class="track">
<div class="tk-head"><h3>{esc(w.name)}</h3><p class="tk-sum">{esc(t.summary)}</p></div>
<div class="tk-line" role="img" aria-label="{esc(plural(t.items, 'item'))}: {esc(aria)}">{_segments(t)}</div>
<p class="tk-why">{esc(t.why)}</p>
<div class="signal" role="img" aria-label="Signal {esc(RAG_WORD[w.rag].lower())}">{lamps}</div>
<div class="tk-flag"><b>{esc(RAG_WORD[w.rag])}</b><span>{esc(plural(w.points, 'risk point'))}</span></div>
</li>"""


def _legend() -> str:
    return "".join(f'<li><span class="seg s-{k}" aria-hidden="true"></span>{esc(SECTION_LABEL[k])}</li>'
                   for k in SECTIONS)


def _key(text: str) -> str:
    """Set a leading ticket key in mono: 'PLAT-204 SAML login' -> <span class=k>PLAT-204</span> ..."""
    first, _, rest = text.partition(" ")
    if first and any(ch.isdigit() for ch in first) and ("-" in first or "#" in first):
        return f'<span class="k">{esc(first)}</span> {esc(rest)}'
    return esc(text)


def _eng_condensed(diff: Diff) -> str:
    out = []
    order = ("Newly blocked", "Still blocked", "Slipped", "Overdue", "Tools disagree", "Shipped",
             "Started", "Stalled", "Raised in")
    for (heading, bullets), w in zip(diff.registers.eng, diff.workstreams, strict=False):
        picked = [b for b in bullets if not b.startswith(("Flag:", "Forecast:", "No change"))]
        picked.sort(key=lambda b: next((i for i, o in enumerate(order) if b.startswith(o)), 99))
        shown = picked[:2]
        rows = []
        for b in shown:
            label, _, rest = b.partition(": ")
            if label.startswith("Raised in"):
                rows.append(f"<li>{esc(truncate(b, 120))}</li>")
            else:
                rows.append(f"<li>{esc(label)}: {_key(truncate(rest, 110))}</li>")
        if len(picked) > len(shown):
            rows.append(f'<li class="more">{len(picked) - len(shown)} more in the full update below</li>')
        if not picked:
            rows.append(f'<li class="more">{esc(bullets[0])}</li>')
        name = heading.rsplit(":", 1)[0]
        out.append(f'<h4>{esc(name)} <small class="r-{w.rag}">{esc(RAG_WORD[w.rag])}</small></h4>'
                   f'<ul class="bul">{"".join(rows)}</ul>')
    return "".join(out)


def _cs(diff: Diff) -> str:
    out = []
    for heading, bullets in diff.registers.cs:
        items = "".join(f"<li>{esc(b)}</li>" for b in bullets)
        out.append(f'<h4>{esc(heading)}</h4><ul class="bul">{items}</ul>')
    return "".join(out)


def _slip(kind: str, n: int, body: str, diff: Diff) -> str:
    title, sub = SLIP_FOR[kind]
    return f"""<article class="slip" aria-labelledby="slip-{kind}">
<header><h3 id="slip-{kind}">{esc(title)}</h3><p>{esc(sub)}</p></header>
{body}
<footer class="stub"><b>Slip {n} of 3</b><span>statusd, {esc(short_date(diff.this.as_of))}</span></footer>
</article>"""


def _change_row(c: Change) -> str:
    it = c.item
    tool = TOOL_NAMES.get(it.source, it.source)
    title = f'<a href="{esc(it.url)}">{esc(it.title)}</a>' if it.url.startswith("https://") else esc(it.title)
    return (f'<tr><td><span class="mono">{esc(it.key)}</span></td><td class="t">{title}</td>'
            f"<td>{esc(it.workstream)}</td><td>{esc(tool)}</td>"
            f"<td>{esc(CHANGE_LABELS[c.kind])}</td><td>{esc(c.detail)}</td></tr>")


def _changes(diff: Diff) -> str:
    out = []
    for title, kinds in GROUPS:
        rows = [c for c in diff.changes if c.kind in kinds]
        if not rows:
            continue
        body = "".join(_change_row(c) for c in rows)
        out.append(f"""<div class="group"><h3>{esc(title)} <span>{len(rows)}</span></h3>
<div class="scroll"><table class="tc"><colgroup><col class="c1"><col><col class="c3"><col class="c4"><col class="c5"><col class="c6"></colgroup><thead><tr><th>Key</th><th>Item</th><th>Workstream</th><th>Tool</th><th>Change</th><th>Detail</th></tr></thead>
<tbody>{body}</tbody></table></div></div>""")
    if not out:
        return '<p class="note">Nothing changed between the two snapshots.</p>'
    return "".join(out)


def _reasons(diff: Diff) -> str:
    out = []
    for w in diff.workstreams:
        target = f", target {short_date(w.target)}" if w.target else ""
        forecast = f", forecast {short_date(w.forecast)}" if w.forecast else ""
        head = (f'<h3><span class="dot d-{w.rag}" aria-hidden="true"></span>{esc(w.name)} '
                f'<small>{esc(RAG_WORD[w.rag])}, {esc(plural(w.points, "point"))}, '
                f'{esc(plural(w.open, "item"))} open{esc(target)}{esc(forecast)}</small></h3>')
        if not w.reasons:
            out.append(f'<div class="ws">{head}<p class="small note">No rule fired: '
                       "nothing blocked, slipped, overdue, stalled or flagged.</p></div>")
            continue
        rows = "".join(f'<tr><td class="r">+{r.points}</td><td class="t">{esc(r.text)}</td>'
                       f'<td><span class="mono">{esc(r.rule)}</span></td></tr>' for r in w.reasons)
        out.append(f"""<div class="ws">{head}<div class="scroll"><table class="tr"><colgroup><col class="c1"><col><col class="c3"></colgroup>
<thead><tr><th class="r">Points</th><th>Reason</th><th>Rule</th></tr></thead><tbody>{rows}</tbody></table></div></div>""")
    return "".join(out)


def _disagreements(diff: Diff) -> str:
    if not diff.disagreements:
        return '<p class="note">No disagreements: every linked pull request matches its ticket.</p>'
    items = "".join(f"<li>{esc(d.message)} <span class=\"small\">{esc(d.item.workstream)}</span></li>"
                    for d in diff.disagreements)
    return f'<ul class="list">{items}</ul>'


def _signals(diff: Diff) -> str:
    if not diff.signals:
        return '<p class="note">No risk language in this week\'s messages and no new risk labels.</p>'
    items = "".join(
        f'<li><q>{esc(s.text)}</q><p class="small">{esc(s.where)}, {esc(short_date(s.date))} '
        f'&middot; {esc(s.workstream)} &middot; matched {esc(", ".join(s.terms))} (weight {s.weight})</p></li>'
        for s in diff.signals)
    return f'<ul class="list">{items}</ul>'


def _eng_full(diff: Diff) -> str:
    blocks = []
    for heading, bullets in diff.registers.eng:
        lis = "".join(f"<li>{esc(b)}</li>" for b in bullets)
        blocks.append(f"<div><h3>{esc(heading)}</h3><ul>{lis}</ul></div>")
    return f'<div class="engfull">{"".join(blocks)}</div>'


def _rubric(diff: Diff, red_at: int, amber_at: int) -> str:
    rows = "".join(f'<tr><td><span class="mono">{esc(rule)}</span></td><td class="r">{esc(pts)}</td>'
                   f"<td>{esc(desc)}</td></tr>" for rule, pts, desc in RULES)
    return f"""<div class="scroll"><table><thead><tr><th>Rule</th><th class="r">Points</th><th>Fires when</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<p class="note small">Red at {red_at} points or more, amber at {amber_at} to {red_at - 1}, green below {amber_at}. The overall signal is the worst workstream. Same exports in, same signal out.</p>"""


@enhance_report
def render_html(diff: Diff, red_at: int = 5, amber_at: int = 2) -> str:
    head, tail = story.finding_parts(diff)
    title = story.finding(diff)
    tools = ", ".join(story.tools(diff)) or "no recognised exports"
    meta = f"Status diff, {story.period(diff)}. Sources: {tools}."
    regs = diff.registers
    exec_body = '<ol class="lines">' + "".join(f"<li>{esc(line)}</li>" for line in regs.exec) + "</ol>"
    slips = (_slip("exec", 1, exec_body, diff) + _slip("eng", 2, _eng_condensed(diff), diff)
             + _slip("cs", 3, _cs(diff), diff))
    polished = (f'<p class="note small">Wording polished by {esc(regs.polished_by)}; every number was '
                "checked against the deterministic draft.</p>") if regs.polished_by else ""
    srcs = "".join(f"<li>{esc(s)}</li>" for s in diff.last.sources) or "<li>none</li>"
    srcs_now = "".join(f"<li>{esc(s)}</li>" for s in diff.this.sources) or "<li>none</li>"
    warnings = diff.notes + diff.last.warnings + diff.this.warnings
    warn = ("<ul class=\"list\">" + "".join(f"<li>{esc(w)}</li>" for w in warnings) + "</ul>") if warnings else ""
    tracks_html = "".join(_track(t) for t in tracks(diff)) or (
        '<li class="track"><p class="tk-why">No workstreams found in either snapshot.</p></li>')
    sub = f"{esc(tail)}." if tail else ""
    master = "".join(f'<span class="lamp l-{c}{" on" if c == diff.rag and diff.workstreams else ""}"></span>'
                     for c in ("red", "amber", "green"))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="color-scheme" content="light dark">
<title>{esc(title)} | statusd</title>
<style>{_css()}</style>
</head>
<body>
<a class="skip" href="#details">Skip to details</a>
<header class="box">
<div class="wrap">
<div class="lede"><div>
<p class="meta">{esc(meta)}</p>
<h1>{esc(head)}. <span class="sub">{sub}</span></h1>
<p class="context">{esc(story.context(diff))}</p>
</div>
<div class="master"><div class="signal" role="img" aria-label="Overall signal {esc(RAG_WORD[diff.rag].lower())}">{master}</div>
<p><b>{esc(RAG_WORD[diff.rag])}</b>Overall signal</p></div></div>
<dl class="figures">{_figures(diff)}</dl>

<div class="panelhead"><h2>Workstreams</h2><ul class="legend" aria-label="Track legend">{_legend()}</ul></div>
<ol class="tracks">{tracks_html}</ol>

<div class="slipshead"><h2>Same update, three audiences</h2><p>Every line is filled from the diff by a template, so the three slips never disagree.</p></div>
<div class="slips">{slips}</div>
{polished}
</div>
</header>
<main id="details" class="wrap">
<section aria-labelledby="h-changed"><h2 id="h-changed">What changed</h2>
<p class="lead">Every ticket, issue and pull request that moved between the {esc(short_date(diff.last.as_of))} and {esc(short_date(diff.this.as_of))} snapshots. Pull requests that reference a ticket are reported through that ticket.</p>
{_changes(diff)}
</section>
<section aria-labelledby="h-why"><h2 id="h-why">Why each signal is set</h2>
<p class="lead">Each workstream collects risk points from the rules below. Every point has a reason you can check.</p>
{_reasons(diff)}
</section>
<section aria-labelledby="h-dis"><h2 id="h-dis">Where the tools disagree</h2>
<p class="lead">A ticket says one thing and the pull request that references it says another.</p>
{_disagreements(diff)}
</section>
<section aria-labelledby="h-sig"><h2 id="h-sig">Risks raised this week</h2>
<p class="lead">Slack messages between the two snapshots that use risk language, and risk labels added to tickets. Emails and phone numbers are masked.</p>
{_signals(diff)}
</section>
<section aria-labelledby="h-eng"><h2 id="h-eng">Engineering update in full</h2>
{_eng_full(diff)}
</section>
<section aria-labelledby="h-rubric"><h2 id="h-rubric">How the signal is set</h2>
{_rubric(diff, red_at, amber_at)}
</section>
<section aria-labelledby="h-src"><h2 id="h-src">Sources and badge</h2>
<div class="engfull"><div><h3>Last snapshot, {esc(short_date(diff.last.as_of))}</h3><ul>{srcs}</ul></div>
<div><h3>This snapshot, {esc(short_date(diff.this.as_of))}</h3><ul>{srcs_now}</ul></div></div>
{warn}
<pre><code>{esc(badge_markdown(diff))}</code></pre>
</section>
</main>
<footer class="wrap">
<p class="lockup"><b>statusd</b><span>Part of the PM tools family</span><span>{T.REPO}</span></p>
<p class="small privacy">Generated locally by statusd {esc(__version__)}. Nothing was uploaded; this file loads no scripts and nothing remote.</p>
</footer>
</body>
</html>
"""
