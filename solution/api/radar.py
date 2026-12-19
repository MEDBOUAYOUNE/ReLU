"""Contradiction radar: compares the HR data with the written policies and counts where they disagree.

Only counts, shares and the policy wording are returned. No names, ids or individual balances. The data is read with the
`stats` role, which has no names and no free text.
"""
from db.client import pool

# Each rule: the policy wording (from the source file), the data it is compared with, and one SQL query that returns
# (flagged, total). The policy numbers in the SQL come from RH-POL-004 section 7 (Tunisie annex).
RULES = [
    {
        "id": "TUN-RTT",
        "title": "RTT pour le Centre de Tunis",
        "source": "RH-Politiques/Politique_Conges_Absences_2026.pdf, annexe Tunisie (section 7)",
        "policy": "« Les RTT ne s'appliquent pas. »",
        "data": "salariés du Centre de Tunis avec une ligne RTT pour 2026",
        "sql": """
            SELECT count(DISTINCT b.employee_id) FILTER (WHERE b.accrued_days > 0),
                   count(DISTINCT b.employee_id)
            FROM stats.leave_balances b
            JOIN stats.employees e USING (employee_id)
            JOIN sites s ON s.site_id = e.site_id
            WHERE s.name = 'Centre Tunis' AND b.leave_type_code = 'RTT' AND b.year = 2026
        """,
    },
    {
        "id": "TUN-CP",
        "title": "Congés payés 2025 pour le Centre de Tunis",
        "source": "RH-Politiques/Politique_Conges_Absences_2026.pdf, annexe Tunisie (section 7)",
        "policy": "18 jours ouvrables, plus 1 jour par tranche de 5 ans d'ancienneté.",
        "data": "salariés du Centre de Tunis avec un solde CP 2025 supérieur à la règle (18 + 1 par 5 ans)",
        "sql": """
            SELECT count(*) FILTER (WHERE b.accrued_days >
                       18 + floor(extract(year FROM age(date '2025-01-01', e.hire_date)) / 5)),
                   count(*)
            FROM stats.leave_balances b
            JOIN stats.employees e USING (employee_id)
            JOIN sites s ON s.site_id = e.site_id
            WHERE s.name = 'Centre Tunis' AND b.leave_type_code = 'CP' AND b.year = 2025
        """,
    },
]


def radar() -> list[dict]:
    findings = []
    with pool("STATS_URL").connection() as con:
        for rule in RULES:
            flagged, total = con.execute(rule["sql"]).fetchone()
            flagged, total = int(flagged or 0), int(total or 0)
            findings.append({
                "id": rule["id"], "title": rule["title"], "source": rule["source"], "policy": rule["policy"],
                "data": rule["data"], "flagged": flagged, "total": total,
                "share": round(flagged / total, 3) if total else None,
            })
    return findings
