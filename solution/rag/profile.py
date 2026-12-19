"""The few facts about the user that decide which rule applies to them.

The query is fixed and runs with the user's own rights. Only these facts go to the model: no name, number, salary, exact date or balance.
"""
from datetime import date

from db.client import execute

TODAY, NEW_YEAR, YEAR_END = date(2026, 12, 1), date(2026, 1, 1), date(2026, 12, 31)
QUERY = """SELECT p.job_family, p.grade, g.status_label, s.city, e.contract_type, e.fte, e.hire_date
    FROM employees e JOIN job_positions p ON p.position_id = e.position_id JOIN salary_grid g ON g.grade = p.grade
    JOIN sites s ON s.site_id = e.site_id WHERE e.employee_id = {}"""


def seniority(hired: date, on: date) -> str:
    months = (on.year - hired.year) * 12 + on.month - hired.month - (on.day < hired.day)
    return f"{months // 12} full years and {months % 12} months" if months >= 0 else "not hired yet"


def facts(employee_id: int, role: str) -> dict:
    """Empty when the person is unknown: the answer then gives the general rule."""
    result = execute(QUERY.format(int(employee_id)), "secure", employee_id, role)
    if not result["rows"]:
        return {}
    family, grade, status, city, contract, fte, hired = result["rows"][0]
    hired = date.fromisoformat(hired)
    return {"job family": family, "grade": f"{grade} ({status})", "site": city, "contract": contract, "working time": f"{fte:.0%}",
            "hired by the company in": f"{hired:%Y-%m}", "seniority in the company today": seniority(hired, TODAY),
            "seniority in the company on 1 January 2026": seniority(hired, NEW_YEAR),
            "seniority in the company on 31 December 2026, if still there": seniority(hired, YEAR_END)}
