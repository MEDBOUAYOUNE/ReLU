"""The language model: Claude first, Gemini (or any chat-completions API) as backup. Keys and models come from .env."""
import json
import os
import re
import urllib.error
import urllib.request
from functools import lru_cache

import anthropic

CLAUDE = os.getenv("CLAUDE_MODEL") or "claude-haiku-5-5"
EFFORT = os.getenv("CLAUDE_EFFORT") or "low"                   # how much the model thinks before answering
BACKUP = os.getenv("LLM_MODEL") or "gemini-3.1-flash-lite"
BACKUP_URL = os.getenv("LLM_BASE_URL") or "https://generativelanguage.googleapis.com/v1beta/openai/"


class LLMUnavailable(Exception):
    """No key, or no provider answers. The bot then runs in reduced mode."""


class LLMRefused(Exception):
    """The model declined the request for safety reasons. The bot refuses too."""


def schema(**fields) -> dict:
    """JSON schema where every field is required: schema(found={"type": "boolean"})."""
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


@lru_cache
def client() -> anthropic.Anthropic:
    return anthropic.Anthropic(timeout=15, max_retries=1)


def _count(usage: dict, model: str, read: int, written: int, cached: int = 0) -> None:
    usage["calls"] = usage.get("calls", 0) + 1
    usage.setdefault("models", []).append(model)
    for name, n in (("prompt_tokens", read), ("completion_tokens", written), ("cached_tokens", cached)):
        usage[name] = usage.get(name, 0) + n


def ask_claude(system: str, user: str, reply: dict, usage: dict) -> str:
    r = client().messages.create(
        model=CLAUDE, max_tokens=4000, messages=[{"role": "user", "content": user}],
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],     # the fixed part is cached
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": reply}})
    cached = r.usage.cache_read_input_tokens or 0
    _count(usage, CLAUDE, r.usage.input_tokens + (r.usage.cache_creation_input_tokens or 0) + cached, r.usage.output_tokens, cached)
    if r.stop_reason == "refusal":
        raise LLMRefused()
    return "".join(b.text for b in r.content if b.type == "text")


def ask_backup(system: str, user: str, reply: dict, usage: dict) -> str:
    body = {"model": BACKUP, "temperature": 0, "reasoning_effort": "minimal", "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": f"{system}\nReply with one JSON object, keys: {', '.join(reply['required'])}"},
                         {"role": "user", "content": user}]}
    request = urllib.request.Request(BACKUP_URL.rstrip("/") + "/chat/completions", json.dumps(body).encode(), {
        "Authorization": "Bearer " + os.environ["LLM_API_KEY"], "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=15) as r:
        data = json.load(r)
    count = data.get("usage") or {}
    _count(usage, BACKUP, count.get("prompt_tokens", 0), count.get("completion_tokens", 0))
    return data["choices"][0]["message"].get("content") or ""


def chat(system: str, user: str, reply: dict, usage: dict) -> str:
    errors = []
    if os.getenv("ANTHROPIC_API_KEY"):
        try:
            return ask_claude(system, user, reply, usage)
        except anthropic.APIError as e:
            errors.append(f"Claude: {type(e).__name__}")
    if os.getenv("LLM_API_KEY"):
        try:
            return ask_backup(system, user, reply, usage)
        except urllib.error.HTTPError as e:
            errors.append(f"backup: HTTP {e.code}")
        except (OSError, KeyError, ValueError) as e:
            errors.append(f"backup: {type(e).__name__}")
    raise LLMUnavailable("; ".join(errors) or "no API key")


def chat_json(system: str, user: str, reply: dict, usage: dict) -> dict:
    """Ask for a JSON object with the fields of `reply`. One retry."""
    for _ in range(2):
        try:
            found = json.loads(re.search(r"\{.*\}", chat(system, user, reply, usage), re.S).group(0))
            if all(k in found for k in reply["required"]):
                return found
        except (ValueError, AttributeError):
            pass
    raise LLMUnavailable("invalid JSON")
