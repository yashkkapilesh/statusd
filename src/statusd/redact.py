"""Redaction of personal data before anything is rendered or sent.

Emails and phone numbers in Slack excerpts are always masked unless ``--no-redact``.
``--redact`` also drops assignees and Slack user names. ``--redact-names "Acme,Priya"``
masks those words everywhere (titles, messages, reasons).
"""

from __future__ import annotations

import re

from statusd.models import Snapshot

EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
PHONE = re.compile(r"(?<![\w#])\+?\d[\d\s().-]{7,}\d(?!\w)")


class Redactor:
    def __init__(self, contact: bool = True, people: bool = False,
                 names: list[str] | None = None) -> None:
        self.contact = contact
        self.people = people
        self.names = [n.strip() for n in (names or []) if n.strip()]
        self._names = (re.compile(r"(?<!\w)(?:" + "|".join(re.escape(n) for n in self.names)
                                  + r")(?!\w)", re.IGNORECASE) if self.names else None)

    def text(self, value: str) -> str:
        if not value:
            return value
        if self.contact:
            value = EMAIL.sub("[email]", value)
            value = PHONE.sub(lambda m: "[phone]" if sum(c.isdigit() for c in m.group(0)) >= 9
                              else m.group(0), value)
        if self._names:
            value = self._names.sub("[name]", value)
        return value

    def snapshot(self, snap: Snapshot) -> None:
        for m in snap.messages:
            m.text = self.text(m.text)
            m.user = "" if self.people else self.text(m.user)
        for item in snap.items.values():
            if self._names:
                item.title = self._names.sub("[name]", item.title)
                item.blocker = self._names.sub("[name]", item.blocker)
            if self.people:
                item.assignee = ""
            elif self._names:
                item.assignee = self._names.sub("[name]", item.assignee)
