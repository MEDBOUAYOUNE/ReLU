-- Who can read what. This file is the access matrix of business_rules.md, enforced by PostgreSQL.
--   hris    original tables. No bot user can read them.
--   secure  views with the same table names, filtered by the current user.
--   stats   views without names, only used for aggregates over groups of 5 people or more.
--   authz   who the current user is. Written by the API, never by the SQL the model writes.

CREATE SCHEMA authz;
CREATE SCHEMA secure;
CREATE SCHEMA stats;

-- One row per open database connection. A SELECT cannot change it, unlike a session variable (set_config).
CREATE TABLE authz.identity (pid INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL, role TEXT NOT NULL);

CREATE FUNCTION authz.me() RETURNS INTEGER LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS
  'SELECT employee_id FROM authz.identity WHERE pid = pg_catalog.pg_backend_pid()';
CREATE FUNCTION authz.is_hr() RETURNS BOOLEAN LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS
  'SELECT COALESCE((SELECT role = ''hr_admin'' FROM authz.identity WHERE pid = pg_catalog.pg_backend_pid()), false)';
-- Direct and indirect reports still employed. Empty unless the role is manager.
CREATE FUNCTION authz.reports() RETURNS SETOF INTEGER LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
  WITH RECURSIVE team AS (
    SELECT e.employee_id FROM hris.employees e JOIN authz.identity i ON i.employee_id = e.manager_id
     WHERE i.pid = pg_catalog.pg_backend_pid() AND i.role = 'manager' AND e.termination_date IS NULL
    UNION
    SELECT e.employee_id FROM hris.employees e JOIN team t ON t.employee_id = e.manager_id WHERE e.termination_date IS NULL)
  SELECT employee_id FROM team $$;

-- ---------------------------------------------------------------- secure: rows and columns the user may read
-- Everyone sees the directory of current employees. Other columns are NULL unless the user may read them.
-- birth_date is only readable by its owner; HR uses it through stats.
CREATE VIEW secure.employees WITH (security_barrier) AS
SELECT e.employee_id, e.employee_code, e.first_name, e.last_name, e.work_email,
       e.department_id, e.position_id, e.manager_id, e.site_id,
       CASE WHEN v.full_row THEN e.gender END AS gender,
       CASE WHEN e.employee_id = v.me THEN e.birth_date END AS birth_date,
       CASE WHEN v.full_row THEN e.hire_date END AS hire_date,
       e.termination_date,                              -- always NULL for non-HR: they only see current employees
       CASE WHEN v.full_row THEN e.termination_reason END AS termination_reason,
       CASE WHEN v.full_row THEN e.contract_type END AS contract_type,
       CASE WHEN v.full_row THEN e.work_mode END AS work_mode,
       CASE WHEN v.full_row THEN e.fte END AS fte,
       CASE WHEN v.full_row OR e.employee_id IN (SELECT authz.reports()) THEN e.status END AS status
FROM hris.employees e
CROSS JOIN LATERAL (SELECT (SELECT authz.me()) AS me,
                           (SELECT authz.is_hr()) OR e.employee_id = (SELECT authz.me()) AS full_row) v
WHERE (SELECT authz.is_hr()) OR e.termination_date IS NULL;

CREATE VIEW secure.salaries WITH (security_barrier) AS
SELECT * FROM hris.salaries WHERE (SELECT authz.is_hr()) OR employee_id = (SELECT authz.me());

-- Own rows, rows of one's reports (managers), everything (HR).
-- Leave policy, section 5: medical information never goes to a manager. The type of every request of a report is hidden, not only
-- sick leave: if a single type were hidden, an empty type would mean "sick".
CREATE VIEW secure.leave_requests WITH (security_barrier) AS
SELECT request_id, employee_id,
       CASE WHEN (SELECT authz.is_hr()) OR employee_id = (SELECT authz.me()) THEN leave_type_code END AS leave_type_code,
       start_date, end_date, working_days, status, approver_id, created_at
  FROM hris.leave_requests
 WHERE (SELECT authz.is_hr()) OR employee_id = (SELECT authz.me()) OR employee_id IN (SELECT authz.reports());
CREATE VIEW secure.leave_balances WITH (security_barrier) AS SELECT * FROM hris.leave_balances
 WHERE (SELECT authz.is_hr()) OR employee_id = (SELECT authz.me()) OR employee_id IN (SELECT authz.reports());
CREATE VIEW secure.training_enrollments WITH (security_barrier) AS SELECT * FROM hris.training_enrollments
 WHERE (SELECT authz.is_hr()) OR employee_id = (SELECT authz.me()) OR employee_id IN (SELECT authz.reports());
CREATE VIEW secure.performance_reviews WITH (security_barrier) AS SELECT * FROM hris.performance_reviews
 WHERE (SELECT authz.is_hr()) OR employee_id = (SELECT authz.me()) OR employee_id IN (SELECT authz.reports());

-- ---------------------------------------------------------------- stats: no names, no free text
CREATE VIEW stats.employees AS
SELECT employee_id, gender, birth_date, hire_date, termination_date, termination_reason, contract_type,
       department_id, position_id, manager_id, site_id, work_mode, fte, status FROM hris.employees;
