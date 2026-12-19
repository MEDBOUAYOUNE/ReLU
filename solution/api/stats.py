"""Aggregates for the dashboard. Counts and rates only: no question text, no answers, no employee ids."""
from db.client import pool

SUMMARY = """
SELECT count(*),
       count(*) FILTER (WHERE refused),
       coalesce(percentile_cont(0.5) WITHIN GROUP (ORDER BY latency_ms), 0)::int,
       coalesce(percentile_cont(0.95) WITHIN GROUP (ORDER BY latency_ms), 0)::int,
       coalesce(sum((details->'usage'->>'prompt_tokens')::int), 0)::int,
       count(*) FILTER (WHERE jsonb_typeof(details->'guardrail') = 'array'
                        AND jsonb_array_length(details->'guardrail') > 0),
       count(*) FILTER (WHERE details->>'error' IS NOT NULL)
FROM app.interactions
"""

DAILY = """
SELECT to_char(created_at::date, 'YYYY-MM-DD'), count(*)
FROM app.interactions
WHERE created_at >= now() - interval '14 days'
GROUP BY 1 ORDER BY 1
"""

ROUTES = "SELECT coalesce(route, 'inconnu'), count(*) FROM app.interactions GROUP BY 1 ORDER BY 2 DESC"

# Guardrail findings are short labels such as "blocked: ...", "replaced: ...", "cleaned: ...".
ALERTS = """
SELECT g, count(*)
FROM app.interactions,
     jsonb_array_elements_text(CASE WHEN jsonb_typeof(details->'guardrail') = 'array'
                                    THEN details->'guardrail' ELSE '[]'::jsonb END) AS g
GROUP BY g ORDER BY 2 DESC LIMIT 10
"""

FEEDBACK = """
SELECT count(*), count(*) FILTER (WHERE rating > 0), count(*) FILTER (WHERE rating < 0)
FROM app.feedback
"""

TERMS = "SELECT count(*) FROM app.learned_terms"


def stats() -> dict:
    with pool("APP_URL").connection() as con:
        total, refused, p50, p95, prompt_tokens, guarded, errors = con.execute(SUMMARY).fetchone()
        daily = con.execute(DAILY).fetchall()
        routes = con.execute(ROUTES).fetchall()
        alerts = con.execute(ALERTS).fetchall()
        fb_total, fb_up, fb_down = con.execute(FEEDBACK).fetchone()
        terms = con.execute(TERMS).fetchone()[0]
    return {
        "total": total, "refused": refused,
        "latency_p50_ms": p50, "latency_p95_ms": p95,
        "prompt_tokens": prompt_tokens, "guarded": guarded, "errors": errors,
        "feedback": {"total": fb_total, "up": fb_up, "down": fb_down},
        "learned_terms": terms,
        "daily": [{"day": d, "questions": n} for d, n in daily],
        "routes": [{"route": r, "count": n} for r, n in routes],
        "alerts": [{"category": g, "count": n} for g, n in alerts],
    }
