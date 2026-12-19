"""Answer step with a fake model: needs no network and no database."""
import json

import pytest

import llm
from nl2sql.present import present
from rag.answer import REPLY, answer

PASSAGES = [{"source_id": f"doc{i}.pdf", "title": "T", "locator": f"p. {i}", "heading": "H", "body": f"text {i}", "modified": "2026-01-01"}
            for i in (1, 2, 3)]


def ask(monkeypatch, **reply):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: json.dumps({"reason": "G4 is not in G1-G3", "found": True, "answer": "56 euros", "used": [2]} | reply))
    return answer("q", PASSAGES, "fr", {})


@pytest.mark.parametrize("used", [[2], ["2"], ["passage 2"], "2", [2, "2", 9]])
def test_citation_numbers_are_accepted_in_any_form(monkeypatch, used):
    out = ask(monkeypatch, used=used)
    assert out["found"] and [s["source_id"] for s in out["sources"]] == ["doc2.pdf"]


@pytest.mark.parametrize("reply", [{"used": []}, {"used": [9]}, {"found": False}, {"answer": ""}])
def test_no_valid_citation_means_no_answer(monkeypatch, reply):
    assert not ask(monkeypatch, **reply)["found"]


def test_the_model_compares_before_it_answers_and_the_user_never_sees_it(monkeypatch):
    assert list(REPLY["properties"])[0] == "reason"          # written first, so the value comes after the comparison
    assert "G1-G3" not in json.dumps(ask(monkeypatch))


def test_answers_are_written_from_the_rows():
    assert present({"columns": ["n"], "rows": [[12.0]]}, "Il y a {n} salariés.", "fr") == "Il y a 12 salariés."
    assert present({"columns": ["first_name", "last_name"], "rows": [["A", "B"], ["C", "D"]]}, "Liste :", "fr") == "Liste :\n- A B\n- C D"
    assert "Aucun résultat" in present({"columns": ["n"], "rows": []}, "x", "fr")
