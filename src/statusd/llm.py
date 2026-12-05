"""Optional bring-your-own-key polish of the three registers (``--llm``). Off by default.

What is sent: only the generated register text (exec lines, engineering and sales/CS
bullets) after redaction. Raw exports, Slack messages beyond the quoted excerpts, file names
and the signal computation are never sent. ``--llm-dry-run`` prints the exact payload.

The model may only reword. Every number in its reply must already appear in the draft and
every number in the draft must survive, otherwise the polish is discarded and the
deterministic text is kept. The signal (red/amber/green) is never changed.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

from statusd.models import Diff

DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5-5"
TIMEOUT = 60
Transport = Callable[[str, dict[str, str], dict[str, Any]], dict[str, Any]]
_NUM = re.compile(r"\d+(?:[.,]\d+)?")

SYSTEM = (
    "You edit weekly status updates. Rewrite each line so it reads naturally for its audience, "
    "keeping every fact, ticket key, date and number exactly as given. Do not add facts. Keep "
    "the exec register to exactly three lines. Reply with ONLY JSON of the same shape you "
    'were given: {"exec": [...], "eng": [{"heading": "...", "bullets": [...]}], '
    '"cs": [{"heading": "...", "bullets": [...]}]}'
)


class LLMError(RuntimeError):
    pass


def detect_provider(explicit: str | None = None) -> str | None:
    if explicit and explicit != "auto":
        return explicit
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("OLLAMA_HOST"):
        return "ollama"
    return None


def draft(diff: Diff) -> dict[str, Any]:
    r = diff.registers
    return {"exec": list(r.exec),
            "eng": [{"heading": h, "bullets": list(b)} for h, b in r.eng],
            "cs": [{"heading": h, "bullets": list(b)} for h, b in r.cs]}


def build_prompt(diff: Diff) -> str:
    return json.dumps(draft(diff), ensure_ascii=False, indent=1)


def _check_url(url: str) -> None:
    u = urlparse(url)
    local = u.hostname in ("localhost", "127.0.0.1", "::1")
    if u.scheme != "https" and not (u.scheme == "http" and local):
        raise LLMError(f"refusing non-HTTPS endpoint {u.scheme}://{u.hostname} "
                       "(http is allowed for localhost only)")


def _http_post(url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
    _check_url(url)
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",  # noqa: S310
                                 headers={"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310
            return json.loads(resp.read(5 * 1024 * 1024).decode("utf-8"))
    except Exception as exc:  # never echo headers (keys)
        raise LLMError(f"LLM request failed: {type(exc).__name__}") from None


def request(provider: str, model: str | None, prompt: str,
            transport: Transport | None = None) -> tuple[str, str]:
    post = transport or _http_post
    if provider == "anthropic":
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise LLMError("ANTHROPIC_API_KEY is not set")
        model = model or os.environ.get("STATUSD_MODEL") or DEFAULT_ANTHROPIC_MODEL
        resp = post("https://api.anthropic.com/v1/messages",
                    {"x-api-key": key, "anthropic-version": "2023-06-01"},
                    {"model": model, "max_tokens": 4000, "system": SYSTEM,
                     "messages": [{"role": "user", "content": prompt}]})
        text = "".join(b.get("text", "") for b in resp.get("content", []) if isinstance(b, dict))
        return text, model
    if provider == "openai":
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise LLMError("OPENAI_API_KEY is not set")
        model = model or os.environ.get("STATUSD_MODEL") or os.environ.get("OPENAI_MODEL")
        if not model:
            raise LLMError("set --model, STATUSD_MODEL or OPENAI_MODEL for the openai provider")
        base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        resp = post(f"{base}/chat/completions", {"authorization": f"Bearer {key}"},
                    {"model": model, "temperature": 0,
                     "messages": [{"role": "system", "content": SYSTEM},
                                  {"role": "user", "content": prompt}]})
        return resp["choices"][0]["message"]["content"], model
    if provider == "ollama":
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        if "://" not in host:
            host = "http://" + host
        model = model or os.environ.get("STATUSD_MODEL") or os.environ.get("OLLAMA_MODEL")
        if not model:
            raise LLMError("set --model, STATUSD_MODEL or OLLAMA_MODEL for the ollama provider")
        resp = post(f"{host}/api/chat", {},
                    {"model": model, "stream": False, "options": {"temperature": 0},
                     "messages": [{"role": "system", "content": SYSTEM},
                                  {"role": "user", "content": prompt}]})
        return resp["message"]["content"], model
    raise LLMError(f"unknown provider: {provider}")


def _numbers(obj: Any) -> list[str]:
    return sorted(_NUM.findall(json.dumps(obj, ensure_ascii=False)))


def validate(original: dict[str, Any], reply: Any) -> bool:
    """The reply keeps the shape and exactly the same multiset of numbers."""
    if not isinstance(reply, dict):
        return False
    ex = reply.get("exec")
    if not (isinstance(ex, list) and len(ex) == 3 and all(isinstance(x, str) for x in ex)):
        return False
    for key in ("eng", "cs"):
        sec = reply.get(key)
        if not isinstance(sec, list) or len(sec) != len(original[key]):
            return False
        for s in sec:
            if not (isinstance(s, dict) and isinstance(s.get("heading"), str)
                    and isinstance(s.get("bullets"), list)
                    and all(isinstance(b, str) for b in s["bullets"])):
                return False
    return _numbers(original) == _numbers({k: reply[k] for k in ("exec", "eng", "cs")})


def parse_reply(text: str) -> Any:
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except ValueError:
        return None


def polish(diff: Diff, provider: str | None, model: str | None = None,
           transport: Transport | None = None) -> str:
    """Try to polish the registers in place. Returns a one-line note for the user."""
    provider = detect_provider(provider)
    if not provider:
        raise LLMError("--llm needs ANTHROPIC_API_KEY, OPENAI_API_KEY or OLLAMA_HOST")
    original = draft(diff)
    text, used = request(provider, model, build_prompt(diff), transport)
    reply = parse_reply(text)
    if not validate(original, reply):
        return (f"LLM polish ({provider}) discarded: it changed the structure or the numbers. "
                "Kept the deterministic wording.")
    r = diff.registers
    r.exec = [str(x)[:600] for x in reply["exec"]]
    r.eng = [(str(s["heading"])[:200], [str(b)[:600] for b in s["bullets"]]) for s in reply["eng"]]
    r.cs = [(str(s["heading"])[:200], [str(b)[:600] for b in s["bullets"]]) for s in reply["cs"]]
    r.polished_by = f"{provider} ({used})"
    return f"LLM polish applied ({provider}, {used}); numbers verified unchanged."
