"""/plots CRUD (TDD 7.4, 9.5). Farmers only; a plot belongs to one farmer."""
import json
import sqlite3

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from .. import auth
from ..db import now_iso
from . import external
from .common import CROPS, AppContext, ApiError, check_lat_lon, get_conn, get_ctx, invalid, resolve_state_district

router = APIRouter(tags=["plots"])

LAST_SQL = ("SELECT status, severity_band, created_at FROM diagnoses WHERE plot_id = ? "
            "ORDER BY created_at DESC LIMIT 1")


class PlotIn(BaseModel):
    name: str
    crop: str
    state: str
    district: str
    area_ha: float
    lat: float | None = None
    lon: float | None = None


class PlotPatch(BaseModel):
    model_config = {"extra": "allow"}
    name: str | None = None
    state: str | None = None
    district: str | None = None
    area_ha: float | None = None
    lat: float | None = None
    lon: float | None = None


def _check_name(name: str) -> str:
    name = (name or "").strip()
    if not 1 <= len(name) <= 60:
        raise invalid("name", "1 to 60 characters")
    return name


def _check_area(a: float) -> float:
    if not 0.01 <= a <= 100:
        raise invalid("area_ha", "0.01 to 100")
    return round(a, 4)


def plot_payload(ctx: AppContext, conn: sqlite3.Connection, p: sqlite3.Row) -> dict:
    last = conn.execute(LAST_SQL, (p["id"],)).fetchone()
    return {"id": p["id"], "name": p["name"], "crop": p["crop"], "region": ctx.region(p["region_id"]),
            "area_ha": p["area_ha"], "lat": p["lat"], "lon": p["lon"],
            "soil": json.loads(p["soil_json"]) if p["soil_json"] else None,
            "last_status": last["status"] if last else None, "last_band": last["severity_band"] if last else None,
            "last_diagnosis_at": last["created_at"] if last else None, "created_at": p["created_at"]}


def _fetch_soil(ctx: AppContext, conn: sqlite3.Connection, p: sqlite3.Row) -> sqlite3.Row:
    """SoilGrids at the plot coordinates or the district centroid; stored on the plot; null on failure."""
    region = ctx.region(p["region_id"]) or {}
    lat, lon = (p["lat"], p["lon"]) if p["lat"] is not None else (region.get("lat"), region.get("lon"))
    if lat is None:
        return p
    soil = external.soil_snapshot(ctx.settings, lat, lon)
    if soil is None:
        return p
    with conn:
        conn.execute("UPDATE plots SET soil_json = ? WHERE id = ?", (json.dumps(soil), p["id"]))
    return conn.execute("SELECT * FROM plots WHERE id = ?", (p["id"],)).fetchone()


def own_plot(conn: sqlite3.Connection, user, plot_id: int) -> sqlite3.Row:
    p = conn.execute("SELECT * FROM plots WHERE id = ?", (plot_id,)).fetchone()
    if p is None:
        raise ApiError(404, "not_found", f"Plot {plot_id} not found")
    if p["user_id"] != user["id"]:
        raise ApiError(403, "forbidden", "Not your plot")
    return p


@router.get("/plots")
def list_plots(user=Depends(auth.farmer), ctx: AppContext = Depends(get_ctx),
               conn: sqlite3.Connection = Depends(get_conn)):
    rows = conn.execute("SELECT * FROM plots WHERE user_id = ? ORDER BY created_at DESC, id DESC", (user["id"],))
    return [plot_payload(ctx, conn, p) for p in rows.fetchall()]          # never calls SoilGrids


@router.get("/plots/{plot_id}")
def get_plot(plot_id: int, user=Depends(auth.farmer), ctx: AppContext = Depends(get_ctx),
             conn: sqlite3.Connection = Depends(get_conn)):
    p = own_plot(conn, user, plot_id)
    if p["soil_json"] is None:
        p = _fetch_soil(ctx, conn, p)                                       # retry (TDD 9.5)
    return plot_payload(ctx, conn, p)


@router.post("/plots", status_code=201)
def create_plot(body: PlotIn, user=Depends(auth.farmer), ctx: AppContext = Depends(get_ctx),
                conn: sqlite3.Connection = Depends(get_conn)):
    name = _check_name(body.name)
    if body.crop not in CROPS:
        raise invalid("crop", f"must be one of {', '.join(CROPS)}")
    rid = resolve_state_district(ctx, body.state, body.district)
    area = _check_area(body.area_ha)
    lat, lon = check_lat_lon(body.lat, body.lon)
    with conn:
        cur = conn.execute("INSERT INTO plots (user_id, name, crop, region_id, area_ha, lat, lon, created_at) "
                           "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (user["id"], name, body.crop, rid, area, lat, lon,
                                                               now_iso()))
    p = conn.execute("SELECT * FROM plots WHERE id = ?", (cur.lastrowid,)).fetchone()
    return plot_payload(ctx, conn, _fetch_soil(ctx, conn, p))


@router.patch("/plots/{plot_id}")
def patch_plot(plot_id: int, body: PlotPatch, user=Depends(auth.farmer), ctx: AppContext = Depends(get_ctx),
               conn: sqlite3.Connection = Depends(get_conn)):
    p = own_plot(conn, user, plot_id)
    extra = set((body.model_extra or {}).keys())
    if "crop" in extra:
        raise invalid("crop", "cannot be changed")
    sent = body.model_fields_set
    sets: dict = {}
    if "name" in sent:
        sets["name"] = _check_name(body.name)
    if "area_ha" in sent:
        if body.area_ha is None:
            raise invalid("area_ha", "0.01 to 100")
        sets["area_ha"] = _check_area(body.area_ha)
    if "state" in sent or "district" in sent:
        sets["region_id"] = resolve_state_district(ctx, body.state, body.district)
    if "lat" in sent or "lon" in sent:
        sets["lat"], sets["lon"] = check_lat_lon(body.lat, body.lon)
    moved = any(sets.get(k, p[k]) != p[k] for k in ("region_id", "lat", "lon") if k in sets)
    if moved:
        sets["soil_json"] = None                       # stale: refetched on the next GET /plots/{id}
    if sets:
        with conn:
            conn.execute(f"UPDATE plots SET {', '.join(f'{k} = ?' for k in sets)} WHERE id = ?",
                         (*sets.values(), plot_id))
    return plot_payload(ctx, conn, conn.execute("SELECT * FROM plots WHERE id = ?", (plot_id,)).fetchone())


@router.delete("/plots/{plot_id}", status_code=204)
def delete_plot(plot_id: int, user=Depends(auth.farmer), conn: sqlite3.Connection = Depends(get_conn)):
    own_plot(conn, user, plot_id)
    with conn:
        conn.execute("DELETE FROM plots WHERE id = ?", (plot_id,))           # diagnoses: plot_id -> NULL (FK)
    return Response(status_code=204)
