"""Check SQL written by the model before it runs. Anything not explicitly allowed is refused.

Two modes:
  secure  the database shows only the rows and columns this user may read.
  stats   company-wide aggregates for people who may not read the rows. No names, and every group needs 5 people.
PostgreSQL enforces the access rules (db/security.sql). The 5-person rule lives here, because it depends on the query.
"""
from dataclasses import dataclass

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.scope import Scope, build_scope

REFERENCE_DATE = "2026-12-01"
MAX_ROWS = 200
MIN_GROUP = 5

PERSON = {"employees", "salaries", "current_salaries", "leave_requests", "leave_balances", "training_enrollments",
          "performance_reviews"}
TABLES = PERSON | {"sites", "departments", "job_positions", "salary_grid", "leave_types", "trainings", "job_postings",
                   "applications"}
RESTRICTED = {"employee_private", "app_config"}
SALARY = {"salaries", "current_salaries"}
NAMES = {"first_name", "last_name", "work_email", "employee_code"}
IDS = {"employee_id", "manager_id", "approver_id", "reviewer_id", "head_employee_id"}
LEAVE_CODES = {"CP", "RTT", "MAL", "MAT", "PAT", "SS", "FAM"}
CONFIDENTIAL = {"gender", "birth_date", "hire_date", "termination_reason", "contract_type", "work_mode", "fte"}

FUNCTIONS = {"COUNT", "SUM", "AVG", "MIN", "MAX", "ROUND", "ABS", "CEIL", "FLOOR", "COALESCE", "NULLIF", "GREATEST", "LEAST",
             "CAST", "TRY_CAST", "CASE", "IF", "EXTRACT", "DATE_PART", "DATE_TRUNC", "TIMESTAMP_TRUNC", "AGE", "TO_CHAR",
             "TIME_TO_STR", "LOWER", "UPPER", "TRIM", "LENGTH", "CONCAT", "CONCAT_WS", "SUBSTRING", "UNACCENT", "EXISTS",
             "AND", "OR", "XOR", "ROW_NUMBER", "RANK", "DENSE_RANK", "LAG", "LEAD", "PERCENTILE_CONT", "STDDEV",
             "MAKE_DATE", "DATE", "DATE_FROM_PARTS"}
NOT_A_READ = (exp.DML, exp.DDL, exp.Command, exp.Into, exp.Lock, exp.Set, exp.Copy, exp.Placeholder, exp.Parameter)


class SqlRejected(Exception):
    """The query is malformed or uses something we do not allow. The model may try again."""


class AccessDenied(Exception):
    """The query asks for data this user may not read. The bot must refuse, not retry."""


@dataclass
class Checked:
    sql: str
    mode: str          # "secure" or "stats"
    grouped: bool      # stats only: small groups may be missing from the result


def check(sql: str, employee_id: int, role: str) -> Checked:
    try:
        statements = [s for s in sqlglot.parse(sql, read="postgres") if s is not None]
    except sqlglot.errors.SqlglotError as e:
        raise SqlRejected(f"syntax error: {e}") from None
    if len(statements) != 1:
        raise SqlRejected("exactly one statement is allowed")
    tree = statements[0]
    _check_allowlist(tree)
    _check_leave_filter(tree)
    _freeze_today(tree)
    try:
        root = build_scope(tree)
    except sqlglot.errors.SqlglotError as e:
        raise SqlRejected(f"cannot analyse the query: {e}") from None
    if root is None:
        raise SqlRejected("only SELECT is allowed")

    tables = {t.name.lower() for t in tree.find_all(exp.Table)}
    columns = {c.name.lower() for c in tree.find_all(exp.Column)}
    literal_ids = _literal_ids(tree)
    about_me = ("employee_id", str(employee_id)) in literal_ids
    mode = _choose_mode(root, tables, columns, literal_ids, employee_id, role)

    if mode == "stats":
        if columns & NAMES:
            raise AccessDenied("this information is only available as statistics")
        if role == "employee" and tables & (SALARY | {"performance_reviews"}):
            raise AccessDenied("salary and review statistics are not available to employees")
        if role == "manager" and "performance_reviews" in tables:
            raise AccessDenied("managers may only read the reviews of their own team")
        _protect_small_groups(root, employee_id)
    elif not about_me and (role == "employee" and tables & PERSON - {"employees"} or role == "manager" and tables & SALARY):
        # The views would return nothing or count only the user's own rows: refusing is honest, a wrong zero is not.
        raise AccessDenied("this data about other people is not available to this user")
    elif role == "manager" and "leave_requests" in tables and not about_me and _uses_leave_type(tree):
        # The database hides the type, so a count of sick days would be a wrong zero.
        codes = {v.name.upper() for v in tree.find_all(exp.Literal)} & LEAVE_CODES
        if codes and not codes & {"CP", "RTT"}:
            raise AccessDenied("managers may not read the type of leave of their team")
        raise SqlRejected("managers may not read the type of leave of their team: write the query without leave_type_code and "
                          "leave_types, or choose the route refuse when the question is about the type or the reason")
    elif role != "hr_admin" and columns & CONFIDENTIAL and "employees" in tables and not about_me:
        # The database would hide these values anyway. Refusing is clearer than an empty answer.
        raise AccessDenied("this employee information is confidential")

    _limit(tree)
    return Checked(tree.sql(dialect="postgres"), mode, mode == "stats" and tree.find(exp.Group) is not None)


