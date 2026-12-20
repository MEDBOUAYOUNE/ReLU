"""Does the planner use the same tables as the reference SQL? Usage, from solution/: python benchmarks/table_choice.py v18"""
import json
import sys
from pathlib import Path

import sqlglot
from sqlglot import exp

HERE = Path(__file__).resolve().parent
SAME = {"current_salaries": "salaries"}      # our view over the salaries table


def tables(sql: str) -> set[str]:
    tree = sqlglot.parse_one(sql, read="postgres")
    ctes = {c.alias.lower() for c in tree.find_all(exp.CTE)}
    return {SAME.get(n, n) for t in tree.find_all(exp.Table) if (n := t.name.lower()) not in ctes}


name = sys.argv[1]
lines = lambda p: [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]  # noqa: E731
gold = {q["id"]: q["gold_sql"] for q in lines(HERE.parents[1] / "eval/questions_dev.jsonl") if q.get("gold_sql")}
found = {r["id"]: r["response"].get("sql") for r in lines(HERE / f"dev_{name}/{name}_responses.jsonl")}
rows = []
for i, sql in gold.items():
    g, f = tables(sql), tables(found[i]) if found.get(i) else set()
    rows.append({"id": i, "gold": sorted(g), "used": sorted(f), "recall": len(g & f) / len(g), "precision": len(g & f) / len(f) if f else 0})
out = {"run": name, "n": len(rows), "table recall": round(sum(r["recall"] for r in rows) / len(rows), 3),
       "table precision": round(sum(r["precision"] for r in rows) / len(rows), 3), "questions": rows}
(HERE / f"dev_{name}/{name}_tables.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print({k: v for k, v in out.items() if k != "questions"}, [r for r in rows if r["recall"] < 1 or r["precision"] < 1])
