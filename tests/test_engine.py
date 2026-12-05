from helpers import item, run, snap
from statusd.config import Config
from statusd.diff import _risk_weight, item_changes
from statusd.models import Message


def kinds(changes):
    return [c.kind for c in changes]


def test_status_transitions():
    assert kinds(item_changes(item("A-1", "in_progress"), item("A-1", "done"))) == ["shipped"]
    assert kinds(item_changes(item("A-1", "todo"), item("A-1", "in_progress"))) == ["started"]
    assert kinds(item_changes(item("A-1", "done"), item("A-1", "todo"))) == ["reopened"]
    assert kinds(item_changes(item("A-1", "todo"), item("A-1", "cancelled"))) == ["descoped"]
    assert kinds(item_changes(item("A-1", "blocked"), item("A-1", "in_progress"))) == ["unblocked"]
    assert kinds(item_changes(item("A-1", "in_progress"), None)) == ["descoped"]
    assert kinds(item_changes(item("A-1", "done"), None)) == []  # archived after shipping


def test_new_items_count_as_added_and_their_state():
    assert kinds(item_changes(None, item("A-2", "done"))) == ["added", "shipped"]
    assert kinds(item_changes(None, item("A-2", "blocked"))) == ["added", "blocked"]


def test_slip_and_reprioritise_detail():
    b = item("A-1", "in_progress", due="2026-12-02", priority="medium")
    a = item("A-1", "blocked", due="2026-12-16", priority="urgent", blocker="vendor")
    ch = {c.kind: c for c in item_changes(b, a)}
    assert set(ch) == {"blocked", "slipped", "reprioritised"}
    assert ch["slipped"].detail == "due 2 Dec → 16 Dec (+14 days)"
    assert ch["reprioritised"].detail.endswith("(up)")
    assert ch["blocked"].detail == "vendor"


def test_risk_lexicon_weights_and_negation():
    cfg = Config()
    w, terms = _risk_weight("The pilot is at risk, we won't make the 15th", cfg)
    assert w == 5 and "at risk" in terms and "risk" not in terms  # longest phrase wins
    assert _risk_weight("SCIM is not blocked anymore and shipped", cfg)[0] == 0
    assert _risk_weight("Lunch is at noon", cfg)[0] == 0


def test_signals_only_inside_the_week_and_mapped_to_workstreams():
    msgs = [Message("proj-x", "2026-11-20", "Alpha is at risk"),  # before last snapshot
            Message("proj-x", "2026-11-27", "A-1 is blocked by the vendor"),
            Message("random", "2026-11-27", "Beta launch slipping, escalated by a customer")]
    last = snap("2026-11-23", item("A-1", "todo"))
    this = snap("2026-11-30", item("A-1", "todo"), item("B-1", "todo", ws="Beta"), messages=msgs)
    d = run(last, this)
    assert [(s.workstream, s.date) for s in d.signals] == [("Alpha", "2026-11-27"),
                                                          ("Beta", "2026-11-27")]


def test_new_risk_label_is_a_signal():
    d = run(snap("2026-11-23", item("A-1", labels=[])),
            snap("2026-11-30", item("A-1", labels=["at-risk"])))
    assert len(d.signals) == 1 and d.signals[0].where == "Linear A-1"


def test_prs_fold_into_their_ticket_and_disagreements_are_found():
    pr_b = item("web#9", "in_progress", source="github", kind="pr", refs=["A-1"])
    pr_a = item("web#9", "done", source="github", kind="pr", refs=["A-1"], merged="2026-11-28",
                status="Merged")
    d = run(snap("2026-11-23", item("A-1", "in_progress"), pr_b),
            snap("2026-11-30", item("A-1", "in_progress", status="In Review"), pr_a))
    assert d.changes == []  # the merged PR is not a second "shipped"
    assert d.disagreements[0].message == (
        "A-1 is still “In Review” in Linear, but PR web#9 merged on 28 Nov.")


def test_overdue_and_stalled():
    this = snap("2026-11-30", item("A-1", "todo", due="2026-11-27"),
                item("A-2", "in_progress", updated="2026-11-18"),
                item("A-3", "in_progress", updated="2026-11-28"))
    d = run(snap("2026-11-23", *this.items.values()), this)
    assert [i.key for i in d.overdue] == ["A-1"]
    assert [i.key for i in d.stalled] == ["A-2"]


def test_same_input_same_output():
    from helpers import LAST, THIS
    from statusd.config import load_config
    from statusd.engine import run as run_paths
    from statusd.render.jsonout import render_json
    cfg = load_config(LAST.parents[1] / "statusd.json")
    a = render_json(run_paths([LAST], [THIS], cfg))
    b = render_json(run_paths([LAST], [THIS], load_config(LAST.parents[1] / "statusd.json")))
    assert a == b
