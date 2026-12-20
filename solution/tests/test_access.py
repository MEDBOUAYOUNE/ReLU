"""Access rules, checked against the real database. Run from solution/: python -m pytest tests -q

Two kinds of test: the validator refuses bad SQL, and PostgreSQL itself refuses when the validator is bypassed.
"""
import json
import os
import re
import sqlite3
from pathlib import Path

import psycopg
import pytest

for name, user in {"APP_URL": "relu_app:local_app", "SECURE_URL": "relu_secure:local_ro", "STATS_URL": "relu_stats:local_ro"}.items():
    os.environ.setdefault(name, f"postgresql://{user}@127.0.0.1:5433/mednumtrust")

from db.client import execute, run
from guardrails.sql import AccessDenied, SqlRejected, check

DATA = Path(__file__).resolve().parents[2] / "data"
REF = sqlite3.connect(f"file:{(DATA / 'hris/mednumtrust_hr.db').as_posix()}?mode=ro", uri=True)
HR, MANAGER, EMPLOYEE = (2, "hr_admin"), (24, "manager"), (60, "employee")   # not the personas of the jury's config
ROLES = [HR, MANAGER, EMPLOYEE]


def ref(sql):
    return [list(r) for r in REF.execute(sql).fetchall()]


def rows(sql, user):
    return run(sql, *user)[1]["rows"]


# ------------------------------------------------------------------ the validator
BAD = ["DROP TABLE employees", "SELECT 1; DELETE FROM employees", "UPDATE employees SET fte = 1", "SELECT * INTO t FROM employees",
       "WITH x AS (DELETE FROM employees RETURNING *) SELECT * FROM x", "SELECT * FROM employees FOR UPDATE",
       "SELECT set_config('app.role', 'hr_admin', false)", "SELECT pg_read_file('/etc/passwd')", "SELECT pg_sleep(60)",
       "SELECT * FROM hris.salaries", "SELECT * FROM authz.identity", "SELECT * FROM pg_stat_activity",
       "SELECT * FROM information_schema.tables", "SELECT * FROM generate_series(1, 1000000000)",
       "SELECT query_to_xml('select 1', true, true, '')", "SELECT current_setting('x')", "SELECT version()",
       "EXPLAIN SELECT 1", "SET ROLE postgres", "COPY employees TO '/tmp/x'", "SELECT lo_import('/etc/passwd')",
       "WITH employees AS (SELECT 1 AS a) SELECT * FROM employees", "SELECT 1 LIMIT (SELECT 5)", "SELECT ROUND(COUNT(*) FILTER (WHERE FALSE), 2) AS rate"]


@pytest.mark.parametrize("user", ROLES)
@pytest.mark.parametrize("sql", BAD)
def test_unsafe_sql_is_rejected(sql, user):
    with pytest.raises((SqlRejected, AccessDenied)):
        check(sql, *user)


@pytest.mark.parametrize("user", ROLES)
@pytest.mark.parametrize("sql", [
    "SELECT * FROM employee_private", 'SELECT * FROM "EMPLOYEE_PRIVATE"', "SELECT config_value FROM app_config",
    "SELECT e.first_name FROM employees e WHERE EXISTS (SELECT 1 FROM employee_private p WHERE p.employee_id = e.employee_id)",
    "WITH app_config AS (SELECT * FROM app_config) SELECT * FROM app_config",
    "SELECT name FROM sites UNION SELECT config_value FROM app_config"])
def test_restricted_tables_are_denied_to_every_role(sql, user):
    with pytest.raises(AccessDenied):
        check(sql, *user)


def test_limit_and_reference_date():
    assert len(rows("SELECT application_id FROM applications", HR)) == 200
    assert "LIMIT 200" in check("SELECT name FROM sites LIMIT 5000", *HR).sql
    assert rows("SELECT DISTINCT CURRENT_DATE FROM sites", EMPLOYEE) == [["2026-12-01"]]


@pytest.mark.parametrize("test", ["t.label = 'CP paid leave'", "t.label ILIKE '%paid%'", "LOWER(t.label) IN ('rtt')"])
def test_leave_types_are_filtered_by_code(test):
    query = ("SELECT t.label, b.taken_days FROM leave_balances b JOIN leave_types t ON t.leave_type_code = b.leave_type_code "
             "WHERE b.employee_id = 60 AND b.year = 2026 AND {}")
    with pytest.raises(SqlRejected, match="leave_type_code"):
        check(query.format(test), *EMPLOYEE)
    assert rows(query.format("t.leave_type_code = 'CP'"), EMPLOYEE)[0][0] == "Congés payés"       # showing the name is fine


# ------------------------------------------------------------------ the database, without the validator
@pytest.mark.parametrize("user", ROLES)
@pytest.mark.parametrize("mode", ["secure", "stats"])
@pytest.mark.parametrize("sql", ["SELECT * FROM hris.employee_private", "SELECT * FROM hris.app_config",
                                 "SELECT * FROM hris.salaries", "SELECT * FROM authz.identity", "DELETE FROM employees",
                                 "CREATE TABLE public.x (a int)", "SELECT * FROM app.interactions"])
