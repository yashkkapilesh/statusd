"""Builders for small, readable test snapshots."""

from __future__ import annotations

from pathlib import Path

from statusd.config import Config, apply_config
from statusd.engine import analyze
from statusd.models import Diff, Item, Message, Snapshot

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
LAST = EXAMPLES / "snapshots" / "2026-11-23"
THIS = EXAMPLES / "snapshots" / "2026-11-30"


def item(key: str, state: str = "todo", ws: str = "Alpha", **kw) -> Item:
    status = kw.pop("status", state.replace("_", " ").title())
    return Item(source=kw.pop("source", "linear"), key=key, title=kw.pop("title", f"Task {key}"),
                status=status, state=state, workstream=ws, **kw)


def snap(as_of: str, *items: Item, messages: list[Message] | None = None) -> Snapshot:
    return Snapshot(as_of=as_of, items={i.uid: i for i in items}, messages=messages or [],
                    sources=["linear: test.csv"])


def run(last: Snapshot, this: Snapshot, cfg: Config | None = None, **overrides) -> Diff:
    cfg = cfg or Config()
    if overrides:
        apply_config(cfg, overrides)
    return analyze(last, this, cfg)