def _check_allowlist(tree: exp.Expression) -> None:
    if not isinstance(tree, (exp.Select, exp.SetOperation)):
        raise SqlRejected("only SELECT is allowed")
    if bad := tree.find(*NOT_A_READ):
        raise SqlRejected(f"not allowed in a read-only query: {bad.key}")
    names = {i.name.lower() for i in tree.find_all(exp.Identifier)}
    if names & RESTRICTED:
        raise AccessDenied("restricted table")
    if not tree.find(exp.Table):
        raise SqlRejected("the query reads no table: write the complete query")      # the model sometimes writes a placeholder
    ctes = {c.alias.lower() for c in tree.find_all(exp.CTE)}
    if ctes & TABLES:
        raise SqlRejected("a CTE may not reuse a table name")
    for table in tree.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier):
            raise SqlRejected("functions are not allowed as tables")
        if table.db or table.catalog:
            raise SqlRejected("write table names without a schema")
        if table.name.lower() not in TABLES | ctes:
            raise SqlRejected(f"unknown table: {table.name}")
    for func in tree.find_all(exp.Func):
        name = func.name if isinstance(func, exp.Anonymous) else func.sql_name()
        if name.upper() not in FUNCTIONS and not isinstance(func, (exp.CurrentDate, exp.CurrentTimestamp)):
            raise SqlRejected(f"function not allowed: {name}")


def _check_leave_filter(tree: exp.Expression) -> None:
    """A leave type searched by its name finds nothing when the name is guessed, and the user would read "no result"."""
    if not any(t.name.lower() == "leave_types" for t in tree.find_all(exp.Table)):
        return
    for test in tree.find_all(exp.EQ, exp.NEQ, exp.In, exp.Like, exp.ILike):
        if test.find(exp.Literal) and any(c.name.lower() == "label" for c in test.find_all(exp.Column)):
            raise SqlRejected("filter leave types with leave_type_code ('CP', 'RTT', 'MAL', 'MAT', 'PAT', 'SS', 'FAM'), not with label")


def _uses_leave_type(tree: exp.Expression) -> bool:
    return any(i.name.lower() in {"leave_type_code", "leave_types"} for i in tree.find_all(exp.Identifier))


def _freeze_today(tree: exp.Expression) -> None:
    """The challenge runs on 2026-12-01, whatever the real date is."""
    for node in list(tree.find_all(exp.CurrentDate, exp.CurrentTimestamp)):
        node.replace(exp.cast(exp.Literal.string(REFERENCE_DATE), "date"))


def _literal_ids(tree: exp.Expression) -> set[tuple[str, str]]:
    """Pairs (id column, value) for every id compared with something other than a column or a subquery."""
    found = set()
    for col in tree.find_all(exp.Column):
        parent = col.parent
        while isinstance(parent, (exp.Paren, exp.Cast)):
            parent = parent.parent
        if col.name.lower() not in IDS or not isinstance(parent, (exp.Predicate, exp.Binary)):
            continue
        if isinstance(parent, exp.In):
            values = parent.expressions
        elif isinstance(parent, exp.EQ):
            values = [parent.right if parent.left.find(exp.Column) is col else parent.left]
        elif isinstance(parent, exp.Is):
            values = []
        else:
            values = [exp.Literal.string("?")]        # <, >, BETWEEN, arithmetic: not a plain lookup
        for v in values:
            if not v.find(exp.Column, exp.Select):
                found.add((col.name.lower(), v.name if isinstance(v, exp.Literal) else "?"))
    return found


# ------------------------------------------------------------------------------------------ secure or stats?
def _aggregates(scope: Scope) -> bool:
    if not isinstance(scope.expression, exp.Select):
        return False
    return bool(scope.expression.args.get("group")) or any(
        not a.find_ancestor(exp.Window) for a in scope.find_all(exp.AggFunc))


