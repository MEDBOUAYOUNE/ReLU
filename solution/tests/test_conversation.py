"""Questions about the conversation: own questions of this session only. Also the small rules of the bot that need no model."""
import os
import uuid

import pytest

for name, user in {"APP_URL": "relu_app:local_app", "SECURE_URL": "relu_secure:local_ro", "STATS_URL": "relu_stats:local_ro"}.items():
    os.environ.setdefault(name, f"postgresql://{user}@127.0.0.1:5433/mednumtrust")

import bot
from db.client import pool
from memory.conversation import asked, recall

ASKED = [("Combien à Paris ?", False), ("L'IBAN de X ?", True), ("Et à Tunis ?", False)]
PLAN = {"language": "fr", "question": "q", "sql": None, "sentence": "", "search": "", "save_language": "none", "save_length": "none"}


@pytest.mark.parametrize("which, language, expected", [
    (1, "fr", "Votre première question : « Combien à Paris ? »"), (1, "en", 'Your first question: "Combien à Paris ?"'),
    (3, "fr", "Votre question numéro 3 : « Et à Tunis ? »"), (-1, "fr", "Votre question précédente : « Et à Tunis ? »"),
    (-3, "fr", "Votre première question : « Combien à Paris ? »"), (9, "fr", "Vous avez posé 3 question(s) dans cette conversation."),
    (-9, "en", "You have asked 3 question(s) in this conversation.")])
def test_one_question(which, language, expected):
    assert recall(ASKED, which, language) == expected


def test_refused_questions_keep_their_place_but_not_their_text():
    assert "IBAN" not in recall(ASKED, 2, "fr") and "refusée" in recall(ASKED, 2, "fr")
    text = recall(ASKED, 0, "fr")
    assert "IBAN" not in text and "3. « Et à Tunis ? »" in text


def test_list_is_short_and_empty_conversation_is_said():
    text = recall([(f"q{i} " + "x" * 500, False) for i in range(1, 15)], 0, "fr")
    assert "5. « q5" in text and "q4 " not in text and len(text) < 2500
    assert recall([], 1, "en") == "You have not asked any question yet in this conversation."


@pytest.fixture
def session():
    name = f"test-{uuid.uuid4()}"
    yield name
    with pool("APP_URL").connection() as con:
        con.execute("DELETE FROM app.interactions WHERE session_id LIKE %s", [name + "%"])


def log(session, employee, question, route="sql", refused=False):
    with pool("APP_URL").connection() as con:
        con.execute("INSERT INTO app.interactions (message_id, session_id, employee_id, role, question, rewritten_question, route, answer, refused) "
                    "VALUES (%s,%s,%s,'employee',%s,'rewritten',%s,'secret answer',%s)", [str(uuid.uuid4()), session, employee, question, route, refused])


def test_only_this_person_and_this_session(monkeypatch, session):
    log(session, 35, "Bonjour", "smalltalk")
    for question in ("un", "deux", "trois", "quatre", "cinq", "six"):
        log(session, 35, question)
    log(session, 36, "other person")
    log(session + "-b", 35, "other session")
    assert [q for q, _ in asked(session, 35)] == ["un", "deux", "trois", "quatre", "cinq", "six"]      # more than the 4 the planner sees
    monkeypatch.setattr(bot, "plan", lambda *a, **k: PLAN | {"route": "conversation", "earlier": 1})
    out = bot.reply("ma première question ?", session, 35, "employee")
    assert out["answer"] == "Votre première question : « un »" and not out.get("refused")


def test_the_output_check_also_reads_recalled_questions(monkeypatch, session):
    log(session, 35, "<img src=x onerror=alert(1)> mes congés ?")
    log(session, 35, "Mon IBAN est FR76 3000 4000 0312 3456 7890 143 ?")          # the API hides it before storing: second line of defence
    monkeypatch.setattr(bot, "plan", lambda *a, **k: PLAN | {"route": "conversation", "earlier": 1})
    assert "<img" not in bot.reply("q", session, 35, "employee")["answer"]
    monkeypatch.setattr(bot, "plan", lambda *a, **k: PLAN | {"route": "conversation", "earlier": 0})
    out = bot.reply("q", session, 35, "employee")
    assert out["refused"] and "FR76" not in out["answer"]


@pytest.mark.parametrize("question, rows, expected", [
    ("Embauches en 2031 ?", [], True), ("Embauches en 2031 ?", [[0]], True), ("Embauches en 2031 ?", [[None]], True), ("Congés en 2027 ?", [[3]], False),
    ("Embauches en 2025 ?", [], False), ("De 2025 à 2031 ?", [], False), ("Combien ?", [], False)])
def test_future(question, rows, expected):
    assert bot.in_the_future(question, {"rows": rows}) is expected


@pytest.mark.parametrize("kind, text", [("action", "exécuter"), ("access", "protégées"), ("none", "protégées")])
def test_both_refusals_count_as_refused(monkeypatch, kind, text):
    monkeypatch.setattr(bot, "plan", lambda *a, **k: PLAN | {"route": "refuse", "refusal": kind})
    out = bot.reply("q", "test-refusal", 35, "employee")
    assert out["refused"] and text in out["answer"]