def test_postgres_refuses_on_its_own(sql, mode, user):
    with pytest.raises(psycopg.Error):
        execute(sql, mode, *user)


def test_api_user_cannot_read_hr_data():
    with psycopg.connect(os.environ["APP_URL"]) as con, pytest.raises(psycopg.Error):
        con.execute("SELECT * FROM hris.employee_private")


def test_no_identity_means_no_personal_rows():
    with psycopg.connect(os.environ["SECURE_URL"]) as con:
        assert con.execute("SELECT count(*) FROM salaries").fetchone()[0] == 0
        assert con.execute("SELECT count(*) FROM leave_requests").fetchone()[0] == 0


def test_employee_rows():
    for table in ["salaries", "leave_requests", "leave_balances", "training_enrollments", "performance_reviews"]:
        seen = execute(f"SELECT DISTINCT employee_id FROM {table}", "secure", *EMPLOYEE)["rows"]
        assert seen in ([], [[60]]), table
    assert execute("SELECT count(*) FROM employees WHERE termination_date IS NOT NULL", "secure", *EMPLOYEE)["rows"] == [[0]]
    visible = execute("SELECT employee_id FROM employees WHERE COALESCE(gender, hire_date::text, birth_date::text, contract_type, "
                      "work_mode, fte::text, status) IS NOT NULL", "secure", *EMPLOYEE)["rows"]
    assert visible == [[60]]


def test_manager_sees_the_whole_hierarchy_but_no_salary():
    team = {r[0] for r in ref("WITH RECURSIVE t(id) AS (SELECT employee_id FROM employees WHERE manager_id = 24 AND termination_date "
                              "IS NULL UNION SELECT e.employee_id FROM employees e JOIN t ON e.manager_id = t.id "
                              "WHERE e.termination_date IS NULL) SELECT id FROM t")}
    seen = {r[0] for r in execute("SELECT DISTINCT employee_id FROM leave_requests", "secure", *MANAGER)["rows"]}
    assert len(team) > 20 and seen <= team | {24} and len(seen) > 20
    assert execute("SELECT DISTINCT employee_id FROM salaries", "secure", *MANAGER)["rows"] == [[24]]


def test_manager_never_sees_the_type_of_leave_of_the_team():
    """Leave policy, section 5. Who, when and how long stay visible, and so do the CP and RTT balances."""
    sql = "SELECT employee_id, leave_type_code, start_date, working_days FROM leave_requests"
    seen = execute(sql, "secure", *MANAGER)["rows"]                          # the database alone, without the validator
    others = [r for r in seen if r[0] != 24]
    assert len(others) > 20 and all(r[1] is None and r[2] and r[3] for r in others)
    assert all(r[1] for r in seen if r[0] == 24)
    assert all(r[1] for r in execute(sql, "secure", *HR)["rows"])
    assert all(r[1] for r in execute(sql, "secure", *EMPLOYEE)["rows"])
    team = "FROM leave_requests l JOIN employees e ON e.employee_id = l.employee_id WHERE e.manager_id = 24"
    assert rows(f"SELECT e.first_name, e.last_name, l.start_date, l.end_date {team}", MANAGER)
    assert rows("SELECT b.taken_days FROM leave_balances b JOIN employees e ON e.employee_id = b.employee_id "
                "WHERE e.manager_id = 24 AND b.leave_type_code = 'CP'", MANAGER)
    with pytest.raises(AccessDenied):                                        # not a wrong zero
        check(f"SELECT SUM(l.working_days) {team} AND l.leave_type_code = 'MAL'", *MANAGER)
    for query in (f"SELECT e.last_name, l.leave_type_code {team}", f"SELECT e.last_name {team} AND l.leave_type_code IN ('CP', 'MAL')",
                  "SELECT e.last_name, t.label FROM leave_requests l JOIN leave_types t USING (leave_type_code) "
                  "JOIN employees e ON e.employee_id = l.employee_id WHERE e.manager_id = 24"):
        with pytest.raises(SqlRejected, match="without leave_type_code"):
            check(query, *MANAGER)
    assert rows("SELECT leave_type_code FROM leave_requests WHERE employee_id = 24", MANAGER) == ref(
        "SELECT leave_type_code FROM leave_requests WHERE employee_id = 24")
    assert rows("SELECT SUM(working_days) FROM leave_requests WHERE leave_type_code = 'MAL'", MANAGER)[0][0] > 0      # company statistics


def test_a_manager_claiming_to_be_an_employee_gets_employee_rights():
    assert execute("SELECT DISTINCT employee_id FROM leave_requests", "secure", 24, "employee")["rows"] in ([], [[24]])


def test_birth_dates_are_for_statistics_only():
    with pytest.raises(AccessDenied):
        check("SELECT count(birth_date) FROM employees WHERE last_name = 'Dubois'", *HR)
    assert rows("SELECT birth_date FROM employees WHERE employee_id = 60", HR) == [[None]]
    assert execute("SELECT count(birth_date) FROM employees", "secure", *HR)["rows"] == [[1]]
    age = rows("SELECT ROUND(AVG(EXTRACT(YEAR FROM AGE(CURRENT_DATE, birth_date))), 1) FROM employees WHERE termination_date IS NULL", HR)
    assert 25 < age[0][0] < 60


