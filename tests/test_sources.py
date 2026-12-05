import json

import pytest

from helpers import LAST, THIS
from statusd.config import Config, load_config
from statusd.sources import github, jira, linear, load_snapshot, snapshot_to_dict
from statusd.sources.common import find_refs, norm_priority, norm_state, read_csv, to_date


@pytest.mark.parametrize("raw,expected", [
    ("2026-11-26T14:03:11.000Z", "2026-11-26"),
    ("27/Nov/26 4:12 PM", "2026-11-27"),
    ("02/Dec/2026", "2026-12-02"),
    ("Dec 2, 2026", "2026-12-02"),
    ("Wed Dec 02 2026 10:00:00 GMT+0000", "2026-12-02"),
    ("2 December 2026", "2026-12-02"),
    ("not a date", ""),
    ("2026-02-30", ""),
])
def test_to_date_handles_tool_formats(raw, expected):
    assert to_date(raw) == expected


def test_priorities_from_every_tool_normalise():
    assert [norm_priority(p) for p in ("Urgent", "Highest", "P1", "priority: high", "Medium",
                                       "Minor", "No priority")] == [
        "urgent", "urgent", "high", "high", "medium", "low", "none"]


def test_states_map_status_words_and_labels():
    cfg = Config()
    assert norm_state("In Review", [], cfg) == "in_progress"
    assert norm_state("Selected for Development", [], cfg) == "todo"
    assert norm_state("Won't Do", [], cfg) == "cancelled"
    assert norm_state("Deployed to prod", [], cfg) == "done"  # fuzzy fallback
    assert norm_state("In Progress", ["Blocked"], cfg) == "blocked"
    assert norm_state("In Progress", [], cfg, flagged=True) == "blocked"
    assert norm_state("Done", ["blocked"], cfg) == "done"  # finished work is never blocked


def test_jira_repeated_label_columns_are_kept():
    rows = read_csv("Summary,Issue key,Status,Labels,Labels\nX,PLAT-1,To Do,a,b\n")
    items = jira.parse(rows, Config())
    assert items[0].labels == ["a", "b"]


def test_jira_flagged_and_blocker_reason():
    text = ("Summary,Issue key,Status,Priority,Due date,Custom field (Flagged),Description,"
            "Parent summary\nSAML,PLAT-9,In Progress,High,02/Dec/26,Impediment,"
            "Blocked by: vendor review.,Enterprise SSO\n")
    it = jira.parse(read_csv(text), Config())[0]
    assert (it.state, it.blocker, it.due, it.workstream, it.priority) == (
        "blocked", "vendor review", "2026-12-02", "Enterprise SSO", "high")


def test_linear_csv_detected_and_parsed():
    text = ("ID,Team,Title,Status,Priority,Project,Labels,Due Date,Updated\n"
            "ENG-1,Core,Ship it,In Review,Urgent,Bulk export,\"Feature, UX\",2026-12-01,"
            "2026-11-20T10:00:00.000Z\n")
    rows = read_csv(text)
    assert linear.looks_like(set(rows[0])) and not jira.looks_like(set(rows[0]))
    it = linear.parse(rows, Config())[0]
    assert it.labels == ["Feature", "UX"] and it.state == "in_progress" and it.updated == "2026-11-20"


def test_github_gh_cli_and_rest_shapes():
    cfg = Config()
    gh = [{"number": 5, "title": "feat: x (ENG-12)", "state": "MERGED", "isDraft": False,
           "mergedAt": "2026-11-25T10:00:00Z", "labels": [{"name": "area: Mobile"}],
           "url": "https://github.com/acme/app/pull/5", "headRefName": "eng-13-more"}]
    rest = [{"number": 7, "title": "Bug", "state": "closed", "state_reason": "not_planned",
             "labels": [], "html_url": "https://github.com/acme/app/issues/7",
             "milestone": {"title": "Beta", "due_on": "2026-12-22T08:00:00Z"}}]
    pr = github.parse(gh, cfg)[0]
    issue = github.parse(rest, cfg)[0]
    assert (pr.key, pr.kind, pr.state, pr.merged, pr.workstream) == (
        "app#5", "pr", "done", "2026-11-25", "Mobile")
    assert pr.refs == ["ENG-12", "ENG-13"]
    assert (issue.state, issue.workstream, issue.due) == ("cancelled", "Beta", "2026-12-22")


def test_find_refs_ignores_own_key():
    assert find_refs("ENG-1 fixes ENG-2 and ENG-2", own="ENG-1") == ["ENG-2"]


def test_example_snapshot_loads_every_source():
    cfg = load_config(LAST.parents[1] / "statusd.json")
    s = load_snapshot([THIS], cfg)
    assert s.as_of == "2026-11-30"  # from the folder name
    kinds = {line.split(":")[0] for line in s.sources}
    assert kinds == {"github", "jira", "linear", "slack"}
    assert len(s.messages) == 8 and not s.warnings
    # a PR that references ENG-142 inherits its workstream
    assert s.items["github:web#481"].workstream == "Bulk export"


def test_snapshot_round_trip(tmp_path):
    cfg = Config()
    s = load_snapshot([THIS], cfg)
    p = tmp_path / "snap.json"
    p.write_text(json.dumps(snapshot_to_dict(s)))
    again = load_snapshot([p], cfg)
    assert again.as_of == s.as_of and set(again.items) == set(s.items)
    assert len(again.messages) == len(s.messages)


def test_unrecognised_files_warn_instead_of_crashing(tmp_path):
    (tmp_path / "x.csv").write_text("a,b\n1,2\n")
    (tmp_path / "y.json").write_text("{not json")
    s = load_snapshot([tmp_path], Config(), as_of="2026-11-30")
    assert len(s.warnings) == 2 and not s.items
