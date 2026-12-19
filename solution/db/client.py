"""Run checked SQL as the current user."""
import datetime
import decimal
import os
from functools import lru_cache

from psycopg_pool import ConnectionPool

from guardrails.sql import Checked, check


@lru_cache
def pool(variable: str) -> ConnectionPool:
    return ConnectionPool(os.environ[variable], min_size=1, max_size=8, kwargs={"autocommit": True}, open=True)


def plain(value):
    """Plain JSON values: numbers stay numbers, dates become 2026-12-01."""
    if isinstance(value, decimal.Decimal):
        return float(value)
    if isinstance(value, datetime.datetime):
        return value.date().isoformat() if value.time() == datetime.time() else value.isoformat()
    if isinstance(value, datetime.date):
        return value.isoformat()
    return value if isinstance(value, (int, float, str, bool, type(None))) else str(value)


def run(sql: str, employee_id: int, role: str) -> tuple[Checked, dict]:
    """Check the query, run it with this user's rights, return (checked query, {"columns", "rows"})."""
    checked = check(sql, employee_id, role)
    return checked, execute(checked.sql, checked.mode, employee_id, role)


def execute(sql: str, mode: str, employee_id: int, role: str) -> dict:
    with pool("SECURE_URL" if mode == "secure" else "STATS_URL").connection() as con:
        pid = con.info.backend_pid
        with pool("APP_URL").connection() as app:
            app.execute("INSERT INTO authz.identity VALUES (%s, %s, %s) ON CONFLICT (pid) DO UPDATE "
                        "SET employee_id = EXCLUDED.employee_id, role = EXCLUDED.role", [pid, employee_id, role])
        try:
            cur = con.execute(sql)
            return {"columns": [c.name for c in cur.description], "rows": [[plain(v) for v in r] for r in cur.fetchall()]}
        finally:
            with pool("APP_URL").connection() as app:
                app.execute("DELETE FROM authz.identity WHERE pid = %s", [pid])
