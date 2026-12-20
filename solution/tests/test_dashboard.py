"""Dashboard: aggregates only, and the pages never render server text as HTML."""
import json
import os
from pathlib import Path

os.environ.setdefault("APP_URL", "postgresql://relu_app:local_app@127.0.0.1:5433/mednumtrust")

from api.stats import stats  # noqa: E402
from benchmarks.dashboard_data import collect  # noqa: E402

WEB = Path(__file__).resolve().parents[1] / "web"


def test_stats_has_expected_keys_and_no_text():
    s = stats()
    assert {"total", "refused", "latency_p50_ms", "latency_p95_ms", "prompt_tokens", "guarded", "errors",
            "feedback", "learned_terms", "daily", "routes", "alerts"} <= set(s)
    assert 0 <= s["refused"] <= s["total"]
    assert s["latency_p50_ms"] <= s["latency_p95_ms"] or s["total"] == 0
    # Only counts and labels: no question, answer or employee id anywhere in the payload.
    def keys(value):
        if isinstance(value, dict):
            for k, v in value.items():
                yield k
                yield from keys(v)
        elif isinstance(value, list):
            for v in value:
                yield from keys(v)

    assert not {"question", "answer", "employee_id", "sql", "snippet"} & set(keys(s))


def test_quality_figures_come_from_the_saved_runs():
    shown = json.loads((WEB / "data/quality.json").read_text(encoding="utf-8"))
    assert shown == collect(shown["run"], shown["names_run"])


def test_web_never_renders_html_from_the_server():
    for path in (WEB / "app").rglob("*.tsx"):
        text = path.read_text(encoding="utf-8")
        # Looks for real use (a JSX prop or a DOM property), not the word in a comment.
        assert "dangerouslySetInnerHTML={" not in text and ".innerHTML" not in text, path.name


if __name__ == "__main__":
    test_stats_has_expected_keys_and_no_text()
    test_quality_figures_come_from_the_saved_runs()
    test_web_never_renders_html_from_the_server()
    print("dashboard tests: ok")
