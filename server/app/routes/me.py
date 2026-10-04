"""GET/PATCH /me (TDD 7.4)."""
import sqlite3

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from .. import auth
from .common import AppContext, LANGS, get_conn, get_ctx, invalid, resolve_state_district, user_payload

router = APIRouter(tags=["me"])


class MePatch(BaseModel):
    display_name: str | None = None
    language: str | None = None
    state: str | None = None
    district: str | None = None


@router.get("/me")
def me(user=Depends(auth.current_user), ctx: AppContext = Depends(get_ctx)):
    return user_payload(ctx, user)


@router.patch("/me")
def patch_me(body: MePatch, user=Depends(auth.current_user), ctx: AppContext = Depends(get_ctx),
             conn: sqlite3.Connection = Depends(get_conn)):
    sets: dict = {}
    if body.display_name is not None:
        name = body.display_name.strip()
        if not 1 <= len(name) <= 60:
            raise invalid("display_name", "1 to 60 characters")
        sets["display_name"] = name
    if body.language is not None:
        if body.language not in LANGS:
            raise invalid("language", f"must be one of {', '.join(LANGS)}")
        sets["language"] = body.language
    if body.state is not None or body.district is not None:
        sets["region_id"] = resolve_state_district(ctx, body.state, body.district)
    if sets:
        with conn:
            conn.execute(f"UPDATE users SET {', '.join(f'{k} = ?' for k in sets)} WHERE id = ?",
                         (*sets.values(), user["id"]))
    return user_payload(ctx, conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone())
