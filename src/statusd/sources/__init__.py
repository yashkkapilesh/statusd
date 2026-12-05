"""Source adapters: detect each export file and turn it into normalised items.

A snapshot is a folder (or a list of files) holding one week's exports. Formats are detected
from content, not file names:

- ``github``: JSON array from ``gh issue/pr list --json`` or the REST API
- ``linear``: Linear CSV export
- ``jira``: Jira CSV export
- ``slack``: Slack export folder (``channel/YYYY-MM-DD.json``) or a JSON message array
- ``snapshot``: a normalised snapshot written by ``statusd snapshot``

To add a source, write a module with ``NAME``, ``looks_like`` and ``parse`` and register it
in :data:`CSV_SOURCES` or :data:`JSON_SOURCES` (see CONTRIBUTING.md).
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from pathlib import Path
from typing import Any

from statusd.config import Config
from statusd.models import Item, Message, Snapshot
from statusd.sources import github, jira, linear, slack
from statusd.sources.common import MAX_ITEMS, SourceError, read_csv, read_text, to_date

CSV_SOURCES = (jira, linear)  # order matters: the first whose looks_like() matches wins
JSON_SOURCES = (github,)
MAX_FILES = 2000
SNAPSHOT_TAG = "statusd_snapshot"
_DATE_DIR = re.compile(r"(\d{4}-\d{2}-\d{2})")

__all__ = ["SourceError", "load_snapshot", "snapshot_to_dict"]


def _files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    if not path.is_dir():
        raise SourceError(f"{path}: no such file or folder")
    out = []
    for p in sorted(path.rglob("*")):
        if p.is_file() and not p.is_symlink() and p.suffix.lower() in (".csv", ".json"):
            if any(part.startswith(".") for part in p.relative_to(path).parts):
                continue
            out.append(p)
            if len(out) > MAX_FILES:
                raise SourceError(f"{path}: more than {MAX_FILES} export files")
    return out


def _load_file(p: Path, cfg: Config, snap: Snapshot, label: Path) -> list[Item]:
    text = read_text(p)
    name = label.as_posix()
    if p.suffix.lower() == ".csv":
        rows = read_csv(text)
        header = set(rows[0]) if rows else set()
        for mod in CSV_SOURCES:
            if mod.looks_like(header):
                items = mod.parse(rows, cfg)
                snap.sources.append(f"{mod.NAME}: {name} ({len(items)} items)")
                return items
        snap.warnings.append(f"{name}: CSV not recognised as a Linear or Jira export, skipped")
        return []
    try:
        data: Any = json.loads(text)
    except ValueError:
        snap.warnings.append(f"{name}: not valid JSON, skipped")
        return []
    if isinstance(data, dict) and data.get(SNAPSHOT_TAG):
        items, messages, as_of = _from_snapshot(data)
        snap.messages.extend(messages)
        if as_of and not snap.as_of:
            snap.as_of = as_of
        snap.sources.append(f"snapshot: {name} ({len(items)} items)")
        return items
    for mod in JSON_SOURCES:
        if mod.looks_like(data):
            items = mod.parse(data, cfg)
            snap.sources.append(f"{mod.NAME}: {name} ({len(items)} items)")
            return items
    if slack.looks_like(data):
        msgs = slack.parse(data, channel=p.parent.name if p.parent.name else p.stem)
        snap.messages.extend(msgs)
        return []
    if isinstance(data, list) and not data:
        return []
    snap.warnings.append(f"{name}: JSON not recognised (GitHub, Slack or statusd snapshot)")
    return []


def _from_snapshot(data: dict) -> tuple[list[Item], list[Message], str]:
    fields = set(Item.__dataclass_fields__)
    items = []
    for raw in data.get("items", [])[:MAX_ITEMS]:
        if isinstance(raw, dict) and raw.get("source") and raw.get("key"):
            items.append(Item(**{k: v for k, v in raw.items() if k in fields}))
    msgs = [Message(**{k: str(m.get(k, "")) for k in ("channel", "date", "text", "user")})
            for m in data.get("messages", []) if isinstance(m, dict)]
    return items, msgs, to_date(data.get("as_of"))


def load_snapshot(paths: list[str | Path], cfg: Config, as_of: str = "") -> Snapshot:
    """Read every export under ``paths`` into one snapshot."""
    snap = Snapshot(as_of=to_date(as_of))
    slack_files = 0
    for root in paths:
        root = Path(root)
        for p in _files(root):
            label = p.relative_to(root) if root.is_dir() else Path(p.name)
            before = len(snap.messages)
            for item in _load_file(p, cfg, snap, label):
                if item.uid in snap.items:
                    snap.warnings.append(f"{item.uid} appears twice; kept the later copy")
                snap.items[item.uid] = item
            if len(snap.messages) > before:
                slack_files += 1
            if len(snap.items) > MAX_ITEMS:
                raise SourceError(f"more than {MAX_ITEMS} items in one snapshot")
        if not snap.as_of:
            m = _DATE_DIR.search(root.name)
            if m:
                snap.as_of = to_date(m.group(1))
    if slack_files:
        channels = sorted({m.channel for m in snap.messages})
        snap.sources.append(f"slack: {len(snap.messages)} messages in "
                            f"{len(channels)} channel{'s' if len(channels) != 1 else ''}")
    _link(snap, cfg)
    if not snap.as_of:
        dates = sorted(i.updated for i in snap.items.values() if i.updated)
        snap.as_of = dates[-1] if dates else ""
    return snap


def _link(snap: Snapshot, cfg: Config) -> None:
    """Inherit workstreams across tools and decide what is customer-facing."""
    by_key = {i.key: i for i in snap.items.values()}
    for item in snap.items.values():
        if not item.workstream:
            for ref in item.refs:
                other = by_key.get(ref)
                if other and other.workstream:
                    item.workstream = other.workstream
                    break
        if not item.workstream:
            item.workstream = "Unassigned"
        item.customer_facing = customer_facing(item, cfg)


def customer_facing(item: Item, cfg: Config) -> bool:
    labels = {lab.lower() for lab in item.labels}
    if labels & set(cfg.internal_labels):
        return False
    if labels & set(cfg.customer_labels):
        return True
    return item.issue_type.lower() in cfg.customer_types


def snapshot_to_dict(snap: Snapshot) -> dict:
    return {
        SNAPSHOT_TAG: 1,
        "as_of": snap.as_of,
        "sources": snap.sources,
        "items": [asdict(i) for i in sorted(snap.items.values(), key=lambda i: i.uid)],
        "messages": [asdict(m) for m in snap.messages],
    }
