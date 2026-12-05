"""SVG share card (1200x630): the finding on the slate field, the signal box panel beside it.

Self-contained: the bundled Schibsted Grotesk is embedded as a data URI, there are no
external images, and every string is escaped and measured so nothing can overflow.
"""

from __future__ import annotations

from statusd import story
from statusd import theme as T
from statusd.fmt import esc, plural
from statusd.models import NEWLY_BLOCKED, RAG_WORD, SHIPPED, SLIPPED, Diff
from statusd.panel import Track, tracks
from statusd.textfit import ellipsize, fit_text, text_width

W, H, M = 1200, 630, 64
LEFT_W = 480
PANEL_X = 600  # the deep panel board bleeds from here to the right edge
PAD = 40
MAX_TRACKS = 5


def _t(x: float, y: float, s: str, size: float, weight: int = 400, fill: str = T.ON_SLATE,
       anchor: str = "start", tracking: float = 0) -> str:
    ls = f' letter-spacing="{tracking}em"' if tracking else ""
    a = f' text-anchor="{anchor}"' if anchor != "start" else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size:g}" font-weight="{weight}" '
            f'fill="{fill}"{a}{ls}>{esc(s)}</text>')


def _lamps(cx: float, top: float, rag: str, r: float = 8, gap: float = 22) -> str:
    h = gap * 2 + 2 * r + 12
    out = [f'<rect x="{cx - r - 6:.1f}" y="{top:.1f}" width="{2 * r + 12:.1f}" height="{h:.1f}" '
           f'rx="{r + 6:.1f}" fill="{T.LAMP_OFF}"/>']
    for i, c in enumerate(("red", "amber", "green")):
        cy = top + 6 + r + i * gap
        if c == rag:
            out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r + 5:.1f}" fill="{T.LAMP[c]}" '
                       'opacity=".22"/>')
            out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{T.LAMP[c]}"/>')
        else:
            out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="#1C2638" '
                       'stroke="#2A3650" stroke-width="1"/>')
    return "".join(out)


def _segments(t: Track, x: float, y: float, width: float, h: float = 14) -> str:
    out = [f'<line x1="{x:.1f}" y1="{y + h / 2:.1f}" x2="{x + width:.1f}" y2="{y + h / 2:.1f}" '
           f'stroke="{T.TRACK_DIM}" stroke-width="2"/>']
    n = t.items
    if not n:
        return "".join(out)
    gap = 4 if n <= 40 else 0
    unit = (width - gap * (n - 1)) / n if gap else width / n
    cx = x
    for kind, count in t.sections:
        for _ in range(count if gap else 1):
            w = unit if gap else unit * count
            if kind == "done":
                out.append(f'<rect x="{cx:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" '
                           'fill="#FFFFFF" fill-opacity=".42"/>')
            elif kind == "shipped":
                out.append(f'<rect x="{cx:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" '
                           'fill="#FFFFFF"/>')
            elif kind == "progress":
                out.append(f'<rect x="{cx + 1:.1f}" y="{y + 1:.1f}" width="{max(w - 2, 1):.1f}" '
                           f'height="{h - 2}" fill="{T.SLATE_DEEP}" stroke="#FFFFFF" '
                           'stroke-width="2"/>')
            elif kind == "blocked":
                out.append(f'<rect x="{cx:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" '
                           f'fill="{T.BLOCKED_TRACK}"/>')
            else:  # to do: a joint mark on the dim track
                out.append(f'<line x1="{cx:.1f}" y1="{y + 3:.1f}" x2="{cx:.1f}" y2="{y + h - 3:.1f}" '
                           f'stroke="{T.TRACK_DIM}" stroke-width="2"/>')
            cx += w + gap
    return "".join(out)