def _person_sources(scope: Scope) -> list[tuple[str, object]]:
    """Sources in FROM/JOIN that still have one row per person or per event of a person."""
    found = []
    for alias, (_, source) in scope.selected_sources.items():
        if isinstance(source, exp.Table) and source.name.lower() in PERSON or isinstance(source, Scope) and _raw(source):
            found.append((alias, source))
    return found


def _raw(scope: Scope) -> bool:
    """True when the result has rows about individual people."""
    if isinstance(scope.expression, exp.SetOperation):
        return any(_raw(s) for s in scope.union_scopes)
    return not _aggregates(scope) and bool(_person_sources(scope))


def _choose_mode(root, tables, columns, literal_ids, employee_id, role) -> str:
    if not tables & PERSON or _raw(root):
        return "secure"
    if role == "hr_admin":
        return "stats" if "birth_date" in columns else "secure"
    if columns & NAMES:
        return "secure"
    if role == "manager" and tables & SALARY and literal_ids <= {("manager_id", str(employee_id))}:
        return "stats"                                 # salary statistics on one's own team
    return "secure" if literal_ids else "stats"


# ------------------------------------------------------------------------------------------ groups of 5 or more
def _protect_small_groups(root: Scope, employee_id: int) -> None:
    tree = root.expression
    if tree.find(exp.SetOperation, exp.Window):
        raise SqlRejected("no UNION or window function in company statistics")
    if tree.find(exp.Case, exp.If, exp.Filter):
        raise SqlRejected("use WHERE or GROUP BY instead of CASE or FILTER in company statistics")
    if _literal_ids(tree) - {("manager_id", str(employee_id))}:
        raise AccessDenied("company statistics cannot target one person")

    for scope in list(root.traverse()):
        per_person = scope.is_subquery and _is_per_person_filter(scope)
        if _raw(scope):
            if scope.is_subquery and not per_person and not _is_id_list(scope):
                raise SqlRejected("this subquery could reveal one person")
            continue
        people = _person_sources(scope)
        if not people or per_person:
            continue
        for agg in scope.find_all(exp.AggFunc):
            if not isinstance(agg, (exp.Count, exp.Sum, exp.Avg)):
                raise SqlRejected("company statistics only allow COUNT, SUM and AVG")
        # Every source needs 5 people: otherwise joining one person to everybody would pass the check.
        for alias, source in people:
            if isinstance(source, Scope) and "employee_id" not in [n.lower() for n in source.expression.named_selects]:
                raise SqlRejected("keep employee_id in the subquery")
            scope.expression.having(f'COUNT(DISTINCT "{alias}".employee_id) >= {MIN_GROUP}', dialect="postgres", copy=False)


def _is_id_list(scope: Scope) -> bool:
    """x.employee_id IN (SELECT employee_id ...): the outer query still counts people."""
    parent = scope.expression.parent
    parent = parent.parent if isinstance(parent, exp.Subquery) else parent
    selects = scope.expression.selects
    return (isinstance(parent, exp.In) and isinstance(parent.this, exp.Column) and parent.this.name.lower() == "employee_id"
            and len(selects) == 1 and isinstance(selects[0], exp.Column) and selects[0].name.lower() == "employee_id")


def _is_per_person_filter(scope: Scope) -> bool:
    """A subquery in WHERE tied to the same employee as the outer row, e.g. "the latest salary of this person"."""
    if not scope.expression.find_ancestor(exp.Where) or not scope.parent or not _person_sources(scope.parent):
        return False
    inner, where = set(scope.selected_sources), scope.expression.args.get("where")
    if where is None:
        return False
    outer = {alias for alias, _ in _person_sources(scope.parent)}
    for part in where.this.flatten() if isinstance(where.this, exp.And) else [where.this]:
        if isinstance(part, exp.EQ) and all(isinstance(s, exp.Column) and s.name.lower() == "employee_id"
                                            for s in (part.left, part.right)):
            sides = {part.left.table, part.right.table}
            if sides & inner and (sides - inner) & outer:
                return True
    return False


def _limit(tree: exp.Expression) -> None:
    limit = tree.args.get("limit")
    value = limit.expression if isinstance(limit, exp.Limit) else None
    if limit is not None and not (isinstance(value, exp.Literal) and value.is_int):
        raise SqlRejected("LIMIT must be a number")
    if value is None or int(value.name) > MAX_ROWS:
        tree.limit(MAX_ROWS, copy=False)
