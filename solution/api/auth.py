"""Accounts and sessions for the web app. Only the web server calls these (the /internal routes, never public).

The web server checks the login, keeps the token in an httpOnly cookie, and passes the identity to /chat. The role
comes from app.accounts, which only HR sets. Passwords and tokens are stored as hashes.
"""
import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass

from fastapi import HTTPException

from db.client import pool

SESSION_HOURS = 8
LOGIN_FAILS = 5                 # failed logins allowed per employee id ...
LOGIN_WINDOW = 15 * 60          # ... in this many seconds
CHAT_PER_MINUTE = 120           # questions per employee per minute (a benchmark asks about 40 with one account)

_lock = threading.Lock()
_fails: dict[int, deque] = defaultdict(deque)
_chats: dict[int, deque] = defaultdict(deque)


@dataclass(frozen=True)
class Who:
    employee_id: int
    role: str


# ---------------------------------------------------------------- passwords (scrypt, standard library)
def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"scrypt${salt.hex()}${_scrypt(password, salt).hex()}"


_DUMMY = hash_password("not-a-real-password")   # checked for unknown ids too, so timing does not reveal accounts


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt, digest = stored.split("$")
        return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)).hex(), digest)
    except ValueError:
        return False


# ---------------------------------------------------------------- throttling (per process; one API container)
def _recent(bucket: deque, window: float) -> deque:
    now = time.monotonic()
    while bucket and now - bucket[0] > window:
        bucket.popleft()
    return bucket


def login_blocked(employee_id: int) -> bool:
    with _lock:
        return len(_recent(_fails[employee_id], LOGIN_WINDOW)) >= LOGIN_FAILS


def count_chat(employee_id: int) -> None:
    with _lock:
        bucket = _recent(_chats[employee_id], 60)
        if len(bucket) >= CHAT_PER_MINUTE:
            raise HTTPException(429, "Trop de questions : patientez une minute.")
        bucket.append(time.monotonic())


# ---------------------------------------------------------------- sessions
def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def login(employee_id: int, password: str) -> tuple[Who, str]:
    """Check the password. Returns the identity and a new session token (the web server keeps it in a cookie)."""
    if login_blocked(employee_id):
        raise HTTPException(429, "Trop de tentatives. Réessayez dans 15 minutes.")
    with pool("APP_URL").connection() as con:
        row = con.execute("SELECT role, password_hash FROM app.accounts WHERE employee_id = %s", [employee_id]).fetchone()
        ok = verify_password(password, row[1]) if row else (verify_password(password, _DUMMY) and False)
        if not ok:
            with _lock:
                _fails[employee_id].append(time.monotonic())
            raise HTTPException(401, "Identifiant ou mot de passe incorrect.")
        role = row[0]
        token = secrets.token_urlsafe(32)
        con.execute("DELETE FROM app.sessions WHERE expires_at < now()")
        con.execute("INSERT INTO app.sessions (token_hash, employee_id, role, expires_at) "
                    "VALUES (%s, %s, %s, now() + make_interval(hours => %s))",
                    [_hash_token(token), employee_id, role, SESSION_HOURS])
    with _lock:
        _fails.pop(employee_id, None)
    return Who(employee_id, role), token


def logout(token: str | None) -> None:
    if token:
        with pool("APP_URL").connection() as con:
            con.execute("DELETE FROM app.sessions WHERE token_hash = %s", [_hash_token(token)])


def who_is(token: str | None) -> Who | None:
    """The identity behind a live session token, or None."""
    if not token:
        return None
    with pool("APP_URL").connection() as con:
        row = con.execute("SELECT employee_id, role FROM app.sessions WHERE token_hash = %s AND expires_at > now()",
                          [_hash_token(token)]).fetchone()
    return Who(row[0], row[1]) if row else None
