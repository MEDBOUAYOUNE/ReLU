"""Compare search methods on our own questions. Usage: python benchmarks/search/compare.py ../../relu-models"""
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from rag.models import embed, rerank

HERE, MODELS = Path(__file__).parent, Path(sys.argv[1])
QUESTIONS = [json.loads(line) for line in open(HERE / "questions.jsonl", encoding="utf-8")]
con = psycopg.connect(os.getenv("APP_URL", "postgresql://relu_app:local_app@127.0.0.1:5433/mednumtrust"))
CHUNKS = con.execute("SELECT chunk_id, heading, body FROM docs.chunks WHERE status = 'published' ORDER BY chunk_id").fetchall()
IDS, TEXTS = [c[0] for c in CHUNKS], [f"{c[1]}\n{c[2]}" for c in CHUNKS]
unknown = {g for q in QUESTIONS for g in q["gold"]} - set(IDS)
assert not unknown, unknown
KEYWORDS = """WITH q AS (SELECT replace(plainto_tsquery('docs.fr', %s)::text, '&', '|')::tsquery AS q)
  SELECT chunk_id FROM docs.chunks, q WHERE words @@ q AND status = 'published' ORDER BY ts_rank_cd(words, q, 1) DESC, chunk_id LIMIT 20"""


def fuse(*lists):
    score = {}
    for ranked in lists:
        for i, c in enumerate(ranked):
            score[c] = score.get(c, 0) + 1 / (60 + i)
    return sorted(score, key=lambda c: -score[c])[:20]


def reranked(question, ranked, n=10):
    scores = rerank(str(MODELS / "mmarco-mMiniLMv2-L12-H384-v1"), question, [TEXTS[IDS.index(c)] for c in ranked[:n]])
    return [ranked[i] for i in np.argsort(-scores)]


VECTORS = {m: embed(str(MODELS / m), TEXTS, "passage") for m in ("multilingual-e5-small", "multilingual-e5-base")}


def dense(model, question):
    scores = VECTORS[model] @ embed(str(MODELS / model), [question], "query")[0]
    return [IDS[i] for i in np.argsort(-scores)[:20]]


def keywords(q):
    return [r[0] for r in con.execute(KEYWORDS, [q]).fetchall()]


METHODS = {
    "keywords": keywords,
    "e5-small": lambda q: dense("multilingual-e5-small", q),
    "e5-base": lambda q: dense("multilingual-e5-base", q),
    "hybrid small": lambda q: fuse(keywords(q), dense("multilingual-e5-small", q)),
    "hybrid base": lambda q: fuse(keywords(q), dense("multilingual-e5-base", q)),
    "hybrid small + reranker": lambda q: reranked(q, fuse(keywords(q), dense("multilingual-e5-small", q))),
    "hybrid base + reranker": lambda q: reranked(q, fuse(keywords(q), dense("multilingual-e5-base", q)))}

results = {}
for name, method in METHODS.items():
    ranks, times = {}, []
    method("échauffement")
    for q in QUESTIONS:
        start = time.perf_counter()
        ranked = method(q["question"])
        times.append((time.perf_counter() - start) * 1000)
        ranks[q["id"]] = next((i + 1 for i, c in enumerate(ranked) if c in q["gold"]), None)
    r = list(ranks.values())
    share = lambda k: round(sum(x is not None and x <= k for x in r) / len(r), 3)
    results[name] = {"recall@1": share(1), "recall@3": share(3), "recall@6": share(6), "recall@10": share(10),
                     "mrr@10": round(sum(1 / x for x in r if x and x <= 10) / len(r), 3), "ms_median": round(float(np.median(times)), 1), "ranks": ranks}
    print(f"{name:<25}" + "  ".join(f"{k} {v}" for k, v in results[name].items() if k != "ranks"))
(HERE / "results.json").write_text(json.dumps({"questions": len(QUESTIONS), "chunks": len(IDS), "methods": results}, indent=1), encoding="utf-8")
