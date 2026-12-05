import json

import pytest

from helpers import LAST, ROOT, THIS
from statusd.cli import main
from statusd.config import Config, ConfigError, apply_config
from statusd.redact import Redactor

CFG = str(ROOT / "examples" / "statusd.json")


def test_demo_runs_keyless(capsys):
    assert main(["demo", "--no-color"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[2] == "Enterprise SSO is red; 9 items shipped this week"


def test_diff_out_dir_writes_every_artifact(tmp_path):
    assert main(["diff", str(LAST), str(THIS), "-c", CFG, "--out-dir", str(tmp_path), "-q"]) == 0
    names = sorted(p.name for p in tmp_path.iterdir())
    assert names == ["badge.md", "card.svg", "diff.json", "report.html", "slack.json",
                     "update.md", "update.txt"]


def test_fail_on_gates_ci(capsys):
    assert main(["demo", "-q", "--fail-on", "red"]) == 1
    assert main(["demo", "-q", "--fail-on", "amber"]) == 1
    assert "gate failed" in capsys.readouterr().err


def test_missing_input_is_a_usage_error(capsys):
    assert main(["diff", "nope-last", "nope-this"]) == 2
    assert "no such file" in capsys.readouterr().err


def test_contact_details_masked_by_default(capsys):
    main(["demo", "-f", "json"])
    data = capsys.readouterr().out
    assert "acme.example" not in data and "[email]" in data and "[phone]" in data
    main(["demo", "-f", "json", "--no-redact"])
    assert "jo.ellis@acme.example" in capsys.readouterr().out


def test_redact_names_and_people(capsys):
    main(["demo", "-f", "json", "--redact", "--redact-names", "Acme,Okta"])
    data = json.loads(capsys.readouterr().out)
    blob = json.dumps(data)
    assert "Acme" not in blob and "Okta" not in blob and "[name]" in blob
    assert all(c["item"]["assignee"] == "" for c in data["changes"])


def test_redactor_keeps_short_numbers():
    r = Redactor()
    assert r.text("call +1 415 555 0134 about mobile#230 on 27 Nov") == \
        "call [phone] about mobile#230 on 27 Nov"


def test_snapshot_command_round_trips(tmp_path, capsys):
    snap = tmp_path / "s.json"
    assert main(["snapshot", str(THIS), "-o", str(snap)]) == 0
    assert json.loads(snap.read_text())["as_of"] == "2026-11-30"
    assert main(["diff", str(LAST), str(snap), "-c", CFG, "-f", "badge"]) == 0
    assert "status-red" in capsys.readouterr().out


def test_config_rejects_typos_and_bad_values():
    with pytest.raises(ConfigError):
        apply_config(Config(), {"workstream": {}})
    with pytest.raises(ConfigError):
        apply_config(Config(), {"targets": {"SSO": "next week"}})
    with pytest.raises(ConfigError):
        apply_config(Config(), {"red_at": 2, "amber_at": 3})


def test_slack_preview_sends_nothing(capsys):
    assert main(["demo", "-f", "slack"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["blocks"][0]["type"] == "header"
    assert payload["text"].startswith("Red: Enterprise SSO is red")


def test_post_slack_requires_a_webhook(capsys, monkeypatch):
    monkeypatch.delenv("STATUSD_SLACK_WEBHOOK", raising=False)
    assert main(["demo", "-q", "--post-slack"]) == 2


def test_committed_examples_are_up_to_date(tmp_path):
    out = tmp_path / "out"
    assert main(["diff", str(LAST), str(THIS), "-c", CFG, "--out-dir", str(out), "-q"]) == 0
    committed = ROOT / "examples" / "output"
    for name in ("report.html", "card.svg", "update.md", "diff.json", "slack.json"):
        fresh = (out / name).read_text().replace(str(LAST.parent) + "/", "")
        assert fresh == (committed / name).read_text(), f"regenerate examples/output/{name}"


def test_sources_command_lists_detected_exports(capsys):
    assert main(["sources", str(THIS)]) == 0
    out = capsys.readouterr().out
    assert "as of 2026-11-30" in out and "jira: jira.csv (9 items)" in out


def test_empty_snapshots_render_every_format(tmp_path, capsys):
    a, b = tmp_path / "2026-11-23", tmp_path / "2026-11-30"
    a.mkdir()
    b.mkdir()
    for fmt in ("text", "md", "json", "html", "svg", "badge", "slack"):
        assert main(["diff", str(a), str(b), "-f", fmt]) == 0
    assert "No work items found" in capsys.readouterr().out
