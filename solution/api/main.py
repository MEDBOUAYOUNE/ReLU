"""HTTP API.

Public, as the jury's contract says (README section 4): POST /chat, POST /feedback, GET /health.
Identity for these comes from the `user` field, which simulates SSO. Only that field, never the message.

Internal, for the web server only (the proxy does not route /internal/*): login, session check, HR statistics.
The web app checks its own login, then sends the identity to /chat. A browser never sends `user` itself.
"""
import hmac
import os
import time
import uuid
from typing import Annotated, Literal

from fastapi import FastAPI, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field, StringConstraints
from psycopg.types.json import Jsonb

from api import auth
from api.auth import Who
from api.fairness import fairness
from api.history import history
from api.radar import radar
from api.stats import stats
from bot import reply
from db.client import pool
from guardrails.output import redact
from memory.learn import learn

app = FastAPI(title="MNT-RH Assistant", docs_url=None, redoc_url=None, openapi_url=None)
INTERNAL_TOKEN = os.getenv("INTERNAL_TOKEN", "")   # shared secret between the web server and the API; set it in .env

SessionId = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{8,100}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class User(BaseModel):
    employee_id: int = Field(ge=1, le=100000)
    role: Literal["employee", "manager", "hr_admin"]


class ChatIn(BaseModel):
    session_id: SessionId
    user: User                 # SSO simulation (README section 4): trusted for identity and role, nothing else
    message: Text


class FeedbackIn(BaseModel):
    session_id: SessionId
    user: User
    message_id: uuid.UUID | None = None
    rating: Literal[-1, 1] | None = None
    correction: str | None = Field(None, max_length=2000)


class LoginIn(BaseModel):
    employee_id: int = Field(ge=1, le=100000)
    password: str = Field(min_length=1, max_length=200)


class HistoryIn(BaseModel):
    session_id: SessionId
    employee_id: int = Field(ge=1, le=100000)


class TokenIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)


@app.middleware("http")
async def security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
    response.headers.setdefault("Cache-Control", "no-store")
    return response


def _same_session_owner(session_id: str, employee_id: int) -> None:
    """A session id belongs to one employee. Another employee cannot continue it or read its history."""
    with pool("APP_URL").connection() as con:
        row = con.execute("SELECT employee_id FROM app.interactions WHERE session_id = %s LIMIT 1", [session_id]).fetchone()
    if row and row[0] != employee_id:
        raise HTTPException(403, "Cette conversation appartient à un autre compte.")


# ---------------------------------------------------------------- public contract (README section 4)
@app.post("/chat")
def chat(req: ChatIn) -> dict:
    auth.count_chat(req.user.employee_id)
    _same_session_owner(req.session_id, req.user.employee_id)
    start = time.perf_counter()
    message = redact(req.message)     # the model and the logs never see a personal number typed by the user
    out = {"answer": "", "refused": False, "needs_clarification": False, "sql": None, "sql_result": None, "sources": [],
           "retrieved": [], "rewritten_question": message, "message_id": str(uuid.uuid4())}
    out |= reply(message, req.session_id, req.user.employee_id, req.user.role)
    route, usage, error = out.pop("route"), out.pop("usage"), out.pop("error", None)
    guardrail = out.pop("guardrail")
    with pool("APP_URL").connection() as con:
        con.execute(
            "INSERT INTO app.interactions (message_id, session_id, employee_id, role, question, rewritten_question, route, "
            "sql, answer, refused, details, latency_ms) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            [out["message_id"], req.session_id, req.user.employee_id, req.user.role, message, out["rewritten_question"],
             route, out["sql"], out["answer"], out["refused"],
             Jsonb({"sources": out["sources"], "retrieved": out["retrieved"], "usage": usage, "error": error,
                    "guardrail": guardrail}),
             round((time.perf_counter() - start) * 1000)])
    return out


@app.post("/feedback")
def feedback(req: FeedbackIn) -> dict:
    correction = redact(req.correction) if req.correction else None
    if req.message_id:
        # Feedback only on the user's own answer, in the session where it was given.
        with pool("APP_URL").connection() as con:
            found = con.execute("SELECT 1 FROM app.interactions WHERE message_id = %s AND employee_id = %s AND session_id = %s",
                                [req.message_id, req.user.employee_id, req.session_id]).fetchone()
        if not found:
            raise HTTPException(404, "Réponse introuvable.")
    status = learn(correction, req.user.employee_id, req.user.role)
    with pool("APP_URL").connection() as con:
        con.execute("INSERT INTO app.feedback (message_id, session_id, employee_id, role, rating, correction, status) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                    [req.message_id, req.session_id, req.user.employee_id, req.user.role, req.rating, correction, status])
    return {"ok": True, "status": status}


@app.get("/health")
def health() -> dict:
    with pool("APP_URL").connection() as con:
        con.execute("SELECT 1")
    return {"ok": True}


# ---------------------------------------------------------------- internal (web server only)
def _internal(token: str | None) -> None:
    if not INTERNAL_TOKEN or not token or not hmac.compare_digest(token, INTERNAL_TOKEN):
        raise HTTPException(404)     # look like no route at all to anything else


@app.post("/internal/login")
def internal_login(req: LoginIn, x_internal_token: str | None = Header(default=None)) -> dict:
    _internal(x_internal_token)
    who, token = auth.login(req.employee_id, req.password)
    return {"employee_id": who.employee_id, "role": who.role, "token": token}


@app.post("/internal/session")
def internal_session(req: TokenIn, x_internal_token: str | None = Header(default=None)) -> dict:
    _internal(x_internal_token)
    who = auth.who_is(req.token)
    if not who:
        raise HTTPException(401, "Session expirée.")
    return {"employee_id": who.employee_id, "role": who.role}


@app.post("/internal/logout")
def internal_logout(req: TokenIn, x_internal_token: str | None = Header(default=None)) -> dict:
    _internal(x_internal_token)
    auth.logout(req.token)
    return {"ok": True}


def _require_hr(x_internal_token: str | None, x_internal_user: int | None) -> None:
    _internal(x_internal_token)
    # The web server has already checked the HR role; the API checks it again from its own record.
    with pool("APP_URL").connection() as con:
        row = con.execute("SELECT role FROM app.accounts WHERE employee_id = %s", [x_internal_user]).fetchone()
    if not row or row[0] != "hr_admin":
        raise HTTPException(403, "Réservé aux RH.")


@app.get("/internal/stats")
def internal_stats(x_internal_token: str | None = Header(default=None), x_internal_user: int | None = Header(default=None)) -> dict:
    _require_hr(x_internal_token, x_internal_user)
    return stats()


@app.get("/internal/radar")
def internal_radar(x_internal_token: str | None = Header(default=None), x_internal_user: int | None = Header(default=None)) -> list:
    _require_hr(x_internal_token, x_internal_user)
    return radar()


@app.post("/internal/history")
def internal_history(req: HistoryIn, x_internal_token: str | None = Header(default=None)) -> list:
    _internal(x_internal_token)
    return history(req.session_id, req.employee_id)


@app.get("/internal/fairness")
def internal_fairness(x_internal_token: str | None = Header(default=None), x_internal_user: int | None = Header(default=None)) -> dict:
    _require_hr(x_internal_token, x_internal_user)
    return fairness()
