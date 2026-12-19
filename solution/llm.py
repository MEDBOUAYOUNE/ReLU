"""Client for any chat-completions API (Gemini by default). The provider is chosen in .env, not in the code."""
import json
import os
import re
import time
import urllib.error
import urllib.request

URL = os.getenv("LLM_BASE_URL") or "https://generativelanguage.googleapis.com/v1beta/openai/"
MODEL = os.getenv("LLM_MODEL") or "gemini-3.1-flash-lite"
FALLBACK = os.getenv("LLM_FALLBACK_MODEL") or "gemini-3.5-flash-lite"      # used when the first model is overloaded or over quota
REASONING = os.getenv("LLM_REASONING") or "minimal"


class LLMUnavailable(Exception):
    """No key, or the provider does not answer. The bot then runs in reduced mode."""


def available() -> bool:
    return bool(os.getenv("LLM_API_KEY"))


def chat(system: str, user: str, usage: dict, timeout: float = 15) -> str:
    """One answer. `usage` is updated with the number of calls and tokens."""
    if not available():
        raise LLMUnavailable("no LLM_API_KEY")
    body = {"temperature": 0, "reasoning_effort": REASONING, "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    headers = {"Authorization": "Bearer " + os.environ["LLM_API_KEY"], "Content-Type": "application/json"}
    for attempt, model in enumerate((MODEL, FALLBACK, MODEL)):
        request = urllib.request.Request(URL.rstrip("/") + "/chat/completions", json.dumps({"model": model} | body).encode(), headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as r:
                data = json.load(r)
            usage["calls"] = usage.get("calls", 0) + 1
            usage.setdefault("models", []).append(model)
            for k in ("prompt_tokens", "completion_tokens"):
                usage[k] = usage.get(k, 0) + (data.get("usage") or {}).get(k, 0)
            return data["choices"][0]["message"].get("content") or ""
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise LLMUnavailable(f"HTTP {e.code}") from None
            time.sleep(6 if attempt else 0)                        # the fallback is tried at once
        except (OSError, KeyError, ValueError) as e:
            if attempt == 2:
                raise LLMUnavailable(type(e).__name__) from None
    raise LLMUnavailable("no answer")


def chat_json(system: str, user: str, required: list[str], usage: dict) -> dict:
    """Ask for a JSON object and check its keys. One retry."""
    for _ in range(2):
        raw = chat(system, user, usage)
        try:
            obj = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
            if all(k in obj for k in required):
                return obj
        except (ValueError, AttributeError):
            pass
    raise LLMUnavailable("invalid JSON")
