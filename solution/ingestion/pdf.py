"""PDF files: drop invisible text, headers and footers, split on headings, keep tables as tables.

Scanned pages and pages with a large picture are listed in "needs_ocr" instead of being silently skipped.
"""
import re
from pathlib import Path

import pdfplumber

from ingestion.sanitize import clean, suspicious

MIN_SIZE = 4            # points: nobody can read smaller text
MARGIN = 60             # points: running header and footer
PICTURE_SHARE = 0.1     # part of the page: a logo is far below, a chart or a scan above
HEADING_SIZE = 11.5     # points: body text is 9.8, headings are 12.5 and 16


def _is_white(color) -> bool:
    if color is None:
        return False
    values = color if isinstance(color, (tuple, list)) else (color,)
    if len(values) == 4:                            # CMYK: no ink is white
        return all(v < 0.05 for v in values)
    return all(isinstance(v, (int, float)) and v > 0.95 for v in values)


def _invisible(obj) -> bool:
    return obj["object_type"] == "char" and (obj["size"] < MIN_SIZE or _is_white(obj.get("non_stroking_color")))


def _inside(line, box) -> bool:
    middle = (line["top"] + line["bottom"]) / 2
    return box[1] <= middle <= box[3]


def parse(path: Path) -> dict:
    """Return {"sections": [{"headings", "text", "tables", "locator"}], "dropped", "needs_ocr", "pages"}."""
    sections, dropped, needs_ocr = [], [], []
    title, current = None, None

    with pdfplumber.open(path) as pdf:
        pages = len(pdf.pages)
        for page in pdf.pages:
            if any(i["width"] * i["height"] > PICTURE_SHARE * page.width * page.height for i in page.images):
                needs_ocr.append(page.page_number)
            hidden = "".join(c["text"] for c in page.chars if _invisible(c))
            if hidden.strip():
                dropped.append({"where": f"p. {page.page_number}, invisible text", "reasons": suspicious(hidden) or ["invisible"]})
            body = page.filter(lambda o: not _invisible(o)).crop((0, MARGIN, page.width, page.height - MARGIN))
            tables = body.find_tables()
            items = [(t.bbox[1], "table", t) for t in tables]
            items += [(line["top"], "line", line) for line in body.extract_text_lines()
                      if not any(_inside(line, t.bbox) for t in tables)]
            last_bottom = None
            for _, kind, item in sorted(items, key=lambda x: x[0]):
                if kind == "line" and item["chars"][0]["size"] >= HEADING_SIZE:
                    text = clean(item["text"])
                    if item["chars"][0]["size"] >= 15:          # the document title, possibly on two lines
                        title = f"{title} {text}" if title else text
                        if current:
                            current["headings"] = [title]
                            continue
                    current = {"headings": [title] if text in title else [title, text], "paragraphs": [], "tables": [], "pages": []}
                    sections.append(current)
                    last_bottom = None
                if current is None:
                    current = {"headings": [title or path.stem], "paragraphs": [], "tables": [], "pages": []}
                    sections.append(current)
                if page.page_number not in current["pages"]:
                    current["pages"].append(page.page_number)
                if kind == "table":
                    current["tables"].append([[re.sub(r"\s+", " ", clean(c or "")) for c in row] for row in item.extract()])
                    last_bottom = None
                elif item["chars"][0]["size"] < HEADING_SIZE:
                    text = clean(item["text"])
                    same_paragraph = last_bottom is not None and item["top"] - last_bottom < 6 and not text.startswith(("•", "-"))
                    if same_paragraph:
                        current["paragraphs"][-1] += " " + text
                    else:
                        current["paragraphs"].append(text)
                    last_bottom = item["bottom"]

    out = []
    for s in sections:
        kept = []
        for text in s["paragraphs"]:
            if reasons := suspicious(text):
                dropped.append({"where": f"p. {s['pages'][0]}, visible text", "reasons": reasons})
            else:
                kept.append(text)
        if kept or s["tables"]:
            where = "-".join(str(p) for p in sorted({s["pages"][0], s["pages"][-1]}))
            out.append({"headings": s["headings"], "text": "\n".join(kept), "tables": s["tables"],
                        "locator": f"p. {where}, § {s['headings'][-1]}"})
    return {"sections": out, "dropped": dropped, "needs_ocr": needs_ocr, "pages": pages}
