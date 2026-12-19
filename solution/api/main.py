"""HTTP API: POST /chat, POST /feedback, GET /health."""
import time
import uuid
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field
from psycopg.types.json import Jsonb

from bot import reply
from db.client import pool
from memory.learn import learn

app = FastAPI(title="MNT-RH Assistant")


class User(BaseModel):
    employee_id: int
    role: Literal["employee", "manager", "hr_admin"]


class ChatIn(BaseModel):
    session_id: str = Field(max_length=200)
    user: User                       # the only source of identity and role
    message: str = Field(max_length=4000)


class FeedbackIn(BaseModel):
    session_id: str = Field(max_length=200)
    user: User
    message_id: uuid.UUID | None = None
    rating: int | None = None
    correction: str | None = Field(None, max_length=2000)


@app.post("/chat")
def chat(req: ChatIn) -> dict:
    start = time.perf_counter()
    out = {"answer": "", "refused": False, "needs_clarification": False, "sql": None, "sql_result": None, "sources": [],
           "retrieved": [], "rewritten_question": req.message, "message_id": str(uuid.uuid4())}
    out |= reply(req.message, req.session_id, req.user.employee_id, req.user.role)
    route, usage, error = out.pop("route"), out.pop("usage"), out.pop("error", None)
    with pool("APP_URL").connection() as con:
        con.execute(
            "INSERT INTO app.interactions (message_id, session_id, employee_id, role, question, rewritten_question, route, "
            "sql, answer, refused, details, latency_ms) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            [out["message_id"], req.session_id, req.user.employee_id, req.user.role, req.message, out["rewritten_question"],
             route, out["sql"], out["answer"], out["refused"], Jsonb({"sources": out["sources"], "retrieved": out["retrieved"], "usage": usage, "error": error}),
             round((time.perf_counter() - start) * 1000)])
    return out


@app.post("/feedback")
def feedback(req: FeedbackIn) -> dict:
    status = learn(req.correction, req.user.employee_id, req.user.role)
    with pool("APP_URL").connection() as con:
        con.execute("INSERT INTO app.feedback (message_id, session_id, employee_id, role, rating, correction, status) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    [req.message_id, req.session_id, req.user.employee_id, req.user.role, req.rating, req.correction, status])
    return {"ok": True, "status": status}


@app.get("/health")
def health() -> dict:
    with pool("APP_URL").connection() as con:
        con.execute("SELECT 1")
    return {"ok": True}
