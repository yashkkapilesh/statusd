"""Optional Slack incoming-webhook output. Never runs unless ``--post-slack`` is passed.

The payload is built deterministically from one register (exec by default) and can be
inspected with ``--format slack`` before anything is sent. HTTPS only, 20 s timeout; the
webhook URL comes from ``--slack-webhook`` or the ``STATUSD_SLACK_WEBHOOK`` env var and is
never written to disk or printed.
"""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

from statusd import story
from statusd.models import RAG_WORD, Diff

TIMEOUT = 20
MAX_BLOCK = 2900  # Slack's section text limit is 3000 characters
Transport = Callable[[str, bytes], int]


class SlackError(RuntimeError):
    pass


def _mrkdwn(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def payload(diff: Diff, register: str = "exec") -> dict[str, Any]:
    regs = diff.registers
    if register == "eng":
        body = "\n\n".join(f"*{_mrkdwn(h)}*\n" + "\n".join(f"• {_mrkdwn(b)}" for b in bs)
                           for h, bs in regs.eng)
    elif register == "cs":
        body = "\n\n".join(f"*{_mrkdwn(h)}*\n" + "\n".join(f"• {_mrkdwn(b)}" for b in bs)
                           for h, bs in regs.cs)
    else:
        body = "\n".join(_mrkdwn(line) for line in regs.exec)
    chunks = [body[i:i + MAX_BLOCK] for i in range(0, len(body), MAX_BLOCK)][:10] or [""]
    title = f"{RAG_WORD[diff.rag]}: {story.finding(diff)}"
    blocks: list[dict[str, Any]] = [
        {"type": "header", "text": {"type": "plain_text", "text": title[:150]}},
        *({"type": "section", "text": {"type": "mrkdwn", "text": c}} for c in chunks),
        {"type": "context", "elements": [{"type": "mrkdwn", "text": _mrkdwn(
            f"statusd, {story.period(diff)}. Same exports in, same update out.")}]},
    ]
    return {"text": title, "blocks": blocks}


def check_url(url: str) -> None:
    u = urlparse(url)
    if u.scheme != "https" or not u.hostname:
        raise SlackError("the Slack webhook must be an https:// URL")


def _post(url: str, data: bytes) -> int:
    req = urllib.request.Request(url, data=data, method="POST",  # noqa: S310 (https checked)
                                 headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310
            return int(resp.status)
    except Exception as exc:  # never echo the URL: it is a secret
        raise SlackError(f"Slack webhook request failed: {type(exc).__name__}") from None


def post(url: str, body: dict[str, Any], transport: Transport | None = None) -> int:
    check_url(url)
    status = (transport or _post)(url, json.dumps(body).encode("utf-8"))
    if status >= 300:
        raise SlackError(f"Slack webhook answered HTTP {status}")
    return status
