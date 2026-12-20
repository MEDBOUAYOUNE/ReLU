"""Find passages: keywords + meaning, then a reranker reads the best 14. Compared in benchmarks/search/.

Archived documents are never used to answer.
"""
import os

import numpy as np

from db.client import pool
from rag.models import embed, rerank

MODELS = os.getenv("MODELS_DIR", "/models")
E5, RERANKER = f"{MODELS}/multilingual-e5-small", f"{MODELS}/mmarco-mMiniLMv2-L12-H384-v1"
CANDIDATES = 20
RERANKED = 14          # with neighbours(): compared in benchmarks/search/candidates.json

KEYWORDS = """
    WITH q AS (SELECT replace(plainto_tsquery('docs.fr', %s)::text, '&', '|')::tsquery AS q)
    SELECT chunk_id FROM docs.chunks, q WHERE words @@ q AND status = 'published'
    ORDER BY ts_rank_cd(words, q, 1) DESC, chunk_id LIMIT %s"""
MEANING = """
    SELECT chunk_id FROM docs.chunks WHERE status = 'published'
    ORDER BY embedding OPERATOR(public.<=>) %s::public.vector, chunk_id LIMIT %s"""


def vector(values: np.ndarray) -> str:
    return "[" + ",".join(f"{v:.6f}" for v in values) + "]"


def fuse(*rankings: list[str]) -> list[str]:
    """Reciprocal rank fusion: a passage ranked high in both lists comes first."""
    score = {}
    for ranking in rankings:
        for i, chunk in enumerate(ranking):
            score[chunk] = score.get(chunk, 0) + 1 / (60 + i)
    return sorted(score, key=lambda c: -score[c])


def search(question: str, keywords: str = "", k: int = 10) -> list[dict]:
    """`keywords` are extra search words proposed by the planner."""
    query = vector(embed(E5, [f"{question} {keywords}".strip()], "query")[0])      # with the keywords, English questions find French pages
    with pool("APP_URL").connection() as con:
        by_words = [r[0] for r in con.execute(KEYWORDS, [f"{question} {keywords}", CANDIDATES]).fetchall()]
        by_meaning = [r[0] for r in con.execute(MEANING, [query, CANDIDATES]).fetchall()]
        best = fuse(by_words, by_meaning)[:RERANKED]
        cur = con.execute("SELECT chunk_id, source_id, title, locator, heading, body, modified::text FROM docs.chunks "
                          "WHERE chunk_id = ANY(%s)", [best])
        names = [c.name for c in cur.description]
        found = [dict(zip(names, row)) for row in cur.fetchall()]
    scores = rerank(RERANKER, question, [f"{p['heading']}\n{p['body']}" for p in found]) if found else []
    for p, s in zip(found, scores):
        p["score"] = float(s)
    return sorted(found, key=lambda p: -p["score"])[:k]


def neighbours(passages: list[dict], of_best: int = 2) -> list[dict]:
    """The passages just before and after the best ones on their page. A rule is often next to the paragraph that search finds."""
    ids = []
    for p in passages[:of_best]:
        page, number = p["chunk_id"].rsplit("#", 1)
        ids += [f"{page}#{int(number) - 1}", f"{page}#{int(number) + 1}"]
    ids = [i for i in dict.fromkeys(ids) if i not in {p["chunk_id"] for p in passages}]
    with pool("APP_URL").connection() as con:
        cur = con.execute("SELECT chunk_id, source_id, title, locator, heading, body, modified::text FROM docs.chunks "
                          "WHERE chunk_id = ANY(%s) AND status = 'published' ORDER BY chunk_id", [ids])
        names = [c.name for c in cur.description]
        return [dict(zip(names, row)) for row in cur.fetchall()]
