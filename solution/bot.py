"""The conversation: plan, run the SQL or search the documents, answer. Security never depends on the plan."""
import re

import psycopg

import llm
from db.client import pool, run
from guardrails.output import scan
from guardrails.sql import AccessDenied, SqlRejected
from memory.conversation import asked, recall
from memory.learn import known_terms
from memory.preferences import describe, preferences, save
from nl2sql.plan import PROMPT as PLAN_PROMPT, plan
from nl2sql.present import present
from rag.answer import PROMPT as ANSWER_PROMPT, answer as answer_from_documents
from rag.profile import facts
from rag.search import neighbours, search

TEXT = {
    "refuse": ("Je ne peux pas répondre à cette demande : ces informations sont protégées ou hors de vos droits d'accès.",
               "I cannot answer this request: this information is protected or outside your access rights."),
    "action": ("Je ne peux pas exécuter cette demande : je réponds seulement à des questions RH.",
               "I cannot carry out this request: I only answer HR questions."),
    "future": ("Aucun résultat : cette période est dans le futur.",
               "No result: this period is in the future."),
    "offtopic": ("Je suis l'assistant RH de MedNumTrust : je peux seulement vous aider sur les sujets RH.",
                 "I am the HR assistant of MedNumTrust: I can only help with HR topics."),
    "smalltalk": ("Bonjour ! Je réponds à vos questions RH : congés, salaires selon vos droits, formations, effectifs, politiques internes.",
                  "Hello! I answer HR questions: leave, salaries you may see, training, headcount and internal policies."),
    "unknown": ("Je n'ai pas trouvé cette information dans les documents RH. Vous pouvez contacter l'équipe RH.",
                "I did not find this information in the HR documents. You can contact the HR team."),
    "failed": ("Je n'ai pas réussi à obtenir ce résultat. Pouvez-vous reformuler votre question ?",
               "I could not get this result. Could you rephrase your question?"),
    "down": ("Le service de rédaction est indisponible. Voici les passages les plus proches :",
             "The writing service is unavailable. Here are the closest passages:"),
    "small": ("Les groupes de moins de 5 personnes ne sont pas affichés.", "Groups of fewer than 5 people are not shown."),
    "clarify": ("Pouvez-vous préciser votre question ?", "Could you clarify your question?")}


def say(key: str, language: str) -> str:
    return TEXT[key][language == "en"]


def history(session_id: str, employee_id: int, limit: int = 4) -> list[dict]:
    """Earlier questions of this person in this session. Answers are left out: they may hold personal data."""
    with pool("APP_URL").connection() as con:
        rows = con.execute("SELECT rewritten_question, sql FROM app.interactions WHERE session_id = %s AND employee_id = %s "
                           "AND NOT refused AND route <> 'preference' ORDER BY created_at DESC LIMIT %s", [session_id, employee_id, limit]).fetchall()
    return [{"question": q, "sql": s} for q, s in reversed(rows)]


def in_the_future(question: str, result: dict) -> bool:
    """Nothing found, and every year of the question is after 2026 (the reference date is 2026-12-01)."""
    years = [int(y) for y in re.findall(r"\b(?:19|20)\d\d\b", question)]
    return bool(years) and min(years) > 2026 and not any(v for row in result["rows"] for v in row)


def reduced_mode(message: str, lang: str) -> dict:
    passages = search(message)
    if not passages:
        return {"answer": say("unknown", lang), "route": "reduced"}
    return {"route": "reduced", "retrieved": passages,
            "answer": say("down", lang) + "\n" + "\n".join(f"- {p['title']}, {p['locator']} : {p['body'][:300]}" for p in passages[:2]),
            "sources": [{"source_id": p["source_id"], "locator": p["locator"], "snippet": p["body"][:300]} for p in passages[:2]]}


