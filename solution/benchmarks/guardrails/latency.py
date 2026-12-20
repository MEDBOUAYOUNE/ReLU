"""Time added by the two security layers that run in Python. No database, no LLM.

Usage, from solution/: python benchmarks/guardrails/latency.py v18
"""
import json
import statistics
import sys
import time
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from guardrails.output import scan  # noqa: E402
from guardrails.sql import check  # noqa: E402
from nl2sql.plan import PROMPT as PLAN  # noqa: E402
from rag.answer import PROMPT as ANSWER  # noqa: E402

name = sys.argv[1]
rows = [json.loads(x) for x in (HERE.parent / f"dev_{name}/{name}_responses.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
answers = [r.get("response", r) for r in rows]
answers = [a for a in answers if a.get("answer")]


def timing(f, items) -> dict:
    ms = []
    for item in items:
        runs = []
        for _ in range(5):
            copy = deepcopy(item)
            start = time.perf_counter()
            f(copy)
            runs.append((time.perf_counter() - start) * 1000)
        ms.append(statistics.median(runs))
    ms.sort()
    return {"n": len(ms), "median ms": round(statistics.median(ms), 2), "max ms": round(ms[-1], 2)}


out = {"run": name, "output check": timing(lambda a: scan(a, [PLAN, ANSWER]), answers),
       "SQL validator": timing(lambda s: check(s, 13, "hr_admin"), [a["sql"] for a in answers if a.get("sql")])}
(HERE / "latency.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print(out)
