"""Optional network adapters, tested with recorded fixtures (never real network)."""

import json

import pytest

from helpers import LAST, THIS
from statusd import llm, slack
from statusd.config import load_config
from statusd.engine import run as run_paths


def example():
    return run_paths([LAST], [THIS], load_config(LAST.parents[1] / "statusd.json"))


def test_slack_post_uses_https_and_the_payload():
    seen = {}

    def transport(url, data):
        seen["url"], seen["body"] = url, json.loads(data)
        return 200

    d = example()
    assert slack.post("https://hooks.slack.com/services/T/B/X", slack.payload(d), transport) == 200
    assert seen["body"]["blocks"][1]["text"]["text"].startswith("Red: 9 shipped")
    with pytest.raises(slack.SlackError):
        slack.post("http://hooks.slack.com/x", {}, transport)


def test_slack_payload_escapes_mrkdwn():
    d = example()
    d.registers.exec[1] = "a <b> & c"
    assert "a &lt;b&gt; &amp; c" in slack.payload(d)["blocks"][1]["text"]["text"]


def _anthropic_reply(obj):
    return lambda url, headers, body: {"content": [{"type": "text", "text": json.dumps(obj)}]}


def test_llm_polish_applied_when_numbers_survive(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    d = example()
    reply = llm.draft(d)
    reply["exec"][1] = reply["exec"][1].replace("Shipped:", "This week we shipped")
    note = llm.polish(d, "anthropic", transport=_anthropic_reply(reply))
    assert "applied" in note and d.registers.exec[1].startswith("This week we shipped")
    assert d.registers.polished_by.startswith("anthropic")
    assert d.rag == "red"  # the signal is never touched


def test_llm_polish_rejected_when_a_number_changes(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    d = example()
    reply = llm.draft(d)
    reply["exec"][0] = reply["exec"][0].replace("9 shipped", "12 shipped")
    before = list(d.registers.exec)
    note = llm.polish(d, "anthropic", transport=_anthropic_reply(reply))
    assert "discarded" in note and d.registers.exec == before


def test_llm_sends_only_the_generated_update(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    sent = {}

    def transport(url, headers, body):
        sent.update(url=url, body=body)
        return {"content": [{"type": "text", "text": "no json"}]}

    d = example()
    llm.polish(d, "anthropic", transport=transport)
    prompt = sent["body"]["messages"][0]["content"]
    assert sent["url"].startswith("https://")
    assert json.loads(prompt) == llm.draft(d)
    assert "jira.csv" not in prompt  # no file names
    assert "Reported by three enterprise workspaces" not in prompt  # no raw ticket bodies


def test_llm_refuses_plain_http_remote():
    with pytest.raises(llm.LLMError):
        llm._check_url("http://example.com/v1")
    llm._check_url("http://localhost:11434/api/chat")


def test_llm_needs_a_provider(monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OLLAMA_HOST"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(llm.LLMError):
        llm.polish(example(), None)