def _panel(diff: Diff) -> str:
    ts = tracks(diff)
    more = 0
    if len(ts) > MAX_TRACKS:
        more = len(ts) - (MAX_TRACKS - 1)
        ts = ts[: MAX_TRACKS - 1]
    x0, x1 = PANEL_X + PAD, W - PAD
    lamp_cx = x1 - 14
    track_w = lamp_cx - 14 - 28 - x0
    top, bottom = M - 8, H - M + 8
    rows = len(ts) + (1 if more else 0)
    row_h = min(104, (bottom - top) / max(rows, 1))
    y = top + max(0, (bottom - top - row_h * rows) / 2)
    out = [f'<rect x="{PANEL_X}" y="0" width="{W - PANEL_X}" height="{H}" fill="{T.SLATE_DEEP}"/>']
    if not ts:
        out.append(_lamps(x0 + 14, H / 2 - 36, ""))
        out.append(_t(x0 + 52, H / 2 - 4, "No workstreams to signal", 24, 700))
        out.append(_t(x0 + 52, H / 2 + 26, "The export folders held no tickets", 18, 400,
                      T.ON_SLATE_2))
        return "".join(out)
    for i, t in enumerate(ts):
        w = t.ws
        if i:
            out.append(f'<line x1="{x0}" y1="{y:.1f}" x2="{x1}" y2="{y:.1f}" stroke="{T.SLATE_LINE}" '
                       'stroke-width="1"/>')
        flag = f"{RAG_WORD[w.rag]}"
        flag_w = text_width(flag, 20, 700) + 16
        name = ellipsize(w.name, track_w - flag_w, 24, 700)
        out.append(_t(x0, y + 34, name, 24, 700))
        out.append(_t(x0 + track_w, y + 34, flag, 20, 700, T.ON_SLATE_2, "end"))
        out.append(_segments(t, x0, y + 46, track_w))
        out.append(_t(x0, y + 86, ellipsize(t.why, track_w, 18, 400), 18, 400, T.ON_SLATE_2))
        out.append(_lamps(lamp_cx, y + (row_h - 72) / 2 + 4, w.rag))
        y += row_h
    if more:
        out.append(f'<line x1="{x0}" y1="{y:.1f}" x2="{x1}" y2="{y:.1f}" stroke="{T.SLATE_LINE}"/>')
        out.append(_t(x0, y + 40, f"and {plural(more, 'more workstream')} in the report", 20, 400,
                      T.ON_SLATE_2))
    return "".join(out)


def render_svg(diff: Diff) -> str:
    head, tail = story.finding_parts(diff)
    size, lines = fit_text(head + ".", LEFT_W, 64, 44, 800, 3, tracking=-0.02)
    lh = size * 1.04
    meta = ellipsize(f"Status diff, {story.period(diff)}", LEFT_W, 22, 400)
    out = [_t(M, 104, meta, 22, 400, T.ON_SLATE_2)]
    y = 104 + 40 + size * 0.9
    for line in lines:
        out.append(_t(M, y, line, size, 800, tracking=-0.02))
        y += lh
    if tail:
        tsize, tlines = fit_text(tail + ".", LEFT_W, 28, 22, 700, 2)
        y += 4
        for line in tlines:
            out.append(_t(M, y, line, tsize, 700, T.ON_SLATE_2))
            y += tsize * 1.25
    figs = [(str(diff.count(SHIPPED)), "shipped"), (str(diff.count(NEWLY_BLOCKED)), "newly blocked"),
            (str(diff.count(SLIPPED)), "slipped")]
    fx, fy = M, 452
    col = LEFT_W / 3
    for i, (value, label) in enumerate(figs):
        x = fx + i * col
        out.append(f'<line x1="{x:.1f}" y1="{fy - 60}" x2="{x + col - 24:.1f}" y2="{fy - 60}" '
                   f'stroke="{T.SLATE_LINE}" stroke-width="1.5"/>')
        out.append(_t(x, fy, value, 56, 800, tracking=-0.02).replace('<text ', '<text font-variant-numeric="tabular-nums" ', 1))
        out.append(_t(x, fy + 30, ellipsize(label, col - 24, 20), 20, 400, T.ON_SLATE_2))
    lock = (f'<text x="{M}" y="{H - M - 20}" font-size="20" fill="{T.ON_SLATE}">'
            f'<tspan font-weight="700">statusd</tspan>'
            f'<tspan dx="14" fill="{T.ON_SLATE_2}">Part of the PM tools family</tspan></text>'
            + _t(M, H - M + 8, T.REPO, 20, 400, T.ON_SLATE_2))
    label = f"{story.finding(diff)}. {story.context(diff)}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">
<title>{esc(story.finding(diff))}</title>
<style>{T.font_face_css()}text{{font-family:{T.SANS}}}</style>
<rect width="{W}" height="{H}" fill="{T.SLATE}"/>
{"".join(out)}
{lock}
{_panel(diff)}
</svg>
"""
