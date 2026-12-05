"""GitHub issues and pull requests.

Accepts ``gh issue list --json ...`` / ``gh pr list --json ...`` output and the REST API
shape (``GET /repos/{owner}/{repo}/issues``). Recommended export::

    gh issue list --state all --limit 500 --json number,title,state,stateReason,labels,\
assignees,milestone,updatedAt,closedAt,url,body > github-issues.json
    gh pr list --state all --limit 500 --json number,title,state,isDraft,mergedAt,labels,\
assignees,milestone,updatedAt,url,body,headRefName > github-prs.json
"""

from __future__ import annotations

import re
from typing import Any

from statusd.config import Config
from statusd.models import CANCELLED, DONE, IN_PROGRESS, Item
from statusd.sources.common import (
    find_blocker,
    find_refs,
    finish,
    norm_priority,
    norm_state,
    to_date,
)

NAME = "github"
_REPO = re.compile(r"github\.com/[^/]+/([^/]+)/(?:issues|pull)/")
_WS_PREFIX = re.compile(r"^(?:area|ws|workstream|project|team)\s*[:/]\s*", re.IGNORECASE)


def looks_like(data: Any) -> bool:
    return (isinstance(data, list) and bool(data) and isinstance(data[0], dict)
            and "number" in data[0] and "title" in data[0])


def _names(values: Any, key: str) -> list[str]:
    if not isinstance(values, list):
        return []
    return [str(v.get(key, "")) if isinstance(v, dict) else str(v) for v in values]


def parse(data: list[dict[str, Any]], cfg: Config) -> list[Item]:
    items = []
    for d in data:
        if not isinstance(d, dict) or "number" not in d:
            continue
        url = str(d.get("url") or d.get("html_url") or "")
        is_pr = ("isDraft" in d or "mergedAt" in d or "headRefName" in d
                 or "pull_request" in d or "/pull/" in url)
        labels = _names(d.get("labels"), "name")
        assignees = _names(d.get("assignees"), "login")
        if not assignees and isinstance(d.get("assignee"), dict):
            assignees = [str(d["assignee"].get("login", ""))]
        milestone = d.get("milestone") if isinstance(d.get("milestone"), dict) else {}
        state_raw = str(d.get("state", "")).lower()
        pr = d.get("pull_request")
        merged = to_date(d.get("mergedAt") or (pr.get("merged_at") if isinstance(pr, dict) else ""))
        reason = str(d.get("stateReason") or d.get("state_reason") or "").lower()
        if is_pr:
            if merged or state_raw == "merged":
                status, state = "Merged", DONE
            elif state_raw == "closed":
                status, state = "Closed unmerged", CANCELLED
            elif d.get("isDraft") or d.get("draft"):
                status, state = "Draft", IN_PROGRESS
            else:
                status, state = "In review", IN_PROGRESS
            state = norm_state(status, labels, cfg) if state == IN_PROGRESS else state
        else:
            if state_raw == "closed":
                status = "Closed (not planned)" if reason == "not_planned" else "Closed"
                state = CANCELLED if reason == "not_planned" else DONE
            else:
                status = "Open"
                state = norm_state("open", labels, cfg)
                if state != "todo":
                    status = "Open, " + ("blocked" if state == "blocked" else "in progress")
        repo = _REPO.search(url)
        key = f"{repo.group(1)}#{d['number']}" if repo else f"#{d['number']}"
        ws_labels = [_WS_PREFIX.sub("", lab) for lab in labels if _WS_PREFIX.match(lab)]
        prio = next((norm_priority(lab) for lab in labels
                     if norm_priority(lab) != "none"), "none")
        body = str(d.get("body") or "")[:4000]
        items.append(finish(Item(
            source=NAME, key=key, title=str(d.get("title", "")), status=status, state=state,
            kind="pr" if is_pr else "issue",
            workstream=cfg.workstream_for(str(milestone.get("title", "")), *ws_labels),
            priority=prio, assignee=", ".join(a for a in assignees if a),
            labels=labels, issue_type="Pull request" if is_pr else "Issue",
            due=to_date(milestone.get("dueOn") or milestone.get("due_on")),
            updated=to_date(d.get("updatedAt") or d.get("updated_at")), url=url,
            refs=find_refs(str(d.get("title", "")), body, str(d.get("headRefName") or "")),
            blocker=find_blocker(body), merged=merged,
        )))
    return items