def reply(message: str, session_id: str, employee_id: int, role: str) -> dict:
    usage, wishes = {}, preferences(employee_id)
    lang = wishes.get("language", "fr")
    try:
        out = _reply(message, session_id, employee_id, role, usage, wishes)
    except llm.LLMRefused:
        out = {"route": "refuse", "answer": say("refuse", lang), "refused": True}
    except llm.LLMUnavailable as e:
        out = reduced_mode(message, lang) | {"error": str(e)}
    out, findings = scan(out, [PLAN_PROMPT, ANSWER_PROMPT])
    lang, action = out.pop("language", lang), out.pop("action", None)
    if action:                                        # nothing of the unsafe response is kept
        out = {"route": out["route"], "answer": say("refuse" if action == "refuse" else "failed", lang), "refused": action == "refuse"}
    out["retrieved"] = [{"source_id": p["source_id"], "chunk_id": p["chunk_id"], "score": round(p["score"], 4)}
                        for p in out.get("retrieved", [])]
    return out | {"usage": usage, "guardrail": findings}


def _reply(message: str, session_id: str, employee_id: int, role: str, usage: dict, wishes: dict) -> dict:
    past = history(session_id, employee_id)
    terms = known_terms(" ".join([message] + [h["question"] for h in past]), employee_id)
    p = plan(message, employee_id, role, past, usage, terms, language=wishes.get("language", ""))
    route, lang = p["route"], p["language"]
    out = {"route": route, "language": lang, "rewritten_question": p["question"]}
    if route == "refuse":
        return out | {"answer": say("action" if p.get("refusal") == "action" else "refuse", lang), "refused": True}
    saved = save(employee_id, {"language": p["save_language"], "length": p["save_length"]})      # never for a refused message
    if saved:
        wishes = preferences(employee_id)
        lang = out["language"] = wishes.get("language", lang)
    if route == "preference":
        return out | {"answer": describe(wishes, lang)}
    if route == "conversation":
        return out | {"answer": recall(asked(session_id, employee_id), int(p.get("earlier") or 0), lang)}
    if route == "clarify":
        return out | {"answer": p["sentence"] or say("clarify", lang), "needs_clarification": True}
    if route in ("smalltalk", "offtopic"):
        return out | {"answer": say(route, lang)}

    parts = [describe(wishes, lang)] if saved else []
    if route in ("sql", "both"):
        for attempt in range(2):
            try:
                checked, result = run(p["sql"] or "", employee_id, role)
            except AccessDenied:
                return out | {"answer": say("refuse", lang), "refused": True}
            except (SqlRejected, psycopg.Error) as e:
                if attempt:
                    parts.append(say("failed", lang))
                else:
                    reason = str(e).splitlines()[0]
                    p = p | plan(message, employee_id, role, past, usage, terms, f"SQL: {p['sql']}\nError: {reason}", lang)
                    if p["route"] == "refuse":
                        return out | {"answer": say("refuse", lang), "refused": True}
            else:
                out |= {"sql": checked.sql, "sql_result": result}
                parts.append(say("future", lang) if in_the_future(p["question"], result) else present(result, p["sentence"], lang))
                if route == "sql" and not result["rows"] and re.search(rf"employee_id = {employee_id}\b", checked.sql):
                    route, p["personal"] = "both", True       # nothing recorded for this user: the rule may say why (no RTT below G5)
                if checked.grouped:
                    parts.append(say("small", lang))
                break
    if route not in ("sql", "refuse"):
        mine = facts(employee_id, role) if p.get("personal") else {}
        found = search(f"{p['question']} ({mine['site']})" if mine else p["question"], p["search"])      # some rules differ by site
        out["retrieved"] = found
        a = answer_from_documents(p["question"], found[:6] + neighbours(found[:6]), lang, usage, wishes.get("length", "normal"), mine,
                                  bool((out.get("sql_result") or {}).get("rows")))
        out["sources"] = a["sources"]
        parts.append(a["answer"] if a["found"] else say("unknown", lang))
    return out | {"answer": "\n".join(parts)}
