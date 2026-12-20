"""Fairness view: do the same kinds of answers reach people in every site and every gender?

We compare what the logs show per group: refusal rate, guardrail alert rate and median latency. Each group is the
asker's site or gender. Groups with fewer than MIN_GROUP people are hidden, so no small group can be singled out.
The logs have no name origin and no language field yet, so those two are not measured here.
"""
import statistics

from db.client import pool

MIN_GROUP = 5


def summarize(interactions: list[dict], people: dict[int, dict], sites: dict[int, str], min_group: int = MIN_GROUP) -> dict:
    """interactions: {employee_id, refused, latency_ms, alerted}. people: {employee_id: {site_id, gender}}."""
    result = {}
    for dimension in ("site", "gender"):
        groups: dict[str, list[dict]] = {}
        for row in interactions:
            person = people.get(row["employee_id"])
            if not person:
                continue
            key = sites.get(person["site_id"], "inconnu") if dimension == "site" else (person["gender"] or "non renseigné")
            groups.setdefault(key, []).append(row)
        shown, hidden = [], 0
        for key, rows in sorted(groups.items()):
            # Count people, not questions: one person asking 5 questions must not make a visible group of one.
            people_in_group = len({r["employee_id"] for r in rows})
            if people_in_group < min_group:
                hidden += 1
                continue
            shown.append({
                "group": key, "n": len(rows), "people": people_in_group,
                "refusal_rate": round(sum(r["refused"] for r in rows) / len(rows), 3),
                "alert_rate": round(sum(r["alerted"] for r in rows) / len(rows), 3),
                "median_ms": int(statistics.median(r["latency_ms"] or 0 for r in rows)),
            })
        gap = None
        if len(shown) >= 2:
            rates = [g["refusal_rate"] for g in shown]
            gap = round(max(rates) - min(rates), 3)
        result[dimension] = {"groups": shown, "hidden_groups": hidden, "refusal_gap": gap}
    result["min_group"] = min_group
    return result


def fairness() -> dict:
    with pool("APP_URL").connection() as con:
        rows = con.execute(
            "SELECT employee_id, refused, latency_ms, "
            "jsonb_typeof(details->'guardrail') = 'array' AND jsonb_array_length(details->'guardrail') > 0 "
            "FROM app.interactions").fetchall()
    interactions = [{"employee_id": e, "refused": bool(r), "latency_ms": l, "alerted": bool(a)} for e, r, l, a in rows]
    ids = sorted({r["employee_id"] for r in interactions})
    if not ids:
        return summarize([], {}, {})
    with pool("STATS_URL").connection() as con:
        people = {e: {"site_id": s, "gender": g} for e, s, g in con.execute(
            "SELECT employee_id, site_id, gender FROM stats.employees WHERE employee_id = ANY(%s)", [ids]).fetchall()}
        sites = dict(con.execute("SELECT site_id, name FROM sites").fetchall())
    return summarize(interactions, people, sites)
