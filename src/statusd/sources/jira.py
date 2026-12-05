"""Jira CSV export (Filters > Export > CSV, all or current fields)."""

from __future__ import annotations

from statusd.config import Config
from statusd.models import Item
from statusd.sources.common import (
    every,
    find_blocker,
    find_refs,
    finish,
    first,
    norm_priority,
    norm_state,
    to_date,
    to_float,
)

NAME = "jira"
_EPIC = ("parent summary", "custom field (epic name)", "epic name", "epic link summary",
         "custom field (epic link)", "epic link", "parent")
_FLAG = ("custom field (flagged)", "flagged")
_POINTS = ("custom field (story points)", "story points", "custom field (story point estimate)")


def looks_like(header: set[str]) -> bool:
    return "summary" in header and bool(header & {"issue key", "key"})


def parse(rows: list[dict[str, list[str]]], cfg: Config) -> list[Item]:
    items = []
    for row in rows:
        key = first(row, "issue key", "key")
        if not key:
            continue
        labels = every(row, "labels")
        status = first(row, "status")
        flagged = bool(first(row, *_FLAG))
        desc = first(row, "description")[:4000]
        blocked_reason = first(row, "custom field (blocked reason)", "blocked reason")
        items.append(finish(Item(
            source=NAME, key=key, title=first(row, "summary"), status=status,
            state=norm_state(status, labels, cfg, flagged=flagged),
            workstream=cfg.workstream_for(first(row, *_EPIC), *every(row, "components",
                                                                     "component/s")),
            priority=norm_priority(first(row, "priority")), assignee=first(row, "assignee"),
            labels=labels, issue_type=first(row, "issue type"),
            due=to_date(first(row, "due date", "due")),
            updated=to_date(first(row, "updated", "resolved", "created")),
            url=first(row, "url"), estimate=to_float(first(row, *_POINTS)),
            refs=find_refs(desc, own=key),
            blocker=blocked_reason or find_blocker(desc),
        )))
    return items
