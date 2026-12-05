"""Shared visual language: the signal box.

Every surface (HTML report, SVG share card, terminal) draws from here so they read as one
object: a railway signal box panel on a slate field, each workstream a track with a
three-aspect signal lamp, and the update printed on three paper slips.
"""

from __future__ import annotations

import base64
from functools import lru_cache
from importlib import resources

# Signature slate field and its night version.
SLATE = "#334155"
SLATE_DEEP = "#1E293B"  # panel housings, dark-mode field
SLATE_LINE = "#4B5B72"  # fine rules on the field
ON_SLATE = "#FFFFFF"
ON_SLATE_2 = "#CBD5E1"  # secondary text on slate (AA on #334155)
TRACK_DIM = "#64748B"  # track not yet travelled (to do)

PAPER = "#FFFFFF"
INK = "#111111"
INK_2 = "#555555"
RULE = "#E4E4E4"

# Signal aspects (lit) and the unlit glass.
LAMP = {"red": "#FF4D3D", "amber": "#FFB020", "green": "#2BD67B"}
LAMP_OFF = "#0F172A"
# Text-safe variants of the aspects on white paper (WCAG AA for small text).
LAMP_INK = {"red": "#C42A1C", "amber": "#8A5A00", "green": "#147A43"}
# Track sections by state.
BLOCKED_TRACK = "#FF4D3D"

SANS = ('"Schibsted Grotesk", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, '
        'sans-serif')
MONO = '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'

REPO = "github.com/yashkkapilesh/statusd"
LOCKUP = ("statusd", "Part of the PM tools family", REPO)


@lru_cache(maxsize=4)
def _font_b64(name: str) -> str:
    data = resources.files("statusd").joinpath(f"assets/fonts/{name}").read_bytes()
    return base64.b64encode(data).decode("ascii")


def font_face_css(sans: bool = True, mono: bool = False) -> str:
    """``@font-face`` rules with the subset WOFF2 files embedded as data URIs (OFL licensed)."""
    rules = []
    if sans:
        rules.append(
            '@font-face{font-family:"Schibsted Grotesk";font-weight:400 900;font-style:normal;'
            f'font-display:swap;src:url(data:font/woff2;base64,{_font_b64("schibsted-grotesk.woff2")})'
            ' format("woff2")}')
    if mono:
        rules.append(
            '@font-face{font-family:"JetBrains Mono";font-weight:400 700;font-style:normal;'
            f'font-display:swap;src:url(data:font/woff2;base64,{_font_b64("jetbrains-mono.woff2")})'
            ' format("woff2")}')
    return "".join(rules)
