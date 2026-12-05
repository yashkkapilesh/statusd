from helpers import LAST, THIS, item, run, snap
from statusd.config import load_config
from statusd.engine import run as run_paths


def ws(d, name):
    return next(w for w in d.workstreams if w.name == name)


def test_green_when_nothing_fires():
    d = run(snap("2026-11-23", item("A-1", "todo"), item("A-2", "in_progress")),
            snap("2026-11-30", item("A-1", "in_progress"), item("A-2", "done")))
    assert d.rag == "green" and ws(d, "Alpha").points == 0


def test_newly_blocked_high_priority_scores_three():
    d = run(snap("2026-11-23", item("A-1", "in_progress", priority="high")),
            snap("2026-11-30", item("A-1", "blocked", priority="high")))
    w = ws(d, "Alpha")
    assert w.reasons[0].rule == "newly-blocked" and w.reasons[0].points == 3
    # +3 newly blocked, +1 no progress (nothing shipped or started)
    assert w.points == 4


def test_thresholds_are_configurable():
    last = snap("2026-11-23", item("A-1", "in_progress", priority="high"))
    this = snap("2026-11-30", item("A-1", "blocked", priority="high"))
    assert run(last, this, red_at=4, amber_at=2).rag == "red"


def test_target_missed_and_at_risk_forecast():
    from statusd.config import Config
    cfg = Config(targets={"Alpha": "2026-11-25"})
    d = run(snap("2026-11-23", item("A-1", "todo")), snap("2026-11-30", item("A-1", "todo")), cfg)
    assert ws(d, "Alpha").reasons[0].rule == "target-missed"
    cfg = Config(targets={"Alpha": "2026-12-10"})
    many = [item(f"A-{i}", "todo") for i in range(2, 8)]
    d = run(snap("2026-11-23", item("A-1", "in_progress"), *many),
            snap("2026-11-30", item("A-1", "done"), *many), cfg)
    w = ws(d, "Alpha")
    assert w.forecast == "2027-01-11"  # 6 open at 1 a week = 42 days
    assert any(r.rule == "target-at-risk" for r in w.reasons)


def test_scope_growth_needs_two_items_and_thirty_percent():
    base = [item(f"A-{i}", "in_progress") for i in range(1, 5)]
    d = run(snap("2026-11-23", *base), snap("2026-11-30", *base, item("A-8"), item("A-9")))
    assert any(r.rule == "scope-growth" for r in ws(d, "Alpha").reasons)
    d = run(snap("2026-11-23", *base), snap("2026-11-30", *base, item("A-8")))
    assert not any(r.rule == "scope-growth" for r in ws(d, "Alpha").reasons)


def test_example_signals_match_the_story():
    d = run_paths([LAST], [THIS], load_config(LAST.parents[1] / "statusd.json"))
    flags = {w.name: (w.rag, w.points) for w in d.workstreams}
    assert flags == {"Enterprise SSO": ("red", 10), "Mobile offline mode": ("amber", 4),
                     "Usage-based billing": ("amber", 3), "Bulk export": ("green", 0),
                     "Onboarding checklist": ("green", 0)}
    assert d.rag == "red"
    assert d.workstreams[0].name == "Enterprise SSO"  # worst first


def test_every_point_has_a_reason():
    d = run_paths([LAST], [THIS], load_config(LAST.parents[1] / "statusd.json"))
    for w in d.workstreams:
        assert w.points == sum(r.points for r in w.reasons)
        assert all(r.text and r.short for r in w.reasons)
