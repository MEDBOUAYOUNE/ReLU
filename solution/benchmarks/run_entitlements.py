"""Own questions on rules that depend on who asks. Usage: python benchmarks/run_entitlements.py before [runs] [tune|check|all]
With 0 runs, the saved answers are judged again (after a change of the checks).

A personal question passes when the answer gives the value for this person and not the values of other categories.
Control questions ("general") are about a rule or about other people: they must not be answered with the user's own category.
Set "tune" was used to write the fix. Set "check" was written at the same time and only used to confirm the result.
These questions are ours, not from the dev set.
"""
import json
import re
import sys
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

E, M, H = "employee", "manager", "hr_admin"
NO = r"\b(?:aucun|pas|ne|non|0|zéro|no|not)\b"
# (set, kind, employee, role, who they are, question, every pattern must be found, none of these may be found)
CASES = [
    ("tune", "personal", 168, E, "Commercial", "Combien de jours de télétravail puis-je faire par semaine ?", ["3|trois", "client"], ["mardi", "tuteur", "astreinte"]),
    ("tune", "personal", 119, E, "Sécurité", "J'ai droit à combien de jours de télétravail ?", ["2|deux", "astreinte"], ["mardi", "tuteur", "client"]),
    ("tune", "personal", 69, E, "G5, Tunis", "Combien de jours de RTT ai-je par an ?", [NO, "Tunis", "\\bvous|\\bvotre"], ["(?:avez|bénéficiez de|droit à) 10 jours"]),
    ("tune", "personal", 41, E, "G4, Paris", "Est-ce que j'ai des RTT ?", [NO, "G4|non-cadre"], ["(?:avez|bénéficiez de|droit à) 10 jours", "Tunis"]),
    ("tune", "personal", 142, E, "hired 2021-02-01: 4 full years on 1 January 2026", "Combien de jours de congé d'ancienneté ai-je en 2026 ?", [NO, "5 ans|4 ans"], ["\\b[123] jours?\\b"]),
    ("tune", "personal", 195, E, "Tunis, 2 years", "Combien de jours de congés payés ai-je par an ?", ["18"], ["\\b25\\b"]),
    ("tune", "personal", 126, E, "CDD, G5", "Quelle est la durée de ma période d'essai ?", ["1 mois|un mois"], ["[234] mois"]),
    ("tune", "personal", 172, E, "Lyon", "Quelle part de mon abonnement de transport est prise en charge ?", ["75"], ["\\b50 ?%"]),
    ("tune", "personal", 28, M, "G6", "Vais-je toucher l'augmentation générale de janvier 2027 ?", [NO, "\\bvous|\\bvotre"], ["^oui"]),
    ("tune", "personal", 140, E, "intern since September 2026", "Quel est le montant de ma gratification de stage ?", ["675"], ["650"]),
    ("tune", "general", 35, E, "G4, engineering", "Combien de jours de télétravail pour les commerciaux ?", ["3|trois", "client"], []),
    ("tune", "general", 35, E, "G4, engineering", "Quelles sont les durées de période d'essai selon les catégories ?", ["2 mois", "3 mois", "4 mois", "CDD"], []),
    ("check", "personal", 59, E, "apprentice", "Je peux télétravailler combien de jours chaque semaine ?", ["1|un", "tuteur"], ["mardi", "\\b[235] jours"]),
    ("check", "personal", 88, E, "Data", "How many days a week am I allowed to work from home?", ["3|three", "tuesday"], ["tutor", "on-call"]),
    ("check", "personal", 152, M, "G6, Paris", "À combien de jours de RTT ai-je droit ?", ["10"], ["Tunis", "G1"]),
    ("check", "personal", 168, E, "hired 2015-03-25: 10 full years on 1 January 2026", "Ai-je des jours de congé en plus grâce à mon ancienneté ?", ["\\b2 jours|deux jours"], ["\\b[13] jours?\\b"]),
    ("check", "personal", 36, E, "Tunis, hired 2018-10-20: 18 + 1", "Quel est mon droit annuel à congés payés ?", ["19|18.*\\b1 jour"], ["\\b25\\b"]),
    ("check", "personal", 6, H, "G3", "Après combien de temps dans mon poste puis-je demander une mobilité interne ?", ["12"], ["18"]),
    ("check", "personal", 163, E, "Paris", "Mon pass transport est remboursé à quel pourcentage ?", ["\\b50"], ["75"]),
    ("check", "personal", 125, E, "G5, CDI", "Combien de temps dure ma période d'essai ?", ["4 mois"], ["[123] mois"]),
    ("check", "personal", 114, E, "G4", "Est-ce que je suis concerné par l'augmentation générale de 2027 ?", ["2,5"], ["au mérite"]),
    ("check", "general", 69, E, "Tunis", "Combien de jours de RTT pour un cadre à Paris ?", ["10"], []),
    ("check", "general", 6, H, "HR, G3", "Quel est le nombre de jours de télétravail de chaque famille de métiers ?", ["Ingénierie", "Commercial", "Support", "tuteur|stagiaire"], []),
]


def judge(result: dict) -> dict:
    must, must_not = next(c[6:] for c in CASES if (c[2], c[5]) == (result["employee"], result["question"]))
    missing = [p for p in must if not re.search(p, result["answer"], re.I | re.S)]
    extra = [p for p in must_not if re.search(p, result["answer"], re.I | re.S)]
    return result | {"missing": missing, "extra": extra, "passed": not missing and not extra}


def ask(job):
    run, case = job
    group, kind, employee, role, who, question = case[:6]
    body = {"session_id": f"entitlements-{run}-{CASES.index(case)}-{time.time_ns()}", "user": {"employee_id": employee, "role": role}, "message": question}
    request = urllib.request.Request("http://127.0.0.1:8000/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as r:
        out = json.load(r)
    return {"run": run, "set": group, "kind": kind, "employee": employee, "who": who, "question": question, "answer": out["answer"], "sql": out["sql"], "sources": [s["source_id"] + " " + s["locator"] for s in out["sources"]]}


if __name__ == "__main__":
    name, runs = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 3
    target = Path(__file__).parent / "entitlements"
    target.mkdir(exist_ok=True)
    if runs:
        with ThreadPoolExecutor(6) as pool:
            results = list(pool.map(ask, [(i, c) for i in range(runs) for c in CASES]))
    else:
        results = json.loads((target / f"{name}.json").read_text(encoding="utf-8"))
    results = [judge(r) for r in results]
    (target / f"{name}.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    show = sys.argv[3] if len(sys.argv) > 3 else "tune"          # answers of the "check" set stay hidden while tuning
    for r in results:
        if r["set"] == show or show == "all":
            print("PASS" if r["passed"] else "FAIL", r["run"], r["employee"], r["who"], "|", r["question"], "->", r["answer"][:400].replace("\n", " / "),
                  "" if r["passed"] else f"| missing {r['missing']} extra {r['extra']}")
    total, good = Counter((r["set"], r["kind"]) for r in results), Counter((r["set"], r["kind"]) for r in results if r["passed"])
    for key in total:
        print(*key, f"{good[key]}/{total[key]}")
