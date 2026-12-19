"""OCR for scanned pages and pictures, with Tesseract (runs in the Docker image).

Scans: page mode 4 (one column, tables allowed). Mode 6 silently dropped the contribution table.
Pictures (org chart): find each box by its borders and read it alone, so a name stays with its department.
"""
import csv
import io
import re
import subprocess
from pathlib import Path

import numpy as np
import pdfplumber
from PIL import Image

from ingestion.sanitize import clean, suspicious

DPI = 300
MIN_CONFIDENCE = 40


def words(image: Image.Image, psm: int) -> list[dict]:
    """One entry per word: text, box, line number and confidence."""
    data = io.BytesIO()
    image.save(data, "PNG")
    out = subprocess.run(["tesseract", "-", "-", "-l", "fra", "--psm", str(psm), "--dpi", str(DPI), "tsv"],
                         input=data.getvalue(), capture_output=True, check=True, timeout=60).stdout.decode("utf-8")
    found = []
    for r in csv.DictReader(io.StringIO(out), delimiter="\t", quoting=csv.QUOTE_NONE):
        if r["level"] == "5" and float(r["conf"]) >= MIN_CONFIDENCE and re.search(r"\w|[%&€:+/-]", r["text"]):
            x, y, w, h = (int(r[k]) for k in ("left", "top", "width", "height"))
            found.append({"text": r["text"], "x0": x, "x1": x + w, "top": y, "bottom": y + h, "conf": float(r["conf"]),
                          "line": (int(r["block_num"]), int(r["par_num"]), int(r["line_num"]))})
    return found


def strokes(dark: np.ndarray, length: int) -> list[tuple[int, int, int]]:
    """Long horizontal strokes as (row, start, end)."""
    found = []
    for y, row in enumerate(dark):
        edges = np.flatnonzero(np.diff(np.concatenate(([0], row.astype(np.int8), [0]))))
        found += [(y, int(a), int(b)) for a, b in zip(edges[::2], edges[1::2]) if b - a >= length]
    return found


def lines_of(found: list[dict]) -> list[str]:
    grouped = {}
    for w in found:
        grouped.setdefault(w["line"], []).append(w["text"])
    return [" ".join(v) for v in grouped.values()]


def read_scan(found: list[dict]) -> tuple[list[str], dict[int, list[list[str]]]]:
    """Return (lines, tables). A table is two or more lines in a row with the same number of widely spaced cells.

    Each table is keyed by the index of the line it follows.
    """
    grouped = {}
    for w in found:
        grouped.setdefault(w["line"], []).append(w)
    height = sorted(w["bottom"] - w["top"] for w in found)[len(found) // 2] if found else 0
    lines, tables, previous = [], {}, 0
    for row in grouped.values():
        cells = [row[0]["text"]]
        for left, right in zip(row, row[1:]):
            if right["x0"] - left["x1"] > 2.5 * height:
                cells.append(right["text"])
            else:
                cells[-1] += " " + right["text"]
        if len(cells) > 1 and len(cells) == previous:
            tables[len(lines)].append(cells)
        elif len(cells) > 1:
            tables[len(lines)] = [cells]
        else:
            lines.append(cells[0])
        previous = len(cells) if len(cells) > 1 else 0
    return lines, tables


def read_picture(image: Image.Image, length: int = 90) -> tuple[list[str], list[dict]]:
    """Return (lines, words). Each box gives one line, "title : content"."""
    grey = np.array(image.convert("L"))
    dark = grey < 150
    horizontal, vertical = strokes(dark, length), strokes(dark.T, length)
    page = np.where(grey > 150, 255, grey).astype(np.uint8)        # light box colours become white
    for y, a, b in horizontal:
        page[y, a:b] = 255
    for x, a, b in vertical:
        page[a:b, x] = 255
    boxes = []
    for i, (y, a, b) in enumerate(horizontal):                     # a box = two strokes of the same width, one above the other
        for y2, a2, b2 in horizontal[i + 1:]:
            if abs(a - a2) < 8 and abs(b - b2) < 8 and 40 < y2 - y < 250:
                if not any(abs(y - t) < 10 and abs(a - l) < 10 for t, _, l, _ in boxes):
                    boxes.append((y, y2, a, b))
                break
    lines, seen = [], []
    for top, bottom, left, right in boxes:
        for y in (slice(top - 4, top + 20), slice(bottom - 20, bottom + 5)):      # rounded corners look like an "r"
            for x in (slice(max(left - 22, 0), left + 8), slice(right - 8, right + 22)):
                page[y, x] = 255
        area = np.s_[top + 3:bottom - 2, max(left - 10, 0):right + 45]   # a long title may cross the right border
        found = words(Image.fromarray(np.pad(page[area], 30, constant_values=255)), psm=6)
        page[area] = 255
        seen += found
        text = lines_of(found)
        if text:
            lines.append(text[0].rstrip(" :") + (" : " + ", ".join(text[1:]) if len(text) > 1 else ""))
    rest = words(Image.fromarray(page), psm=11)
    return lines + lines_of(rest), seen + rest


def parse(path: Path, pages: list[int]) -> dict:
    """Same shape as the other parsers. Scans are split on "Article N"; a picture gives one section of cards."""
    sections, dropped, confidences = [], [], []
    title = path.stem.replace("_", " ")
    with pdfplumber.open(path) as pdf:
        for number in pages:
            page = pdf.pages[number - 1]
            scanned = not page.chars
            if scanned:
                found = words(page.to_image(resolution=DPI).original.convert("L"), psm=4)
                lines, tables = read_scan(found)
            else:
                tables = {}
                picture = max(page.images, key=lambda i: i["width"] * i["height"])
                box = (picture["x0"], picture["top"], picture["x1"], picture["bottom"])
                lines, found = read_picture(page.crop(box).to_image(resolution=DPI).original)
            confidences += [w["conf"] for w in found]
            current = None
            for i, line in enumerate(map(clean, lines), 1):
                if len(re.findall(r"\w", line)) < 3:             # crumbs of a logo or a stamp
                    continue
                if reasons := suspicious(line):
                    dropped.append({"where": f"p. {number}, OCR text", "reasons": reasons})
                    continue
                heading = scanned and re.match(r"Article \d+", line)
                if current is None or heading:
                    name = line if heading else ("En-tête" if scanned else "Schéma")
                    current = {"headings": [title, name], "text": "", "tables": [], "locator": f"p. {number}, § {name} (OCR)"}
                    sections.append(current)
                if not heading:
                    current["text"] += ("\n" if current["text"] else "") + line
                if i in tables:
                    if reasons := suspicious(str(tables[i])):
                        dropped.append({"where": f"p. {number}, OCR table", "reasons": reasons})
                    else:
                        current["tables"].append(tables[i])
    return {"sections": sections, "dropped": dropped, "confidence": round(sum(confidences) / max(len(confidences), 1), 1)}
