"""Rules that depend on who asks: the facts come from the database, for the user of the request only."""
import os
from datetime import date

import pytest

for name, user in {"APP_URL": "relu_app:local_app", "SECURE_URL": "relu_secure:local_ro", "STATS_URL": "relu_stats:local_ro"}.items():
    os.environ.setdefault(name, f"postgresql://{user}@127.0.0.1:5433/mednumtrust")

import bot
from rag.profile import NEW_YEAR, TODAY, facts, seniority

PLAN = {"language": "fr", "question": "Ai-je des RTT ?", "sql": None, "sentence": "Vos RTT :", "search": "", "save_language": "none",
        "save_length": "none"}


def ask(monkeypatch, employee_id, **planned):
    """Run the bot with a fake planner and a fake writer. Returns (reply, search queries, facts given to the writer)."""
    seen = []
    monkeypatch.setattr(bot, "plan", lambda *a, **k: PLAN | planned)
    monkeypatch.setattr(bot, "search", lambda q, k: seen.append(q) or [])
    monkeypatch.setattr(bot, "answer_from_documents", lambda q, p, lang, usage, length, mine, shown: seen.append(mine) or
                        {"found": True, "answer": "La règle.", "sources": []})
    return bot.reply("q", "profile-test", employee_id, "employee"), *(seen or [None, None])


@pytest.mark.parametrize("hired, on, expected", [
    (date(2021, 2, 1), NEW_YEAR, "4 full years and 11 months"), (date(2021, 2, 1), TODAY, "5 full years and 10 months"),
    (date(2016, 1, 1), NEW_YEAR, "10 full years and 0 months"), (date(2016, 1, 2), NEW_YEAR, "9 full years and 11 months"),
    (date(2026, 9, 14), NEW_YEAR, "not hired yet")])
def test_seniority(hired, on, expected):
    assert seniority(hired, on) == expected


def test_only_the_planned_facts_are_sent():
    mine = facts(69, "employee")
    assert mine["site"] == "Tunis" and mine["grade"] == "G5 (Cadre)" and mine["contract"] == "CDI" and mine["hired by the company in"] == "2017-06"
    assert set(mine) == {"job family", "grade", "site", "contract", "working time", "hired by the company in",
                         "seniority in the company today", "seniority in the company on 1 January 2026",
                         "seniority in the company on 31 December 2026, if still there"}


def test_unknown_person_gets_the_general_rule():
    assert facts(999001, "employee") == {}


def test_personal_question_uses_the_facts_and_the_site(monkeypatch):
    _, query, mine = ask(monkeypatch, 69, route="docs", personal=True)
    assert query == "Ai-je des RTT ? (Tunis)" and mine["site"] == "Tunis"


def test_general_question_sends_no_personal_fact(monkeypatch):
    assert ask(monkeypatch, 69, route="docs", personal=False)[1:] == ("Ai-je des RTT ?", {})


def test_nothing_recorded_for_the_user_adds_the_rule(monkeypatch):
    sql = "SELECT accrued_days FROM leave_balances WHERE employee_id = {} AND leave_type_code = 'RTT' AND year = 2026"
    out, _, mine = ask(monkeypatch, 41, route="sql", personal=False, sql=sql.format(41))
    assert out["answer"].endswith("La règle.") and mine["grade"] == "G4 (Non-cadre)"
    out, query, _ = ask(monkeypatch, 41, route="sql", personal=False, sql=sql.format(42))         # a colleague: refused
    assert out["refused"] and query is None
