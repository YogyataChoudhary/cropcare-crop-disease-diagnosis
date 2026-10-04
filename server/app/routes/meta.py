"""/health, /taxonomy, /regions*, /kb/{class_id} (TDD 7.4)."""
import logging
import sqlite3

from fastapi import APIRouter, Depends, Query

from .. import auth
from .common import AppContext, ApiError, check_lang, get_conn, get_ctx, invalid

router = APIRouter(tags=["meta"])
log = logging.getLogger("cropcare")


@router.get("/health")
def health(ctx: AppContext = Depends(get_ctx)):
    return {"status": "ok", "model_version": ctx.model_version, "tuber_enabled": ctx.tuber_enabled}


@router.get("/taxonomy")
def taxonomy(lang: str | None = None, ctx: AppContext = Depends(get_ctx), user=Depends(auth.optional_user)):
    lang = check_lang(lang) or (user["language"] if user is not None else "en")
    organs = {crop: {o: {"enabled": bool(v.get("enabled"))} for o, v in organs.items()}
              for crop, organs in ctx.taxonomy["organs"].items()}
    classes = [{"id": c["id"], "crop": c["crop"], "organ": c["organ"], "kind": c["kind"], "weather_rule": c.get("weather_rule") or "none",
                "healthy": bool(c["healthy"]), "severity": bool(c["severity"]), "evidence": c["evidence"], "name": ctx.name(c["id"], lang)}
               for c in ctx.taxonomy["classes"]]
    return {"organs": organs, "classes": classes}


@router.get("/regions/states")
def states(conn: sqlite3.Connection = Depends(get_conn)):
    return [r[0] for r in conn.execute("SELECT DISTINCT state FROM regions ORDER BY state")]


@router.get("/regions/nearest")
def nearest(lat: float | None = None, lon: float | None = None, ctx: AppContext = Depends(get_ctx)):
    if lat is None:
        raise invalid("lat", "required")
    if lon is None:
        raise invalid("lon", "required")
    if not (-90 <= lat <= 90):
        raise invalid("lat", "must be -90 to 90")
    if not (-180 <= lon <= 180):
        raise invalid("lon", "must be -180 to 180")
    rid = ctx.nearest_region_id(lat, lon)
    if rid is None:
        raise ApiError(404, "not_found", "No district found near this location")
    return ctx.region(rid)


@router.get("/regions")
def regions(state: str | None = Query(None), ctx: AppContext = Depends(get_ctx),
            conn: sqlite3.Connection = Depends(get_conn)):
    if not state or not state.strip():
        raise invalid("state", "required")
    rows = conn.execute("SELECT id FROM regions WHERE state = ? COLLATE NOCASE ORDER BY district",
                        (state.strip(),)).fetchall()
    return [ctx.region(r["id"]) for r in rows]


@router.get("/kb/{class_id}")
def kb_entry(class_id: str, lang: str | None = None, user=Depends(auth.current_user),
             ctx: AppContext = Depends(get_ctx)):
    lang = check_lang(lang) or user["language"]
    cls = ctx.classes.get(class_id)
    if cls is None:
        raise ApiError(404, "not_found", f"Unknown class {class_id}")
    if user["role"] != "officer":
        return ctx.kb.advice(class_id, lang)
    out = dict(ctx.kb.officer(class_id, lang))                  # KbEntryOfficer: advice + loss and class fields
    out.setdefault("weather_rule", cls["weather_rule"])
    out.setdefault("evidence", cls["evidence"])
    out.setdefault("severity", bool(cls["severity"]))
    return out
