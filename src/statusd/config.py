"""Defaults for every rule, and the optional ``statusd.json`` that overrides them.

All rules are plain data so teams can tune them without code: status words, which labels
mean customer-facing, the risk lexicon, workstream aliases, Slack channel mapping, target
dates and the red/amber thresholds. See CONTRIBUTING.md for the format.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from statusd.models import BLOCKED, CANCELLED, DONE, IN_PROGRESS, TODO

MAX_CONFIG_BYTES = 1024 * 1024

# Status words of GitHub, Linear and Jira (lower-case) mapped to normalised states.
STATUS_WORDS: dict[str, str] = {
    # done
    "done": DONE, "closed": DONE, "completed": DONE, "complete": DONE, "merged": DONE,
    "shipped": DONE, "released": DONE, "resolved": DONE, "deployed": DONE, "live": DONE,
    "fixed": DONE, "accepted": DONE,
    # cancelled
    "canceled": CANCELLED, "cancelled": CANCELLED, "won't do": CANCELLED, "wont do": CANCELLED,
    "won't fix": CANCELLED, "duplicate": CANCELLED, "not planned": CANCELLED,
    "rejected": CANCELLED, "archived": CANCELLED,
    # blocked
    "blocked": BLOCKED, "on hold": BLOCKED, "impeded": BLOCKED, "waiting": BLOCKED,
    "waiting for customer": BLOCKED, "waiting on dependency": BLOCKED, "paused": BLOCKED,
    # in progress
    "in progress": IN_PROGRESS, "in review": IN_PROGRESS, "review": IN_PROGRESS,
    "code review": IN_PROGRESS, "started": IN_PROGRESS, "doing": IN_PROGRESS,
    "in development": IN_PROGRESS, "in dev": IN_PROGRESS, "qa": IN_PROGRESS,
    "in qa": IN_PROGRESS, "testing": IN_PROGRESS, "in testing": IN_PROGRESS,
    "ready for qa": IN_PROGRESS, "ready to deploy": IN_PROGRESS, "draft": IN_PROGRESS,
    "open pr": IN_PROGRESS, "wip": IN_PROGRESS,
    # to do
    "backlog": TODO, "todo": TODO, "to do": TODO, "open": TODO, "triage": TODO,
    "selected for development": TODO, "unstarted": TODO, "ready": TODO, "new": TODO,
    "planned": TODO, "icebox": TODO,
}

# Labels that move an item into a state regardless of its status column.
BLOCKED_LABELS = ["blocked", "on hold", "impediment", "flagged"]
IN_PROGRESS_LABELS = ["in progress", "wip", "doing"]

CUSTOMER_LABELS = ["customer", "customer-facing", "customer-request", "customer request",
                   "feature", "enhancement", "improvement", "bug", "ux", "ui", "enterprise",
                   "sales", "integration", "api"]
INTERNAL_LABELS = ["internal", "tech-debt", "tech debt", "chore", "infra", "infrastructure",
                   "refactor", "ci", "test", "tests", "dependencies", "ops", "security-internal",
                   "spike", "docs-internal"]
CUSTOMER_TYPES = ["story", "bug", "feature", "improvement"]
RISK_LABELS = ["risk", "at-risk", "at risk", "escalation", "customer-escalation"]

# The risk lexicon for chat messages: phrase -> weight. A message is a signal at weight >= 2.
RISK_TERMS: dict[str, int] = {
    "at risk": 2, "won't make": 3, "wont make": 3, "not going to make": 3, "will slip": 3,
    "slipping": 2, "slipped": 2, "slip": 1, "blocked": 2, "blocker": 2, "outage": 3,
    "incident": 2, "escalation": 2, "escalated": 2, "delay": 1, "delayed": 2, "behind": 1,
    "concern": 1, "concerned": 1, "worried": 1, "risk": 1, "churn": 1, "security review": 1,
    "legal review": 1, "waiting on": 1, "dependency": 1, "rollback": 2, "rolled back": 2,
    "sev1": 3, "sev2": 2, "p0": 2, "deadline": 1, "renewal": 1,
}
NEGATIONS = ["not blocked", "no longer blocked", "unblocked", "no risk", "not at risk",
             "no blockers", "no blocker", "back on track", "resolved", "no concern"]


@dataclass
class Config:
    status_words: dict[str, str] = field(default_factory=lambda: dict(STATUS_WORDS))
    blocked_labels: list[str] = field(default_factory=lambda: list(BLOCKED_LABELS))
    in_progress_labels: list[str] = field(default_factory=lambda: list(IN_PROGRESS_LABELS))
    customer_labels: list[str] = field(default_factory=lambda: list(CUSTOMER_LABELS))
    internal_labels: list[str] = field(default_factory=lambda: list(INTERNAL_LABELS))
    customer_types: list[str] = field(default_factory=lambda: list(CUSTOMER_TYPES))
    risk_labels: list[str] = field(default_factory=lambda: list(RISK_LABELS))
    risk_terms: dict[str, int] = field(default_factory=lambda: dict(RISK_TERMS))
    negations: list[str] = field(default_factory=lambda: list(NEGATIONS))
    # Workstream name -> aliases (project, epic, milestone, component or label values).
    workstreams: dict[str, list[str]] = field(default_factory=dict)
    channels: dict[str, str] = field(default_factory=dict)  # "proj-sso" -> "Enterprise SSO"
    targets: dict[str, str] = field(default_factory=dict)  # workstream -> YYYY-MM-DD
    red_at: int = 5
    amber_at: int = 2
    stale_days: int = 7
    scope_growth: float = 0.3
    signal_min_weight: int = 2

    def workstream_for(self, *candidates: str) -> str:
        """Map raw project/epic/milestone/label values to a configured workstream name."""
        for raw in candidates:
            value = " ".join(str(raw or "").split())
            if not value:
                continue
            low = value.lower()
            for name, aliases in self.workstreams.items():
                if low == name.lower() or low in (a.lower() for a in aliases):
                    return name
        for raw in candidates:
            value = " ".join(str(raw or "").split())
            if value:
                return value
        return ""


_LIST_KEYS = ("blocked_labels", "in_progress_labels", "customer_labels", "internal_labels",
              "customer_types", "risk_labels", "negations")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ConfigError(ValueError):
    pass


def load_config(path: str | Path | None) -> Config:
    """Read ``statusd.json``; unknown keys are rejected so typos do not pass silently."""
    cfg = Config()
    if not path:
        return cfg
    p = Path(path)
    if p.stat().st_size > MAX_CONFIG_BYTES:
        raise ConfigError(f"{p}: config larger than 1 MiB")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ConfigError(f"{p}: not valid JSON ({exc})") from None
    if not isinstance(data, dict):
        raise ConfigError(f"{p}: expected a JSON object")
    return apply_config(cfg, data, str(p))


def apply_config(cfg: Config, data: dict, where: str = "config") -> Config:
    known = set(Config.__dataclass_fields__)
    for key, value in data.items():
        if key.startswith("$") or key == "comment":
            continue
        if key not in known:
            raise ConfigError(f"{where}: unknown key {key!r}")
        if key in _LIST_KEYS:
            _check(isinstance(value, list) and all(isinstance(v, str) for v in value), where, key)
            setattr(cfg, key, [v.lower() for v in value])
        elif key == "status_words":
            _check(isinstance(value, dict), where, key)
            for word, state in value.items():
                _check(state in ("todo", "in_progress", "blocked", "done", "cancelled"),
                       where, f"status_words.{word}")
                cfg.status_words[str(word).lower()] = state
        elif key == "risk_terms":
            _check(isinstance(value, dict), where, key)
            for term, weight in value.items():
                _check(isinstance(weight, int) and 0 <= weight <= 5, where, f"risk_terms.{term}")
                cfg.risk_terms[str(term).lower()] = weight
        elif key == "workstreams":
            _check(isinstance(value, dict) and all(isinstance(v, list) for v in value.values()),
                   where, key)
            cfg.workstreams = {str(k): [str(a) for a in v] for k, v in value.items()}
        elif key in ("channels", "targets"):
            _check(isinstance(value, dict), where, key)
            clean = {str(k).lstrip("#"): str(v) for k, v in value.items()}
            if key == "targets":
                for k, v in clean.items():
                    _check(bool(_DATE.match(v)), where, f"targets.{k} (use YYYY-MM-DD)")
            setattr(cfg, key, clean)
        elif key in ("red_at", "amber_at", "stale_days", "signal_min_weight"):
            _check(isinstance(value, int) and 0 < value < 1000, where, key)
            setattr(cfg, key, value)
        elif key == "scope_growth":
            _check(isinstance(value, (int, float)) and 0 < value < 10, where, key)
            cfg.scope_growth = float(value)
    if cfg.amber_at >= cfg.red_at:
        raise ConfigError(f"{where}: amber_at must be lower than red_at")
    return cfg


def _check(ok: bool, where: str, key: str) -> None:
    if not ok:
        raise ConfigError(f"{where}: invalid value for {key}")
