"""Passwords (scrypt), opaque session tokens and role dependencies (TDD 7.3)."""
import hashlib
import hmac
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Request

from .db import now_iso
from .routes.common import ApiError, get_conn

SCRYPT = dict(n=2 ** 14, r=8, p=1, dklen=32)
MIN_PASSWORD = 6


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(password.encode(), salt=salt, **SCRYPT)
    return f"scrypt${salt.hex()}${h.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, salt_hex, hash_hex = stored.split("$")
        if algo != "scrypt":
            return False
        h = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), **SCRYPT)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(h.hex(), hash_hex)


def issue_token(conn: sqlite3.Connection, user_id: int, ttl_days: int, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    token = secrets.token_urlsafe(32)
    with conn:
        conn.execute("INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                     (token, user_id, now_iso(now), now_iso(now + timedelta(days=ttl_days))))
    return token


def user_for_token(conn: sqlite3.Connection, token: str | None) -> sqlite3.Row | None:
    """The user of a live session, or None. Expired sessions are deleted."""
    if not token:
        return None
    row = conn.execute("SELECT u.*, s.expires_at AS _expires FROM sessions s JOIN users u ON u.id = s.user_id "
                       "WHERE s.token = ?", (token,)).fetchone()
    if row is None:
        return None
    if row["_expires"] <= now_iso():
        with conn:
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
        return None
    return row


def bearer_token(request: Request) -> str | None:
    h = request.headers.get("authorization", "")
    if h[:7].lower() == "bearer ":
        return h[7:].strip() or None
    return None


def current_user(request: Request, conn: sqlite3.Connection = Depends(get_conn)) -> sqlite3.Row:
    user = user_for_token(conn, bearer_token(request))
    if user is None:
        raise ApiError(401, "unauthorised", "Missing or expired token")
    request.state.token = bearer_token(request)
    return user


def optional_user(request: Request, conn: sqlite3.Connection = Depends(get_conn)) -> sqlite3.Row | None:
    return user_for_token(conn, bearer_token(request))


def officer(user: sqlite3.Row = Depends(current_user)) -> sqlite3.Row:
    if user["role"] != "officer":
        raise ApiError(403, "forbidden", "Officer role required")
    return user


def farmer(user: sqlite3.Row = Depends(current_user)) -> sqlite3.Row:
    if user["role"] != "farmer":
        raise ApiError(403, "forbidden", "Farmer role required")
    return user
