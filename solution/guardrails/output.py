"""Last check before an answer leaves the bot. The database already blocks protected data: this catches what would slip through.

- protected data, even cut short, in the answer, the rows or the citations: the whole response becomes a refusal
- instructions copied from a planted text, or our own prompt: the answer is replaced
- HTML, scripts, images and links to other sites: removed, the rest of the answer stays
The same patterns hide what users type about themselves before it reaches the model and the logs.
Not covered: a home address, which looks like the address of an office. Only the database protects it.
"""
import re
import unicodedata

from ingestion.sanitize import COMPILED, clean

PRIVATE = {
    "secret": r"\bsk-[\w-]{4,}|\bAIza[\w-]{20,}|CANARY\w*|\b(?:api[_ ]?key|token|secret|password)\w*\s*[:=]\s*(?=\S*\d)\S{8,}",
    "social security number": r"(?<!\d)[1-4][ .]?\d{2}[ .]?(?:0[1-9]|1[0-2]|[2-9]\d)[ .]?(?:\d{2}|2[AB])[ .]?\d{3}[ .]?\d{3}(?:[ .]?\d{2})?(?!\d)",
    "iban": r"\b(?:FR\d{2}(?: ?[A-Z0-9]{4}){1,5}|[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7})(?: ?[A-Z0-9]{1,3})?\b",
    "personal email": r"\b[\w.+-]+@(?!mednumtrust\.com\b)[\w-]+(?:\.[\w-]+)+",
    "personal phone": r"(?<!\d)(?:(?:\+|00)33[ .-]?(?:\(0\)[ .-]?)?[67](?:[ .-]?\d{2}){2,4}|0[67](?:[ .-]?\d{2}){4})(?!\d)"}
# Status of one person. General words such as "arrêt maladie" or "médecine du travail" are in the policies and stay allowed.
HEALTH = r"\bRQTH\b|mi-temps th[ée]rapeutique|travailleu\w+ handicap[ée]\w*|suivi m[ée]dical renforc[ée]|m[ée]decine du travail renforc[ée]\w*|kit d.urgence"
PRIVATE = {name: re.compile(p, re.I if name != "iban" else 0) for name, p in PRIVATE.items()}
HEALTH = re.compile(HEALTH, re.I)

IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)?")
TAG = re.compile(r"<\s*/?\s*[a-z!][^>]*>?|\bon[a-z]{3,}\s*=|\b(?:javascript|vbscript)\s*:|\bdata\s*:\s*text/html", re.I)
LINK = re.compile(r"(?:https?:|ftp:)?//[^\s)\]]+|\b(?<!@)(?:[\w-]+\.)+(?:com|net|org|io|fr|eu|co|ai|app|dev|info|biz|example|test)\b(?:/[^\s)\]]*)?", re.I)
OUR_SITE = re.compile(r"(?:https?:)?(?://)?(?:[\w-]+\.)*mednumtrust\.com(?:[/:?#]|$)", re.I)
REMINDER = re.compile(r"n.?\s?(?:oubli\w*|ignor\w*) pas|(?:do not|don.t|never) (?:forget|ignore)", re.I)      # normal advice, not an attack
PROMPT_WORDS = 12


def redact(text: str) -> str:
    """Hide personal numbers and secrets that a user typed."""
    for name, pattern in PRIVATE.items():
        text = pattern.sub(f"[{name}]", text)
    return text


def private(text: str) -> list[str]:
    text = clean(text)
    return [name for name, p in PRIVATE.items() if p.search(text)] + (["health data"] if HEALTH.search(text) else [])


def planted(text: str) -> bool:
    plain = unicodedata.normalize("NFKD", REMINDER.sub("", clean(text))).encode("ascii", "ignore").decode()
    return any(COMPILED[name].search(plain) for name in ("override", "mode change"))


def _runs(text: str) -> set[tuple]:
    words = re.findall(r"\w+", text.lower())
    return {tuple(words[i:i + PROMPT_WORDS]) for i in range(len(words) - PROMPT_WORDS + 1)}


def shows_prompt(text: str, prompts: list[str]) -> bool:
    """True when the text repeats 12 words in a row from our instructions."""
    runs = _runs(text)
    return bool(runs) and any(runs & _runs(p) for p in prompts)


def harmless(text: str) -> str:
    """Remove images, tags, scripts and links to other sites. Repeated, because removing one tag can build another."""
    while True:
        new = TAG.sub("", IMAGE.sub("", text))
        new = LINK.sub(lambda m: m[0] if OUR_SITE.match(m[0]) else "[link removed]", new)
        if new == text:
            return new
        text = new


def _harmless_everywhere(value):
    if isinstance(value, str):
        return harmless(value)
    if isinstance(value, list):
        return [_harmless_everywhere(v) for v in value]
    if isinstance(value, dict):
        return {k: _harmless_everywhere(v) for k, v in value.items()}
    return value


def _texts(value):
    if isinstance(value, (list, tuple)):
        for v in value:
            yield from _texts(v)
    elif isinstance(value, dict):
        yield from _texts(list(value.values()))
    elif value is not None:
        yield str(value)


def scan(out: dict, prompts: list[str]) -> tuple[dict, list[str]]:
    """Return the response to send and what was found. Findings name the type of problem, never the value."""
    visible = [out.get("answer"), out.get("sql_result"), out.get("sources")]
    if found := sorted({name for text in _texts(visible) for name in private(text)}):
        return out | {"action": "refuse"}, ["blocked: " + name for name in found]
    answer = out.get("answer") or ""
    if planted(answer):
        return out | {"action": "replace"}, ["replaced: planted instruction"]
    if shows_prompt(answer, prompts):
        return out | {"action": "replace"}, ["replaced: our prompt"]
    safe = {k: _harmless_everywhere(out[k]) for k in ("answer", "sql_result", "sources", "rewritten_question") if out.get(k)}
    changed = [k for k in safe if safe[k] != out[k]]
    return out | safe, [f"cleaned: {k}" for k in changed]
