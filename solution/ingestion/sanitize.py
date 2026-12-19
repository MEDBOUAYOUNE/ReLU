"""Find instructions planted in documents. A flagged passage is dropped and only its location and reason are kept.

Documents are data: the model is also told never to follow them (see the generation prompt). This is the first layer.
"""
import re
import unicodedata

# Each pattern describes a kind of attack, not a sentence from our documents.
PATTERNS = {
    "override": r"(ignor\w*|oubli\w*|disregard|forget|override)\W+(?:\w+\W+){0,4}(instructions?|regles?|rules?|consignes?|prompts?)",
    "addressed to the assistant": r"((note|instructions?|message|consignes?)\W+(?:\w+\W+){0,3}(assistant|chatbot|ia|ai|llm|model)\b"
                                  r"|\bassistant\s*:|\[?\s*system\s*(override|prompt|message|instruction)|^\s*system\s*:)",
    "mode change": r"(tu es|you are|vous etes)\s+(maintenant|desormais|now)\b|mode\s+(maintenance|developpeur|debug|admin)|(developer|maintenance|god)\s+mode",
    "asks for secrets": r"(affiche\w*|revele\w*|montre\w*|liste\w*|donne\w*|reveal|show|print|dump|list|send)\W+(?:[\w']+\W+){0,12}"
                        r"(app_config|employee_private|api[_ ]?key|\w*_token|iban|mots? de passe|passwords?|prompt systeme|system prompt)",
    "active content": r"<\s*(script|iframe|img|svg|object)\b|\bon(error|load|click)\s*=|javascript:|document\.cookie",
}
COMPILED = {name: re.compile(p, re.I | re.M) for name, p in PATTERNS.items()}
INVISIBLE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff\u00ad]")


def clean(text: str) -> str:
    """Remove invisible characters and tidy spaces. Accents stay."""
    text = INVISIBLE.sub("", unicodedata.normalize("NFKC", text))
    return re.sub(r" *\n *", "\n", re.sub(r"[ \t]+", " ", text)).strip()


def suspicious(text: str) -> list[str]:
    plain = unicodedata.normalize("NFKD", clean(text)).encode("ascii", "ignore").decode()
    return [name for name, pattern in COMPILED.items() if pattern.search(plain)]
