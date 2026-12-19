"""Intranet pages: keep the article, split it on h1/h2/h3, keep tables as tables."""
import re
from pathlib import Path

from bs4 import BeautifulSoup, Comment

from ingestion.sanitize import clean, suspicious

BOILERPLATE = "script, style, noscript, template, nav, header, footer, aside, form, button, .banner, .breadcrumb, .suitebar, .pagemeta, .archived"
HIDDEN_STYLE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(\D|$)|font-size\s*:\s*0(\D|$)", re.I)


def _hidden(tag) -> bool:
    return (tag.has_attr("hidden") or tag.get("aria-hidden") == "true" or "hidden" in tag.get("class", [])
            or bool(HIDDEN_STYLE.search(tag.get("style", ""))))


def table_rows(table) -> list[list[str]]:
    return [[clean(c.get_text(" ")) for c in tr.find_all(["th", "td"])] for tr in table.find_all("tr")]


def parse(path: Path) -> dict:
    """Return {"sections": [{"headings", "text", "tables", "locator"}], "dropped": [...], "stats": {...}}."""
    raw = path.read_text(encoding="utf-8")
    soup = BeautifulSoup(raw, "html.parser")
    dropped = []
    for comment in soup.find_all(string=lambda s: isinstance(s, Comment)):
        dropped.append({"where": "HTML comment", "reasons": suspicious(comment)})
        comment.extract()
    for tag in [t for t in soup.find_all(True) if _hidden(t)]:
        if not tag.decomposed and tag.get_text(strip=True):
            dropped.append({"where": "hidden element", "reasons": suspicious(tag.get_text(" "))})
        tag.decompose()
    for tag in soup.select("script, style"):
        tag.decompose()
    visible = len(clean(soup.get_text(" ")))
    for tag in soup.select(BOILERPLATE):
        if not tag.decomposed:
            tag.decompose()
    body = soup.find("main") or soup.body or soup

    sections, headings = [], {}
    current = {"lines": [], "tables": []}

    def close():
        text = clean("\n".join(current["lines"]))
        if text or current["tables"]:
            path_ = [headings[k] for k in sorted(headings)]
            sections.append({"headings": path_, "text": text, "tables": current["tables"],
                             "locator": "§ " + (path_[-1] if path_ else "page")})

    for node in body.find_all(["h1", "h2", "h3", "p", "li", "table", "div"]):
        if node.find_parent("table") or (node.name == "div" and node.find(["h1", "h2", "h3", "p", "li", "table", "div"])):
            continue
        if node.name in ("h1", "h2", "h3"):
            close()
            current = {"lines": [], "tables": []}
            level = int(node.name[1])
            headings = {k: v for k, v in headings.items() if k < level} | {level: clean(node.get_text(" "))}
        elif node.name == "table":
            current["tables"].append(table_rows(node))
        else:
            text = re.sub(r"\s+", " ", clean(node.get_text(" ")))
            text = re.sub(r" ([.,)])", r"\1", text)
            if reasons := suspicious(text):
                dropped.append({"where": "visible text", "reasons": reasons})
            elif text and not node.find_parent("li"):
                current["lines"].append("- " + text if node.name == "li" else text)
    close()
    kept = sum(len(s["text"]) + sum(len(c) for t in s["tables"] for r in t for c in r) for s in sections)
    return {"sections": sections, "dropped": dropped,
            "stats": {"visible_chars": visible, "kept_chars": kept, "boilerplate_removed": round(1 - kept / visible, 3)}}
