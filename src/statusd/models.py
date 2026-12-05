"""Plain data types shared by the sources, the diff engine and the renderers."""

from __future__ import annotations

from dataclasses import dataclass, field

# Normalised workflow states. Every tool's status vocabulary maps onto these.
TODO = "todo"
IN_PROGRESS = "in_progress"
BLOCKED = "blocked"
DONE = "done"
CANCELLED = "cancelled"
STATES = (TODO, IN_PROGRESS, BLOCKED, DONE, CANCELLED)
OPEN_STATES = (TODO, IN_PROGRESS, BLOCKED)

# Change kinds, in the order a status update reports them.
SHIPPED = "shipped"
STARTED = "started"
NEWLY_BLOCKED = "blocked"
UNBLOCKED = "unblocked"
SLIPPED = "slipped"
ADDED = "added"
DESCOPED = "descoped"
REOPENED = "reopened"
REPRIORITISED = "reprioritised"
CHANGE_KINDS = (SHIPPED, STARTED, NEWLY_BLOCKED, UNBLOCKED, SLIPPED, ADDED, DESCOPED, REOPENED,
                REPRIORITISED)
CHANGE_LABELS = {
    SHIPPED: "Shipped", STARTED: "Started", NEWLY_BLOCKED: "Newly blocked",
    UNBLOCKED: "Unblocked", SLIPPED: "Slipped", ADDED: "Added", DESCOPED: "Descoped",
    REOPENED: "Reopened", REPRIORITISED: "Reprioritised",
}

RED, AMBER, GREEN = "red", "amber", "green"
RAG_ORDER = {RED: 0, AMBER: 1, GREEN: 2}
RAG_WORD = {RED: "Red", AMBER: "Amber", GREEN: "Green"}

PRIORITY_RANK = {"urgent": 0, "high": 1, "medium": 2, "low": 3, "none": 4}


@dataclass
class Item:
    """One ticket, issue or pull request at one point in time."""

    source: str  # github | linear | jira
    key: str  # ENG-142, PLAT-31, #318
    title: str
    status: str  # the tool's own status word, e.g. "In Review"
    state: str  # one of STATES
    kind: str = "issue"  # issue | pr
    workstream: str = ""
    priority: str = "none"
    assignee: str = ""
    labels: list[str] = field(default_factory=list)
    issue_type: str = ""
    due: str = ""  # YYYY-MM-DD
    updated: str = ""  # YYYY-MM-DD
    url: str = ""
    estimate: float | None = None
    refs: list[str] = field(default_factory=list)  # keys of items in other tools
    blocker: str = ""  # why it is blocked, when the export says
    merged: str = ""  # PRs: merge date
    customer_facing: bool = False

    @property
    def uid(self) -> str:
        return f"{self.source}:{self.key}"

    @property
    def is_open(self) -> bool:
        return self.state in OPEN_STATES


@dataclass
class Message:
    """One chat message (Slack export) that may carry a risk signal."""

    channel: str
    date: str
    text: str
    user: str = ""


@dataclass
class Snapshot:
    as_of: str  # YYYY-MM-DD
    items: dict[str, Item] = field(default_factory=dict)  # uid -> Item
    messages: list[Message] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)  # "linear: linear.csv (18 issues)"
    warnings: list[str] = field(default_factory=list)


@dataclass
class Change:
    kind: str
    item: Item
    before: Item | None = None
    detail: str = ""  # e.g. "due 2 Dec -> 16 Dec (+14 days)"


@dataclass
class Signal:
    """A risk raised in chat, or a risk label newly added to an item."""

    workstream: str
    where: str  # "#proj-sso" or "jira: PLAT-31"
    date: str
    text: str
    terms: list[str] = field(default_factory=list)
    weight: int = 0


@dataclass
class Disagreement:
    item: Item
    other: Item
    message: str


@dataclass
class Reason:
    points: int
    text: str
    rule: str
    short: str = ""  # a clause for the exec line, e.g. "PLAT-204 is newly blocked"


@dataclass
class Workstream:
    name: str
    rag: str = GREEN
    points: int = 0
    reasons: list[Reason] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)  # state -> items now
    changes: dict[str, int] = field(default_factory=dict)  # change kind -> count
    target: str = ""
    forecast: str = ""  # YYYY-MM-DD estimated finish at this week's pace
    sources: list[str] = field(default_factory=list)

    @property
    def open(self) -> int:
        return sum(self.counts.get(s, 0) for s in OPEN_STATES)

    @property
    def total(self) -> int:
        return sum(self.counts.values())


@dataclass
class Registers:
    exec: list[str] = field(default_factory=list)  # exactly three lines
    eng: list[tuple[str, list[str]]] = field(default_factory=list)  # (heading, bullets)
    cs: list[tuple[str, list[str]]] = field(default_factory=list)
    polished_by: str = ""  # set when an optional LLM pass rewrote the wording


@dataclass
class Diff:
    last: Snapshot
    this: Snapshot
    changes: list[Change] = field(default_factory=list)
    overdue: list[Item] = field(default_factory=list)
    stalled: list[Item] = field(default_factory=list)
    signals: list[Signal] = field(default_factory=list)
    disagreements: list[Disagreement] = field(default_factory=list)
    workstreams: list[Workstream] = field(default_factory=list)
    rag: str = GREEN
    registers: Registers = field(default_factory=Registers)
    notes: list[str] = field(default_factory=list)

    def of(self, kind: str) -> list[Change]:
        return [c for c in self.changes if c.kind == kind]

    def count(self, kind: str) -> int:
        return sum(1 for c in self.changes if c.kind == kind)

    @property
    def days(self) -> int:
        from statusd.fmt import parse_date

        a, b = parse_date(self.last.as_of), parse_date(self.this.as_of)
        return (b - a).days if a and b else 7
