"""Slack export: a workspace export folder (``channel/YYYY-MM-DD.json``) or one JSON file.

Only message text, channel and date are kept. Messages feed the risk lexicon; they are never
sent anywhere, and ``--redact`` masks emails, phone numbers and listed names in excerpts.
"""

from __future__ import annotations

from typing import Any

from statusd.fmt import clean
from statusd.models import Message
from statusd.sources.common import epoch_date

NAME = "slack"
MAX_TEXT = 2000


def looks_like(data: Any) -> bool:
    if isinstance(data, dict) and isinstance(data.get("messages"), list):
        return True
    return (isinstance(data, list) and bool(data) and isinstance(data[0], dict)
            and "ts" in data[0] and ("text" in data[0] or "type" in data[0]))


def parse(data: Any, channel: str) -> list[Message]:
    if isinstance(data, dict):
        channel = str(data.get("channel") or channel)
        data = data.get("messages", [])
    out = []
    for m in data if isinstance(data, list) else []:
        if not isinstance(m, dict) or m.get("subtype") in ("channel_join", "bot_message"):
            continue
        text = " ".join(clean(m.get("text", "")).split())[:MAX_TEXT]
        if not text:
            continue
        profile = m.get("user_profile") if isinstance(m.get("user_profile"), dict) else {}
        out.append(Message(channel=str(m.get("channel") or channel).lstrip("#"),
                           date=epoch_date(m.get("ts")), text=text,
                           user=clean(profile.get("real_name") or m.get("user") or "")[:80]))
    return out
