"""Linear CSV export (Settings > Workspace > Import/export > Export CSV, or a view's export)."""

from __future__ import annotations

from statusd.config import Config
from statusd.models import Item
from statusd.sources.common import (
    find_blocker,
    find_refs,
    finish,
    first,
    norm_priority,
    norm_state,
    to_date,
    to_float,
)

NAME = "linear"


def looks_like(header: set[str]) -> bool:
    return {"id", "title", "status"} <= header and bool(
        header & {"team", "cycle name", "project", "estimate", "triaged"})


def parse(rows: list[dict[str, list[str]]], cfg: Config) -> list[Item]:
    items = []
    for row in rows:
        key = first(row, "id")
        if not key:
            continue
        labels = [lab.strip() for lab in first(row, "labels").split(",") if lab.strip()]
        status = first(row, "status")
        desc = first(row, "description")[:4000]
        items.append(finish(Item(
            source=NAME, key=key, title=first(row, "title"), status=status,
            state=norm_state(status, labels, cfg),
            workstream=cfg.workstream_for(first(row, "project"), first(row, "project milestone")),
            priority=norm_priority(first(row, "priority")), assignee=first(row, "assignee"),
            labels=labels, issue_type="Issue", due=to_date(first(row, "due date")),
            updated=to_date(first(row, "updated", "completed", "created")),
            url=first(row, "url", "link"), estimate=to_float(first(row, "estimate")),
            refs=find_refs(desc, own=key), blocker=find_blocker(desc),
        )))
    return items
