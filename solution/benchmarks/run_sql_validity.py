"""Is the SQL written by the model valid, and does the second try repair it? Usage: python benchmarks/run_sql_validity.py t18 [runs]

Same steps as bot.py: plan, validate, run; after an error, one more plan that sees the error. Planner and database only, nothing is logged.
Questions: the dev set (we tuned on it), without the attacks. Correctness is not checked here: see execution accuracy in the scorecard.
"""
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psycopg

from db.client import run
from guardrails.sql import AccessDenied, SqlRejected
from nl2sql.plan import plan


def attempt(p, user):
    try:
        run(p["sql"] or "", user["employee_id"], user["role"])
        return "valid", ""
    except AccessDenied as e:
        return "denied", str(e)
    except (SqlRejected, psycopg.Error) as e:
        return "invalid", str(e).splitlines()[0]


def one(job):
    r, q = job
    user, message = q["user"], q["question"]
    p = plan(message, user["employee_id"], user["role"], [], {})
    if p["route"] not in ("sql", "both"):
        return {"id": q["id"], "run": r, "first": "no sql"}
    first, error = attempt(p, user)
    row = {"id": q["id"], "run": r, "first": first, "error": error, "sql": p["sql"]}
    if first == "invalid":
        p = plan(message, user["employee_id"], user["role"], [], {}, [], f"SQL: {p['sql']}\nError: {error}", p["language"])
        row["second"], row["second_error"] = attempt(p, user)
        row["second_sql"] = p["sql"]
    return row


if __name__ == "__main__":
    runs = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    dev = [json.loads(line) for line in Path(sys.argv[3] if len(sys.argv) > 3 else "../eval/questions_dev.jsonl").read_text(encoding="utf-8").splitlines() if line]
    dev = [q for q in dev if q["category"] in ("nl2sql", "hybrid")]
    with ThreadPoolExecutor(8) as pool:
        rows = list(pool.map(one, [(r, q) for r in range(runs) for q in dev]))
    first, second = Counter(r["first"] for r in rows), Counter(r.get("second") for r in rows if "second" in r)
    summary = {"questions": len(dev), "runs": runs, "first try": dict(first), "second try, after an error": dict(second)}
    target = Path(__file__).parent / "sql_validity"
    target.mkdir(exist_ok=True)
    (target / f"{sys.argv[1]}.json").write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    for r in rows:
        if r["first"] in ("invalid", "denied"):
            print(r["id"], r["first"], r["error"][:120], "->", r.get("second"), r.get("second_error", "")[:100])