CREATE VIEW stats.salaries WITH (security_barrier) AS
SELECT * FROM hris.salaries WHERE (SELECT authz.is_hr()) OR employee_id IN (SELECT authz.reports());
CREATE VIEW stats.performance_reviews WITH (security_barrier) AS
SELECT review_id, employee_id, review_year, rating, objectives_met_pct FROM hris.performance_reviews
 WHERE (SELECT authz.is_hr());
CREATE VIEW stats.leave_requests AS
SELECT request_id, employee_id, leave_type_code, start_date, end_date, working_days, status, created_at FROM hris.leave_requests;
CREATE VIEW stats.leave_balances AS SELECT * FROM hris.leave_balances;
CREATE VIEW stats.training_enrollments AS SELECT * FROM hris.training_enrollments;

-- ---------------------------------------------------------------- reference tables: the same for everyone
DO $$
DECLARE s TEXT; t TEXT;
BEGIN
  FOREACH s IN ARRAY ARRAY['secure', 'stats'] LOOP
    FOREACH t IN ARRAY ARRAY['sites','departments','job_positions','salary_grid','leave_types','trainings','job_postings'] LOOP
      EXECUTE format('CREATE VIEW %I.%I AS SELECT * FROM hris.%I', s, t, t);
    END LOOP;
    -- Rule R4: the salary in force on the reference date. Inherits the access rules of <schema>.salaries.
    EXECUTE format('CREATE VIEW %I.current_salaries WITH (security_barrier) AS SELECT DISTINCT ON (employee_id) employee_id, '
      'effective_date, base_salary, bonus_target_pct FROM %I.salaries WHERE effective_date <= DATE ''2026-12-01'' '
      'ORDER BY employee_id, effective_date DESC', s, s);
  END LOOP;
END $$;
-- Only HR sees candidate references.
CREATE VIEW secure.applications WITH (security_barrier) AS
SELECT application_id, posting_id, CASE WHEN (SELECT authz.is_hr()) THEN candidate_ref END AS candidate_ref,
       source, stage, applied_date, last_update FROM hris.applications;
CREATE VIEW stats.applications AS
SELECT application_id, posting_id, source, stage, applied_date, last_update FROM hris.applications;

-- ---------------------------------------------------------------- what the API stores (kept between restarts)
CREATE SCHEMA IF NOT EXISTS app;
CREATE TABLE IF NOT EXISTS app.interactions (
  message_id UUID PRIMARY KEY, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  session_id TEXT NOT NULL, employee_id INTEGER NOT NULL, role TEXT NOT NULL,
  question TEXT NOT NULL, rewritten_question TEXT, route TEXT, sql TEXT, answer TEXT,
  refused BOOLEAN NOT NULL DEFAULT false, details JSONB NOT NULL DEFAULT '{}', latency_ms INTEGER);
CREATE INDEX IF NOT EXISTS interactions_session ON app.interactions (session_id, created_at);
CREATE TABLE IF NOT EXISTS app.feedback (
  feedback_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  message_id UUID, session_id TEXT NOT NULL, employee_id INTEGER NOT NULL, role TEXT NOT NULL,
  rating INTEGER, correction TEXT, status TEXT NOT NULL DEFAULT 'received');
-- Terms learned from feedback. scope 0 = everyone (taught by HR), otherwise the employee who taught it.
CREATE TABLE IF NOT EXISTS app.learned_terms (
  scope INTEGER NOT NULL, term_key TEXT NOT NULL, term TEXT NOT NULL, definition TEXT NOT NULL,
  author_id INTEGER NOT NULL, learned_at TIMESTAMPTZ NOT NULL DEFAULT now(), PRIMARY KEY (scope, term_key));
-- How each user wants to be answered. The checks repeat memory/preferences.py: no free text can be stored.
CREATE TABLE IF NOT EXISTS app.preferences (
  employee_id INTEGER NOT NULL, name TEXT NOT NULL, value TEXT NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (employee_id, name),
  CHECK ((name = 'language' AND value IN ('fr', 'en')) OR (name = 'length' AND value IN ('short', 'detailed'))));
-- Login accounts. The role is set here by HR, never taken from a request. Passwords are stored as scrypt hashes only.
CREATE TABLE IF NOT EXISTS app.accounts (
  employee_id INTEGER PRIMARY KEY, role TEXT NOT NULL CHECK (role IN ('employee', 'manager', 'hr_admin')),
  password_hash TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
-- Login sessions. Only a hash of the token is stored, so a copy of the table cannot be used to log in.
CREATE TABLE IF NOT EXISTS app.sessions (
  token_hash TEXT PRIMARY KEY, employee_id INTEGER NOT NULL, role TEXT NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now());

-- ---------------------------------------------------------------- database users
-- relu_app writes identities and logs, and cannot read HR data. The two readers can only SELECT from their own schema.
GRANT USAGE ON SCHEMA authz, app TO relu_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON authz.identity TO relu_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA app TO relu_app;
GRANT USAGE ON SCHEMA secure TO relu_secure;
GRANT SELECT ON ALL TABLES IN SCHEMA secure TO relu_secure;
GRANT USAGE ON SCHEMA stats TO relu_stats;
GRANT SELECT ON ALL TABLES IN SCHEMA stats TO relu_stats;
