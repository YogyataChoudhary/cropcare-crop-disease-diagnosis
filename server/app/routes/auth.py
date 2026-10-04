"""/auth/register, /auth/login, /auth/logout (TDD 7.3, 03 Data Model 9.1)."""
import re
import sqlite3

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from .. import auth
from ..db import now_iso
from .common import AppContext, ApiError, LANGS, get_conn, get_ctx, invalid, resolve_state_district, user_payload

router = APIRouter(tags=["auth"])
USERNAME_RE = r"^[a-z0-9_]{3,32}$"


class RegisterIn(BaseModel):
    username: str
    password: str = Field(min_length=auth.MIN_PASSWORD)
    display_name: str
    language: str = "en"
    state: str
    district: str


class LoginIn(BaseModel):
    username: str
    password: str


def _clean_username(u: str) -> str:
    """Usernames are stored lower-case (the column is also COLLATE NOCASE)."""
    u = (u or "").strip().lower()
    if not re.match(USERNAME_RE, u):
        raise invalid("username", "3 to 32 characters: a-z, 0-9, _")
    return u


@router.post("/auth/register", status_code=201)
def register(body: RegisterIn, ctx: AppContext = Depends(get_ctx), conn: sqlite3.Connection = Depends(get_conn)):
    username = _clean_username(body.username)
    name = body.display_name.strip()
    if not 1 <= len(name) <= 60:
        raise invalid("display_name", "1 to 60 characters")
    if body.language not in LANGS:
        raise invalid("language", f"must be one of {', '.join(LANGS)}")
    rid = resolve_state_district(ctx, body.state, body.district)
    try:
        with conn:
            cur = conn.execute(
                "INSERT INTO users (username, password_hash, role, display_name, language, region_id, created_at) "
                "VALUES (?, ?, 'farmer', ?, ?, ?, ?)",
                (username, auth.hash_password(body.password), name, body.language, rid, now_iso()))
    except sqlite3.IntegrityError:
        raise ApiError(409, "username_taken", "This username is taken") from None
    user = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    token = auth.issue_token(conn, user["id"], ctx.settings.token_ttl_days)
    return {"token": token, "user": user_payload(ctx, user)}


@router.post("/auth/login")
def login(body: LoginIn, ctx: AppContext = Depends(get_ctx), conn: sqlite3.Connection = Depends(get_conn)):
    user = conn.execute("SELECT * FROM users WHERE username = ?", ((body.username or "").strip(),)).fetchone()
    if user is None or not auth.verify_password(body.password, user["password_hash"]):
        raise ApiError(401, "unauthorised", "Wrong username or password")
    token = auth.issue_token(conn, user["id"], ctx.settings.token_ttl_days)
    return {"token": token, "user": user_payload(ctx, user)}


@router.post("/auth/logout", status_code=204)
def logout(request: Request, user=Depends(auth.current_user), conn: sqlite3.Connection = Depends(get_conn)):
    with conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (auth.bearer_token(request),))
    return Response(status_code=204)
