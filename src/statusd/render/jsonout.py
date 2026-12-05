"""Machine-readable output (stable keys; dates as YYYY-MM-DD)."""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any

from statusd import __version__, story
from statusd.badge import badge_url
from statusd.models import CHANGE_KINDS, Diff, Item


def _item(i: Item) -> dict[str, Any]:
    d = asdict(i)
    d["uid"] = i.uid
    return d


def to_dict(diff: Diff) -> dict[str, Any]:
    return {
        "tool": "statusd", "version": __version__,
        "last": {"as_of": diff.last.as_of, "sources": diff.last.sources,
                 "items": len(diff.last.items)},
        "this": {"as_of": diff.this.as_of, "sources": diff.this.sources,
                 "items": len(diff.this.items)},
        "signal": diff.rag, "finding": story.finding(diff), "context": story.context(diff),
        "counts": {k: diff.count(k) for k in CHANGE_KINDS} | {"new_risks": len(diff.signals)},
        "workstreams": [{
            "name": w.name, "signal": w.rag, "points": w.points, "target": w.target,
            "forecast": w.forecast, "open": w.open, "states": w.counts, "changes": w.changes,
            "sources": w.sources,
            "reasons": [{"points": r.points, "rule": r.rule, "text": r.text} for r in w.reasons],
        } for w in diff.workstreams],
        "changes": [{"kind": c.kind, "detail": c.detail, "item": _item(c.item),
                     "before": {"status": c.before.status, "state": c.before.state,
                                "due": c.before.due, "priority": c.before.priority}
                     if c.before else None} for c in diff.changes],
        "overdue": [i.uid for i in diff.overdue],
        "stalled": [i.uid for i in diff.stalled],
        "signals": [asdict(s) for s in diff.signals],
        "disagreements": [{"item": d.item.uid, "other": d.other.uid, "message": d.message}
                          for d in diff.disagreements],
        "registers": {"exec": diff.registers.exec,
                      "eng": [{"heading": h, "bullets": b} for h, b in diff.registers.eng],
                      "cs": [{"heading": h, "bullets": b} for h, b in diff.registers.cs],
                      "polished_by": diff.registers.polished_by},
        "badge": badge_url(diff),
        "notes": diff.notes + diff.last.warnings + diff.this.warnings,
    }


def render_json(diff: Diff) -> str:
    return json.dumps(to_dict(diff), indent=2, ensure_ascii=False) + "\n"
