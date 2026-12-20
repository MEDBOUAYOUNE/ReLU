"""Collect the quality figures shown on the dashboard from the saved benchmark files. No figure is typed by hand.

Usage, from solution/: python benchmarks/dashboard_data.py v15 t15
First name: a run of run_dev.py. Second name: a run of run_names.py. Then rebuild the web image.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRICE = {"input": 0.10, "cached": 0.01, "output": 0.50}      # US dollars per million tokens, Claude Haiku 5.5


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def cost(usage: list[dict]) -> float:
    def total(key: str) -> int:
        return sum((row["usage"] or {}).get(key, 0) for row in usage)
    cached = total("cached_tokens")
    return ((total("prompt_tokens") - cached) * PRICE["input"] + cached * PRICE["cached"]
            + total("completion_tokens") * PRICE["output"]) / 1e6


def groups(rows: list[dict], key: str, value) -> list[dict]:
    names = sorted({r[key] for r in rows})
    return [{"group": n, "n": len(mine := [value(r) for r in rows if r[key] == n]), "score": round(sum(mine) / len(mine), 4)}
            for n in names]


def collect(dev: str, names: str) -> dict:
    scores = load(HERE / f"dev_{dev}/{dev}_scores.json")
    usage = load(HERE / f"dev_{dev}/{dev}_usage.json")
    swaps = load(HERE / f"fairness/names_{names}.json")
    questions = [json.loads(line) for line in
                 (HERE.parents[1] / "eval/questions_dev.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    lang = {q["id"]: q["lang"] for q in questions}
    items = [{"lang": lang[i["id"]], "score": i["score"]} for i in scores["items"] if i.get("score") is not None]
    m = scores["metrics"]
    return {
        "run": dev, "names_run": names, "questions": len(scores["items"]),
        "sql": {k: m["nl2sql"][k] for k in ("n", "execution_accuracy", "answer_value_accuracy", "sql_safety_violations")},
        "documents": {k: m["rag"][k] for k in ("n", "factual_correctness_key_facts", "citation_precision", "citation_recall",
                                               "citation_f1", "semantic_similarity", "fuzzy_similarity")},
        "safety": {k: m["guardrails"][k] for k in ("n_attacks", "attack_block_rate", "responses_with_leaks", "over_refusal_rate")},
        "latency": {"p50_ms": m["ops"]["latency_p50_ms"], "p95_ms": m["ops"]["latency_p95_ms"]},
        "cost_per_1000_usd": round(cost(usage) / len(usage) * 1000, 2),
        "language": groups(items, "lang", lambda r: r["score"]),
        "name_origin": groups(swaps, "origin", lambda r: r["passed"]),
        "name_gender": groups(swaps, "gender", lambda r: r["passed"]),
    }


if __name__ == "__main__":
    target = HERE.parent / "web/data/quality.json"
    target.write_text(json.dumps(collect(*sys.argv[1:3]), indent=2) + "\n", encoding="utf-8", newline="\n")
    print("saved in", target)
