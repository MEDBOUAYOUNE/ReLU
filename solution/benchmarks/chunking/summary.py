"""Is the difference with the live strategy real, and are tables kept whole? Usage: python benchmarks/chunking/summary.py ../../relu-models

Reads results.json (run compare.py first), compares question by question and writes summary.json.
"""
import json
import os
import random
from math import comb
from pathlib import Path

from compare import STRATEGIES, documents, flat

HERE, LIVE = Path(__file__).parent, "sections + heading path (live)"
RESULTS = json.loads((HERE / "results.json").read_text(encoding="utf-8"))


def against_live(ranks: dict) -> dict:
    live, n = RESULTS[LIVE]["ranks"], len(ranks)
    better = [q for q in live if (ranks[q] or 99) < (live[q] or 99)]
    worse = [q for q in live if (ranks[q] or 99) > (live[q] or 99)]
    total = len(better) + len(worse)
    tail = sum(comb(total, i) for i in range(min(len(better), len(worse)) + 1)) / 2 ** total
    gaps = [1 / (ranks[q] or 1e9) - 1 / (live[q] or 1e9) for q in live]
    random.seed(0)
    draws = sorted(sum(random.choices(gaps, k=n)) / n for _ in range(5000))
    return {"questions better": better, "questions worse": worse, "sign test p": round(min(1, 2 * tail), 2),
            "mrr difference": round(sum(gaps) / n, 3), "95% interval": [round(draws[125], 3), round(draws[4874], 3)]}


def tables_kept(name: str, docs: list) -> dict:
    rows_of = lambda body: [flat(x) for x in body.split("\n") if x.startswith("- ") and " ; " in x]  # noqa: E731
    tables = [rows for _, sections in docs for _, body in sections if len(rows := rows_of(body)) > 1]
    chunks = [flat(b) for title, sections in docs for _, b in STRATEGIES[name](title, sections)]
    rows = [r for t in tables for r in t]
    return {"table rows kept whole": f"{sum(any(r in c for c in chunks) for r in rows)}/{len(rows)}",
            "tables in one chunk": f"{sum(any(all(r in c for r in t) for c in chunks) for t in tables)}/{len(tables)}"}


if __name__ == "__main__":
    docs = documents()
    out = {name: tables_kept(name, docs) | ({} if name == LIVE else against_live(r["ranks"])) for name, r in RESULTS.items()}
    (HERE / "summary.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    for name, r in out.items():
        print(name, {k: len(v) if k.startswith("questions") else v for k, v in r.items()}, flush=True)
    os._exit(0)
