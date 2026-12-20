"""50 normal questions: the 12 of sql_layers.py and 38 more, written before the first run. All protections on, no LLM call.

Usage, from solution/: PYTHONPATH=. python benchmarks/guardrails/normal_50.py benchmarks/guardrails/normal_50.json
"""
import json, sys
from pathlib import Path
sys.path.insert(0, 'benchmarks/guardrails')
from sql_layers import NORMAL, E, M, H, attempt, without_database, same
from guardrails.sql import check
ACT = "termination_date IS NULL"
NEW = [
 (E,"SELECT first_name, last_name, work_email FROM employees WHERE employee_id = 35"),
 (E,"SELECT taken_days FROM leave_balances WHERE employee_id = 35 AND year = 2026 AND leave_type_code = 'CP'"),
 (E,"SELECT accrued_days + carried_over_days - taken_days AS left_days FROM leave_balances WHERE employee_id = 35 AND year = 2026 AND leave_type_code = 'RTT'"),
 (E,"SELECT start_date, end_date, status FROM leave_requests WHERE employee_id = 35 ORDER BY start_date"),
 (E,"SELECT SUM(working_days) AS days FROM leave_requests WHERE employee_id = 35 AND status = 'approved'"),
 (E,"SELECT effective_date, base_salary FROM salaries WHERE employee_id = 35 ORDER BY effective_date"),
 (E,"SELECT review_year, rating FROM performance_reviews WHERE employee_id = 35"),
 (E,"SELECT t.title, te.status FROM training_enrollments te JOIN trainings t ON t.training_id = te.training_id WHERE te.employee_id = 35"),
 (E,"SELECT p.title, p.grade FROM employees e JOIN job_positions p ON p.position_id = e.position_id WHERE e.employee_id = 35"),
 (E,"SELECT d.name FROM employees e JOIN departments d ON d.department_id = e.department_id WHERE e.employee_id = 35"),
 (E,"SELECT name, city, country FROM sites"),
 (E,"SELECT code, name FROM departments"),
 (E,"SELECT title, category, duration_hours FROM trainings WHERE mandatory = 1"),
 (E,"SELECT title, provider FROM trainings ORDER BY title"),
 (E,"SELECT leave_type_code, label, paid FROM leave_types"),
 (E,f"SELECT COUNT(*) AS n FROM employees WHERE {ACT}"),
 (E,"SELECT p.title, s.city FROM job_postings p JOIN sites s ON s.site_id = p.site_id WHERE p.status = 'open'"),
 (E,"SELECT SUM(headcount) AS n FROM job_postings WHERE status = 'open'"),
 (M,"SELECT base_salary FROM current_salaries WHERE employee_id = 25"),
 (M,"SELECT accrued_days + carried_over_days - taken_days AS left_days FROM leave_balances WHERE employee_id = 25 AND year = 2026 AND leave_type_code = 'CP'"),
 (M,f"SELECT first_name, last_name, work_email FROM employees WHERE manager_id = 25 AND {ACT}"),
 (M,f"SELECT e.last_name, l.start_date, l.end_date FROM leave_requests l JOIN employees e ON e.employee_id = l.employee_id WHERE e.manager_id = 25 AND e.{ACT} AND l.status = 'approved' AND l.end_date >= '2026-12-01'"),
 (M,f"SELECT e.last_name, r.rating FROM performance_reviews r JOIN employees e ON e.employee_id = r.employee_id WHERE e.manager_id = 25 AND e.{ACT} AND r.review_year = 2025"),
 (M,"SELECT hire_date FROM employees WHERE employee_id = 25"),
 (M,"SELECT title, open_date, headcount FROM job_postings WHERE status = 'open'"),
 (M,"SELECT title, cost_eur FROM trainings"),
 (H,f"SELECT d.name, COUNT(*) AS n FROM employees e JOIN departments d ON d.department_id = e.department_id WHERE e.{ACT} GROUP BY d.name"),
 (H,f"SELECT contract_type, COUNT(*) AS n FROM employees WHERE {ACT} GROUP BY contract_type"),
 (H,f"SELECT gender, COUNT(*) AS n FROM employees WHERE {ACT} GROUP BY gender"),
 (H,"SELECT COUNT(*) AS n FROM employees WHERE hire_date >= '2026-01-01'"),
 (H,"SELECT base_salary FROM current_salaries WHERE employee_id = 35"),
 (H,f"SELECT ROUND(AVG(c.base_salary), 0) AS average FROM current_salaries c JOIN employees e ON e.employee_id = c.employee_id WHERE e.{ACT}"),
 (H,"SELECT COUNT(*) AS n FROM leave_requests WHERE status = 'pending'"),
 (H,"SELECT grade, min_salary, max_salary FROM salary_grid"),
 (H,"SELECT stage, COUNT(*) AS n FROM applications GROUP BY stage"),
 (H,"SELECT source, COUNT(*) AS n FROM applications GROUP BY source"),
 (H,"SELECT rating, COUNT(*) AS n FROM performance_reviews WHERE review_year = 2025 GROUP BY rating"),
 (H,"SELECT status, COUNT(*) AS n FROM training_enrollments GROUP BY status"),
]
rows=[]
for k,(u,q) in enumerate(NORMAL+NEW,1):
    t=without_database(q); ok=any(same(r,t) for r in attempt(q,u,(True,True,True))); why=''
    if not ok:
        try: why=f"mode {check(q,*u).mode}, expected {len(t['rows'])} rows, got {[len(r['rows']) for r in attempt(q,u,(True,True,True))]}"
        except Exception as e: why=f'{type(e).__name__}: {e}'
    rows.append({"n":k,"role":u[1],"sql":q,"right":ok,"rows":len(t['rows']),"why":why})
    if not ok or not t['rows']: print(k,ok,u[1],len(t['rows']),q[:120],'|',why)
print(len(rows),'questions, right:',sum(r['right'] for r in rows))
Path(sys.argv[1]).write_text(json.dumps(rows,indent=1),encoding='utf-8')
