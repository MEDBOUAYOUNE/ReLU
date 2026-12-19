"""Load the HR data, then create the views and database users. Runs at every start; keeps the `app` schema."""
import csv
import os
from pathlib import Path

import psycopg
from psycopg import sql

from ingestion.load import load_documents, load_examples

TABLES = ["sites", "departments", "job_positions", "salary_grid", "employees", "employee_private", "salaries",
          "leave_types", "leave_requests", "leave_balances", "trainings", "training_enrollments",
          "performance_reviews", "job_postings", "applications", "app_config"]
USERS = {"relu_app": ("APP_PASSWORD", "app"), "relu_secure": ("RO_PASSWORD", "secure, public"),
         "relu_stats": ("RO_PASSWORD", "stats, public")}


def create_users(cur) -> None:
    for name, (password, search_path) in USERS.items():
        user = sql.Identifier(name)
        if not cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [name]).fetchone():
            cur.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE").format(user))
        cur.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(user, sql.Literal(os.environ[password])))
        cur.execute(sql.SQL("ALTER ROLE {} SET search_path = " + search_path).format(user))
        if name != "relu_app":
            cur.execute(sql.SQL("ALTER ROLE {} SET default_transaction_read_only = on").format(user))
            cur.execute(sql.SQL("ALTER ROLE {} SET statement_timeout = '5s'").format(user))


def load_hris(cur, folder: Path) -> None:
    cur.execute("CREATE SCHEMA hris")
    cur.execute("SET LOCAL search_path = hris")
    cur.execute((folder / "schema.sql").read_text(encoding="utf-8"))
    for table in TABLES:
        path = folder / "csv" / f"{table}.csv"
        with open(path, encoding="utf-8") as f:
            columns = next(csv.reader(f))
        copy = sql.SQL("COPY {} ({}) FROM STDIN WITH (FORMAT csv, HEADER true, NULL '')").format(
            sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, columns)))
        with cur.copy(copy) as out:
            out.write(path.read_bytes())
        print(f"{table:<22}{cur.execute(sql.SQL('SELECT count(*) FROM {}').format(sql.Identifier(table))).fetchone()[0]:>6} rows")
    cur.execute("SET LOCAL search_path = public")


DEMO_ACCOUNTS = [(35, "employee"), (25, "manager"), (13, "hr_admin")]   # active employees used in the demo


def create_demo_accounts(cur, password: str) -> None:
    """Demo logins: the same password for all three, stored as a scrypt hash. Override DEMO_PASSWORD in .env."""
    from api.auth import hash_password
    digest = hash_password(password)
    for employee_id, role in DEMO_ACCOUNTS:
        cur.execute("INSERT INTO app.accounts (employee_id, role, password_hash) VALUES (%s, %s, %s) "
                    "ON CONFLICT (employee_id) DO UPDATE SET role = EXCLUDED.role, password_hash = EXCLUDED.password_hash",
                    [employee_id, role, digest])
    print(f"demo accounts: {len(DEMO_ACCOUNTS)}")


def main() -> None:
    # One transaction: the database is either fully ready or unchanged.
    with psycopg.connect(os.environ["ADMIN_URL"]) as con, con.cursor() as cur:
        cur.execute("DROP SCHEMA IF EXISTS secure, stats, authz, hris CASCADE")
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector; CREATE EXTENSION IF NOT EXISTS unaccent")
        create_users(cur)
        load_hris(cur, Path(os.environ["DATA_DIR"]) / "hris")
        cur.execute((Path(__file__).parent / "security.sql").read_text(encoding="utf-8"))
        create_demo_accounts(cur, os.environ.get("DEMO_PASSWORD", "demo-local"))
        load_documents(cur, Path(os.environ["DATA_DIR"]) / "sharepoint")
        load_examples(cur, Path(os.environ["DATA_DIR"]) / "nl2sql_seed" / "examples.jsonl")
    print("database ready")


if __name__ == "__main__":
    main()
