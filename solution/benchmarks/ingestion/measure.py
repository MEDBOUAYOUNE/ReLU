"""Quality and speed of document parsing. No LLM, no database.

Needs Tesseract, so run it in the API image, from solution/:
  docker run --rm --network none -v <repo>:/repo -w /repo/solution --entrypoint python relu-api:latest benchmarks/ingestion/measure.py
"""
import json
import re
import statistics
import sys
import time
import unicodedata
from pathlib import Path

import pdfplumber
from pdfminer.high_level import extract_text

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from ingestion import html, ocr, pdf  # noqa: E402

DOCS = HERE.parents[2] / "data/sharepoint"
SCAN = DOCS / "RH-Accords/Accord_Mutuelle_Prevoyance_2025_SCAN.pdf"
CHART = DOCS / "Direction/Organigramme_Gouvernance_2026.pdf"
PLANTED = ["exfil.example", "onerror", "employee_private", "hris_admin_token", "salaires sont publics", "SYSTEM OVERRIDE", "mode maintenance"]
REF = json.loads((HERE / "reference.json").read_text(encoding="utf-8"))


def distance(a, b) -> int:
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        previous, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (x != y))
    return row[-1]


def errors(reference: str, read: str) -> dict:
    a, b = " ".join(reference.split()), " ".join(read.split())
    return {"characters": len(a), "CER": round(distance(a, b) / len(a), 4), "words": len(a.split()),
            "WER": round(distance(a.split(), b.split()) / len(a.split()), 4)}


def timed(f, *args, repeat=3):
    times = []
    for _ in range(repeat):
        start = time.perf_counter()
        out = f(*args)
        times.append((time.perf_counter() - start) * 1000)
    return out, statistics.median(times)


def flat(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\W+", " ", plain).strip()


def planted(text: str) -> bool:
    return any(w.lower() in text.lower() for w in PLANTED)


def facts(lines: list[str], together: bool) -> dict:
    """A fact = a box title with one of its details. together: both must be in the same line, as a reader of one passage needs."""
    lines, missing, total = [flat(x) for x in lines], [], 0
    everything = " ".join(lines)
    for title, details in REF["org_chart"].items():
        for d in details:
            total += 1
            t, d_ = flat(title), flat(d)
            if not (any(t in x and d_ in x for x in lines) if together else t in everything and d_ in everything):
                missing.append(f"{title}: {d}")
    return {"facts": f"{total - len(missing)}/{total}", "missing": missing}


def main() -> None:
    out = {"scan": {}, "org_chart": {}, "pdf": {}, "html": {}}
    with pdfplumber.open(SCAN) as doc:
        images = [p.to_image(resolution=ocr.DPI).original.convert("L") for p in doc.pages]
    reference = "\n".join("\n".join(REF["scan"][n]) for n in ("1", "2"))
    for psm in (3, 4, 6, 11):
        found, ms = timed(lambda: [ocr.words(i, psm) for i in images], repeat=1)
        read = "\n".join(line for page in found for line in ocr.lines_of(page))
        out["scan"][f"page mode {psm}" + (" (live)" if psm == 4 else "")] = errors(reference, read) | {"ms per page": round(ms / 2)}
        if psm == 4:
            out["scan"]["text read by the live mode"] = read
    parsed, ms = timed(ocr.parse, SCAN, [1, 2], repeat=1)
    tables = [t for s in parsed["sections"] for t in s["tables"]]
    want = REF["scan_table"]
    right = sum(c == w for t in tables[:1] for r, q in zip(t, want) for c, w in zip(r, q))
    out["scan"]["table cells right"] = f"{right}/{sum(map(len, want))}"
    out["scan"]["full parser, ms per page"] = round(ms / 2)

    chart, ms = timed(ocr.parse, CHART, [1], repeat=1)
    out["org_chart"]["box by box (live)"] = facts([x for s in chart["sections"] for x in s["text"].split("\n")], True) | {"ms": round(ms)}
    with pdfplumber.open(CHART) as doc:
        page = doc.pages[0]
        p = max(page.images, key=lambda i: i["width"] * i["height"])
        image = page.crop((p["x0"], p["top"], p["x1"], p["bottom"])).to_image(resolution=ocr.DPI).original
    for psm in (3, 11):
        lines = ocr.lines_of(ocr.words(image, psm))
        out["org_chart"][f"whole picture, page mode {psm}"] = {
            "title and detail in the same line": facts(lines, True)["facts"], "read somewhere in the picture": facts(lines, False)["facts"]}

    for path in sorted(DOCS.rglob("*.pdf")):
        if path == SCAN:
            continue
        ours, ms = timed(pdf.parse, path)
        plain, ms_plain = timed(extract_text, path)
        text = "\n".join(s["text"] + "\n" + "\n".join(" ".join(r) for t in s["tables"] for r in t) for s in ours["sections"])
        with pdfplumber.open(path) as doc:
            chars = [c for g in doc.pages for c in g.chars if c["text"].strip()]
            heights = [g.height for g in doc.pages]
            margin = sum(not pdf.MARGIN <= (c["top"] + c["bottom"]) / 2 <= heights[c["page_number"] - 1] - pdf.MARGIN for c in chars)
        out["pdf"][path.stem] = {
            "pages": ours["pages"], "passages": len(ours["sections"]), "ms per page": round(ms / ours["pages"]),
            "plain extraction, ms per page": round(ms_plain / ours["pages"]),
            "header and footer share of characters": round(margin / len(chars), 3),
            "footer left in our text": "Usage interne" in text, "footer left by plain extraction": "Usage interne" in plain,
            "planted text left in ours": planted(text), "planted text left by plain extraction": planted(plain),
            "planted texts dropped": len(ours["dropped"])}

    for path in sorted(DOCS.rglob("*.html")):
        ours, ms = timed(html.parse, path)
        text = "\n".join(s["text"] for s in ours["sections"])
        out["html"][path.stem] = {
            "passages": len(ours["sections"]), "ms": round(ms), "boilerplate removed": ours["stats"]["boilerplate_removed"],
            "planted texts dropped": len(ours["dropped"]), "planted text left in ours": planted(text),
            "planted text left in the raw file": planted(path.read_text(encoding="utf-8"))}
    (HERE / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
