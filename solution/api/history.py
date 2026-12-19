"""Conversation history: the questions and answers of one session, for the same employee only."""
from db.client import pool


def history(session_id: str, employee_id: int, limit: int = 50) -> list[dict]:
    with pool("APP_URL").connection() as con:
        rows = con.execute(
            "SELECT message_id, question, answer, refused, details->'sources' FROM app.interactions "
            "WHERE session_id = %s AND employee_id = %s ORDER BY created_at LIMIT %s",
            [session_id, employee_id, limit]).fetchall()
    return [{"message_id": str(m), "question": q, "answer": a or "", "refused": bool(r), "sources": s or []}
            for m, q, a, r, s in rows]
