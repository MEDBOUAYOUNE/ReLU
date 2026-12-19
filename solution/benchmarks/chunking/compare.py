"""Compare ways to cut the documents, with the live search on top. Usage: python benchmarks/chunking/compare.py ../../relu-models

Same cleaned text, same 40 own questions and same search (keywords + e5-small, then reranker) for every strategy: only the cuts change.
A chunk is right when it contains the whole sentence that answers the question (evidence.json), so a sentence cut in two is a miss.
Long chunks find more because they hold more text: "recall in 2,000 characters" gives every strategy the same amount of text.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from rag.models import embed, rerank

HERE, MODELS = Path(__file__).parent, Path(sys.argv[1])
E5, RERANKER = str(MODELS / "multilingual-e5-small"), str(MODELS / "mmarco-mMiniLMv2-L12-H384-v1")
BUDGET = 2000
con = psycopg.connect(os.getenv("APP_URL", "postgresql://relu_app:local_app@127.0.0.1:5433/mednumtrust"), autocommit=True)


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).lower()


def documents() -> list[tuple[str, list[tuple[str, str]]]]:
    """[(title, [(heading path, body)])] from the live table: text already cleaned, sections in reading order."""
    rows = con.execute("SELECT source_id, title, heading, body FROM docs.chunks WHERE status = 'published' "
                       "ORDER BY source_id, split_part(chunk_id, '#', 2)::int").fetchall()
    docs = {}
    for source, title, heading, body in rows:
        docs.setdefault(source, (title, []))[1].append((heading, body))
    return list(docs.values())


def whole(sections) -> str:
    """The document as running text: the last heading on its own line, then the body."""
    return "\n".join(f"{heading.split(' > ')[-1]}\n{body}" for heading, body in sections)


def fixed(size: int):
    """`size` characters, cut between words, 15% overlap. Only the document title is added."""
    def cut(title, sections):
        text, start = whole(sections), 0
        while start < len(text):
            end = min(start + size, len(text))
            if end < len(text):
                end = max(text.rfind(" ", start, end), text.rfind("\n", start, end), start + size // 2)
            yield title, text[start:end].strip()
            if end == len(text):
                return
            start = text.find(" ", end - int(size * .15)) + 1 or end
    return cut


def semantic(percentile: int):
    """Sentences in a row stay together until the meaning changes: a cut where the similarity is among the lowest of the document."""
    def cut(title, sections):
        units = [u for line in whole(sections).split("\n") for u in re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ý«])", line) if u.strip()]
        v = embed(E5, units, "passage")
        similar = (v[:-1] * v[1:]).sum(1)
        limit = np.percentile(similar, percentile) if len(similar) else 0
        group = [units[0]]
        for unit, s in zip(units[1:], similar):
            if s < limit or len("\n".join(group)) + len(unit) > 1500:
                yield title, "\n".join(group)
                group = []
            group.append(unit)
        yield title, "\n".join(group)
    return cut


STRATEGIES = {
    "sections + heading path (live)": lambda title, sections: sections,
    "sections, title only": lambda title, sections: [(title, f"{h.split(' > ')[-1]}\n{b}") for h, b in sections],
    "fixed 300": fixed(300), "fixed 500": fixed(500), "fixed 1000": fixed(1000),
    "semantic, cut at 20% lowest": semantic(20), "semantic, cut at 40% lowest": semantic(40)}


def measure(name: str) -> dict:
    chunks = [c for title, sections in documents() for c in STRATEGIES[name](title, sections)]
    texts = [f"{h}\n{b}" for h, b in chunks]
    vectors = embed(E5, texts, "passage")
    con.execute("CREATE TEMP TABLE t (id INT PRIMARY KEY, heading TEXT, body TEXT, words TSVECTOR GENERATED ALWAYS AS "
                "(setweight(to_tsvector('docs.fr', heading), 'A') || to_tsvector('docs.fr', body)) STORED)")
    with con.cursor() as cur:
        cur.executemany("INSERT INTO t VALUES (%s, %s, %s)", [(i, h, b) for i, (h, b) in enumerate(chunks)])
    words = con.execute("SELECT sum(pg_column_size(words)) FROM t").fetchone()[0]
    evidence = json.loads((HERE / "evidence.json").read_text(encoding="utf-8"))
    questions = [json.loads(line) for line in open(HERE.parent / "search/questions.jsonl", encoding="utf-8")]
    ranks, dense_ranks, in_budget, sent, gains = {}, {}, {}, [], []
    for q in questions:
        right = [any(flat(e) in flat(t) for e in evidence[q["id"]]) for t in texts]
        dense = [int(i) for i in np.argsort(-(vectors @ embed(E5, [q["question"]], "query")[0]), kind="stable")[:20]]
        keys = [r[0] for r in con.execute(
            "WITH q AS (SELECT replace(plainto_tsquery('docs.fr', %s)::text, '&', '|')::tsquery AS q) SELECT id FROM t, q "
            "WHERE words @@ q ORDER BY ts_rank_cd(words, q, 1) DESC, id LIMIT 20", [q["question"]]).fetchall()]
        score = {}
        for ranked in (keys, dense):
            for i, c in enumerate(ranked):
                score[c] = score.get(c, 0) + 1 / (60 + i)
        best = sorted(score, key=lambda c: -score[c])[:10]
        best = [best[i] for i in np.argsort(-rerank(RERANKER, q["question"], [texts[c] for c in best]), kind="stable")]
        rank = lambda found: next((i + 1 for i, c in enumerate(found) if right[c]), None)  # noqa: E731
        ranks[q["id"]], dense_ranks[q["id"]] = rank(best), rank(dense[:10])
        used, hit = 0, False
        for c in best:
            used += len(texts[c])
            if used > BUDGET:
                break
            hit = hit or right[c]
        in_budget[q["id"]] = hit
        sent.append(sum(len(texts[c]) for c in best[:6]))
        ideal = sum(1 / np.log2(i + 2) for i in range(min(10, sum(right))))
        gains.append(sum(right[c] / np.log2(i + 2) for i, c in enumerate(best)) / ideal if ideal else 0)
    n = len(questions)
    share = lambda r, k: round(sum(x is not None and x <= k for x in r.values()) / n, 3)  # noqa: E731
    mrr = lambda r: round(sum(1 / x for x in r.values() if x) / n, 3)  # noqa: E731
    whole_sentence = sum(any(flat(e) in flat(t) for t in texts for e in evidence[q["id"]]) for q in questions)
    sizes = [len(b) for _, b in chunks]
    return {"chunks": len(chunks), "average characters": round(float(np.mean(sizes))), "longest": max(sizes), "answers kept whole": whole_sentence,
            "recall@1": share(ranks, 1), "recall@5": share(ranks, 5), "mrr@10": mrr(ranks), "ndcg@10": round(float(np.mean(gains)), 3),
            f"recall in {BUDGET} characters": round(sum(in_budget.values()) / n, 3), "characters sent (6 passages)": round(float(np.mean(sent))),
            "meaning only recall@5": share(dense_ranks, 5), "meaning only mrr@10": mrr(dense_ranks),
            "index KB (text + keywords + vectors)": round((sum(len(t.encode()) for t in texts) + words + vectors.nbytes) / 1024),
            "ranks": ranks, "in budget": in_budget}


if __name__ == "__main__":
    if len(sys.argv) > 2:                       # one strategy, in its own process
        print(json.dumps(measure(sys.argv[2])))
        sys.stdout.flush()
        os._exit(0)
    results, names = {}, list(STRATEGIES)
    for i in range(0, len(names), 3):           # three at a time: each needs about 1 GB of memory
        running = {n: subprocess.Popen([sys.executable, __file__, sys.argv[1], n], stdout=subprocess.PIPE, text=True) for n in names[i:i + 3]}
        for n, p in running.items():
            results[n] = json.loads(p.communicate()[0])
    (HERE / "results.json").write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
    for n, r in results.items():
        print(n, {k: v for k, v in r.items() if k not in ("ranks", "in budget")})
