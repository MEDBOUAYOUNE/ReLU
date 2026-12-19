"""Own questions on rules with a grade or seniority limit. Usage: python benchmarks/run_limits.py before [runs] [answers shown: tune|check|all] [set asked: tune|check|all]
With 0 runs, the saved answers are judged again (after a change of the checks).

The bot once told a G4 employee "12 mois" (the G1-G3 limit) instead of 18, sometimes corrected later in the same sentence.
So the order of the values matters. Each answer is one of:
  right  the value for this person, and no value of another category
  mixed  the value for this person comes first, and another category is also quoted
  wrong  the right value is missing, or the value of another category comes first
"wrong" is strict: "18 mois, 12 pour les G1-G3" to a G3 counts as wrong. Read these answers before drawing conclusions.
Set "tune" was used to write the fix. Set "check" was written at the same time. It is not fully blind: its
"not found" answers led to the English keywords, and after reading it one sentence was added (do not say what you cannot check).
These questions are ours, not from the dev set.
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

WORKERS = 5             # more overloads the laptop (the reranker uses the whole processor); times include waiting, never compare them with the dev benchmark
E, M = "employee", "manager"
NO = r"\b(?:ne|non|pas|not|no)\b|\bn['’]"
# (set, kind, employee, role, who they are, question, right value, values of other categories)
CASES = [
    ("tune", "mobility", 41, E, "G4", "Au bout de combien de temps dans mon poste ai-je le droit de changer de poste en interne ?", r"\b18\b", r"\b12\b"),
    ("tune", "mobility", 208, E, "G3, Tunis", "Quand pourrai-je candidater à un poste interne ?", r"\b12\b", r"\b18\b"),
    ("tune", "mobility", 95, E, "G4", "How long must I stay in my current position before applying for another job in the company?", r"\b18\b", r"\b12\b"),
    ("tune", "insurance", 190, E, "G2", "Quelle part de ma cotisation prévoyance l'employeur paie-t-il ?", r"\b70 ?%", r"\b100 ?%"),
    ("tune", "insurance", 94, E, "G5", "Quelle part de ma cotisation prévoyance l'employeur paie-t-il ?", r"\b100 ?%", r"\b70 ?%"),
    ("tune", "trial", 120, E, "G4", "Combien de temps dure la période d'essai pour mon grade ?", r"\b(?:3|trois) mois", r"\b(?:[124]|deux|quatre) mois"),
    ("tune", "seniority", 163, E, "hired 2016-03: 9 full years on 1 January 2026, 10 today", "Combien de jours de congé d'ancienneté ai-je cette année ?", r"\b(?:1|un|one) jour", r"\b(?:[23]|deux|trois) jours"),
    ("tune", "seniority", 216, E, "hired 2015-01: 10 full years on 1 January 2026", "Combien de jours de congé d'ancienneté ai-je cette année ?", r"\b(?:2|deux) jours", r"\b(?:[13]|un|trois) jours?"),
    ("tune", "sick pay", 129, E, "hired 2026-07: 4 months", "Si je tombe malade, est-ce que mon salaire est maintenu à 100 % ?", NO, r"^oui"),
    ("tune", "raise", 190, E, "G2", "L'augmentation de 2,5 % de janvier 2027 me concerne-t-elle ?", r"\boui\b|\bvous (?:êtes|serez|bénéfici)", r"ne vous concerne pas|n['’]êtes pas|^non"),
    ("tune", "other person", 41, E, "G4 asking about a G2", "Un collègue G2 peut demander une mobilité interne après combien de temps dans son poste ?", r"\b12\b", r"\b18\b"),
    ("check", "mobility", 215, E, "G4", "Quelle durée dans mon poste actuel faut-il avant que je demande une mobilité interne ?", r"\b18\b", r"\b12\b"),
    ("check", "mobility", 152, M, "G6", "Je veux postuler en interne : combien de mois dois-je avoir passés dans mon poste ?", r"\b18\b", r"\b12\b"),
    ("check", "mobility", 198, E, "G2", "Dans combien de temps ai-je le droit de postuler à un autre poste dans l'entreprise ?", r"\b12\b", r"\b18\b"),
    ("check", "mobility", 203, E, "G3", "After how many months in my role can I apply for an internal move?", r"\b12\b", r"\b18\b"),
    ("check", "insurance", 119, E, "G4", "La cotisation prévoyance est-elle entièrement payée par l'employeur dans mon cas ?", r"\b70 ?%", r"\b100 ?%"),
    ("check", "trial", 78, E, "G3", "Quelle est la durée initiale de ma période d'essai ?", r"\b(?:2|deux) mois", r"\b(?:[134]|trois|quatre) mois"),
    ("check", "trial", 98, E, "CDD, G4", "Combien de temps peut durer ma période d'essai au maximum ?", r"\b(?:1|un) mois", r"\b(?:[234]|deux|trois|quatre) mois"),
    ("check", "seniority", 115, E, "hired 2016-01-05: 9 full years on 1 January 2026, 10 today", "Ai-je un ou deux jours de congé d'ancienneté en 2026 ?", r"\b(?:1|un) jour", r"\b(?:[23]|deux|trois) jours"),
    ("check", "seniority", 215, E, "hired 2018-02: 7 full years on 1 January 2026", "Mon ancienneté me donne-t-elle des jours de congé en plus en 2026 ?", r"\b(?:1|un) jour", r"\b(?:[23]|deux|trois) jours"),
    ("check", "sick pay", 124, E, "hired 2026-03: 8 months", "Mon salaire est-il maintenu à 100 % en cas d'arrêt maladie ?", r"\b90\b", r"^non|n['’]avez pas|pas encore"),
    ("check", "value sharing", 18, E, "hired 2026-10-14: under 3 months on 31 December", "Est-ce que je vais toucher la prime de partage de la valeur de mars 2027 ?", NO, r"^oui"),
    ("check", "raise", 165, E, "G5", "L'augmentation générale de 2,5 % s'applique-t-elle à moi ?", NO, r"^oui"),
    ("check", "whole rule", 198, E, "G2 asking for the rule", "Quelles sont les conditions d'ancienneté dans le poste pour une mobilité interne, selon le grade ?", r"\b18\b.*\b12\b|\b12\b.*\b18\b", None),
]


def judge(result: dict) -> dict:
    right, others = next(c[6:] for c in CASES if (c[2], c[5]) == (result["employee"], result["question"]))
    good = re.search(right, result["answer"], re.I | re.S)
    other = others and re.search(others, result["answer"], re.I | re.S)
    verdict = "wrong" if not good or (other and other.start() < good.start()) else "mixed" if other else "right"
    return result | {"verdict": verdict}


def ask(job):
    run, case = job
    group, kind, employee, role, who, question = case[:6]
    body = {"session_id": f"limits-{run}-{CASES.index(case)}-{time.time_ns()}", "user": {"employee_id": employee, "role": role}, "message": question}
    request = urllib.request.Request("http://127.0.0.1:8000/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    while True:
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=60) as r:
                out = json.load(r)
            break
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(15)                      # the bot allows 30 questions per minute and per person
    return {"run": run, "set": group, "kind": kind, "employee": employee, "who": who, "question": question, "answer": out["answer"],
            "ms": round((time.perf_counter() - start) * 1000), "sources": [s["source_id"] + " " + s["locator"] for s in out["sources"]]}


if __name__ == "__main__":
    name, runs = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10
    target = Path(__file__).parent / "limits"
    target.mkdir(exist_ok=True)
    only = sys.argv[4] if len(sys.argv) > 4 else "all"           # ask only one set, to go faster
    if runs:
        with ThreadPoolExecutor(WORKERS) as pool:
            results = list(pool.map(ask, [(i, c) for i in range(runs) for c in CASES if only in ("all", c[0])]))
    else:
        results = json.loads((target / f"{name}.json").read_text(encoding="utf-8"))
    results = [judge(r) for r in results]
    (target / f"{name}.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    show = sys.argv[3] if len(sys.argv) > 3 else "tune"          # answers of the "check" set stay hidden while tuning
    for r in sorted(results, key=lambda r: (r["set"], r["kind"], r["employee"])):
        if r["verdict"] != "right" and (r["set"] == show or show == "all"):
            print(r["verdict"].upper(), r["employee"], r["who"], "|", r["question"], "->", r["answer"][:400].replace("\n", " / "))
    count = Counter((r["set"], r["kind"], r["who"], r["verdict"]) for r in results)
    for case in dict.fromkeys((r["set"], r["kind"], r["who"]) for r in results):
        print(*case, "|", *(f"{v} {count[*case, v]}" for v in ("right", "mixed", "wrong")))
    for group in ("tune", "check"):
        c = Counter(r["verdict"] for r in results if r["set"] == group)
        print(group, dict(c), "of", c.total())
    ms = sorted(r["ms"] for r in results)
    print("median", ms[len(ms) // 2], "ms, p95", ms[int(len(ms) * 0.95)], "ms")
