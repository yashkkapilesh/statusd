"""shields.io static badge for the overall signal."""

from __future__ import annotations

from urllib.parse import quote

from statusd.models import AMBER, RED, SHIPPED, Diff

COLORS = {RED: "red", AMBER: "orange"}


def _esc(part: str) -> str:
    return quote(part.replace("-", "--").replace("_", "__"), safe="")


def badge_url(diff: Diff) -> str:
    message = f"{diff.rag} · {diff.count(SHIPPED)} shipped"
    color = COLORS.get(diff.rag, "brightgreen")
    return f"https://img.shields.io/badge/{_esc('status')}-{_esc(message)}-{color}"


def badge_markdown(diff: Diff, link: str = "") -> str:
    img = f"![status: {diff.rag}, {diff.count(SHIPPED)} shipped]({badge_url(diff)})"
    return f"[{img}]({link})" if link else img