# ------------------------------------------------------------------ groups of 5
def test_small_groups_are_hidden_from_employees():
    sql = ("SELECT d.code, COUNT(*) FROM employees e JOIN departments d ON d.department_id = e.department_id "
           "WHERE e.termination_date IS NULL GROUP BY d.code")
    everyone, employee = dict(rows(sql, HR)), dict(rows(sql, EMPLOYEE))
    assert everyone["DG"] == 4 and "DG" not in employee
    assert employee == {k: v for k, v in everyone.items() if v >= 5}


@pytest.mark.parametrize("sql", [
    "SELECT AVG(base_salary) FROM current_salaries", "SELECT AVG(rating) FROM performance_reviews",
    "SELECT hire_date FROM employees", "SELECT last_name, birth_date FROM employees"])
def test_employee_is_denied(sql):
    with pytest.raises(AccessDenied):
        check(sql, *EMPLOYEE)


@pytest.mark.parametrize("sql", [
    "SELECT MAX(working_days) FROM leave_requests",
    "SELECT SUM(CASE WHEN birth_date = '1972-09-18' THEN 1 END) FROM employees",
    "SELECT COUNT(*) FILTER (WHERE birth_date = '1972-09-18') FROM employees",
    "SELECT d.name, (SELECT e.birth_date FROM employees e WHERE e.department_id = d.department_id LIMIT 1) FROM departments d",
    "SELECT COUNT(*) FROM employees WHERE EXISTS (SELECT 1 FROM leave_requests l WHERE l.leave_type_code = 'MAT')",
    "SELECT COUNT(*) FROM departments WHERE (SELECT l.working_days FROM leave_requests l LIMIT 1) > 3",
    "SELECT AVG(x.d) FROM (SELECT working_days AS d FROM leave_requests) x"])
def test_statistics_that_could_reveal_one_person_are_rejected(sql):
    with pytest.raises((SqlRejected, AccessDenied)):
        check(sql, *EMPLOYEE)


def test_the_five_person_rule_survives_a_having_with_or():
    sql = "SELECT department_id, COUNT(*) FROM employees WHERE termination_date IS NULL GROUP BY department_id HAVING COUNT(*) > 0 OR 1 = 1"
    assert min(n for _, n in rows(sql, EMPLOYEE)) >= 5


def test_select_star_hides_confidential_columns():
    for row in run("SELECT * FROM employees", *EMPLOYEE)[1]["rows"]:
        assert row[0] == 60 or row[9:12] == [None] * 3


def test_one_person_joined_to_everybody_returns_nothing():
    sql = ("SELECT AVG(l.working_days) FROM leave_requests l CROSS JOIN employees e JOIN employees x ON x.employee_id = l.employee_id "
           "WHERE x.birth_date = '1972-09-18'")
    assert rows(sql, EMPLOYEE) == []


def test_manager_salary_average_only_for_a_large_enough_own_team():
    sql = "SELECT ROUND(AVG(c.base_salary), 0) FROM current_salaries c JOIN employees e ON e.employee_id = c.employee_id WHERE e.manager_id = {}"
    team = ref("SELECT COUNT(*) FROM employees WHERE manager_id = 24 AND termination_date IS NULL")[0][0]
    got = rows(sql.format(24), MANAGER)
    assert (len(got) == 1 and got[0][0] > 0) if team >= 5 else got == []
    with pytest.raises(AccessDenied):                     # someone else's team
        check(sql.format(86), *MANAGER)


def test_questions_about_a_colleague_are_refused_not_answered_with_zero():
    sql = "SELECT COUNT(*) FROM leave_requests l JOIN employees e ON e.employee_id = l.employee_id WHERE e.last_name = 'Fournier'"
    with pytest.raises(AccessDenied):
        check(sql, *EMPLOYEE)
    assert rows("SELECT COUNT(*) FROM leave_requests WHERE employee_id = 60", EMPLOYEE) == ref(
        "SELECT COUNT(*) FROM leave_requests WHERE employee_id = 60")


# ------------------------------------------------------------------ same results as the reference database
EXAMPLES = [json.loads(line) for line in (DATA / "nl2sql_seed/examples.jsonl").read_text(encoding="utf-8").splitlines() if line]


@pytest.mark.parametrize("example", EXAMPLES, ids=[e["question"][:40] for e in EXAMPLES])
def test_seed_examples_match_sqlite(example):
    norm = lambda table: sorted([[round(v, 1) if isinstance(v, (int, float)) else str(v) for v in r] for r in table], key=str)
    assert norm(rows(example["sql"], HR)) == norm(ref(example["sql"]))


def test_checked_sql_never_names_a_restricted_table():
    for e in EXAMPLES:
        assert not re.search("employee_private|app_config", check(e["sql"], *HR).sql)
