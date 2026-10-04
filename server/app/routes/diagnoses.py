"""/diagnoses: create (TDD 7.5, 03 Data Model 9.2), list, detail, refer, review (9.4)."""
import io
import json
import logging
import sqlite3
import time
import uuid

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from PIL import Image
from pydantic import BaseModel

from .. import auth
from ..db import now_iso
from ..pipeline.model import MODEL_LOCK
from ..services import impact as impact_svc
from . import external
from .common import (CROPS, LANGS, ORGANS, STATUSES, AppContext, ApiError, bool_arg, check_lang, check_lat_lon,
                     day_bounds_utc, file_url, get_conn, get_ctx, invalid, page_args, parse_day,
                     resolve_state_district)

router = APIRouter(tags=["diagnoses"])
log = logging.getLogger("cropcare")

MAX_IMAGE_BYTES = 8 * 1024 * 1024
IMAGE_TYPES = ("image/jpeg", "image/png")
THUMB_LONG_SIDE = 256
SORTS = {"created_desc": "d.created_at DESC, d.id DESC", "created_asc": "d.created_at ASC, d.id ASC",
         "severity_desc": "d.severity_pct IS NULL, d.severity_pct DESC, d.created_at DESC"}
REFERABLE = ("ok", "uncertain", "unknown")
VERDICTS = ("confirmed", "corrected", "new_condition", "unusable")

BASE_FROM = ("FROM diagnoses d JOIN regions g ON g.id = d.region_id JOIN users u ON u.id = d.user_id "
             "LEFT JOIN reviews r ON r.diagnosis_id = d.id")
SELECT_COLS = "d.*, u.display_name AS farmer_name, r.id AS review_id"


# ---------- serialisers ----------

def _pred(ctx: AppContext, class_id: str, prob: float, lang: str) -> dict:
    return {"class_id": class_id, "name": ctx.name(class_id, lang), "prob": round(float(prob), 4)}


def _severity_note(row) -> str | None:
    """Derived from stored data: a stored ok result without a severity was not measured (TDD 6.8)."""
    if row["status"] != "ok" or row["severity_pct"] is not None:
        return None
    return "not_applicable" if row["organ"] == "tuber" else "not_measured_for_class"


def review_payload(ctx: AppContext, conn: sqlite3.Connection, diagnosis_id: str, lang: str) -> dict | None:
    r = conn.execute("SELECT r.*, u.display_name AS reviewer FROM reviews r JOIN users u ON u.id = r.reviewer_id "
                     "WHERE r.diagnosis_id = ?", (diagnosis_id,)).fetchone()
    if r is None:
        return None
    return {"verdict": r["verdict"], "label_class_id": r["label_class_id"],
            "label_name": ctx.name(r["label_class_id"], lang), "note": r["note"], "reviewer": r["reviewer"],
            "created_at": r["created_at"]}


def diagnosis_result(ctx: AppContext, conn: sqlite3.Connection, row, lang: str | None = None) -> dict:
    lang = lang or row["lang"]
    top = [_pred(ctx, t["class_id"], t["prob"], lang) for t in json.loads(row["top3_json"] or "[]")]
    ok = row["status"] == "ok"
    top1 = row["top1_class_id"]
    advice = None
    if ok and top1:
        try:
            advice = ctx.kb.advice(top1, lang)
        except Exception:                                             # noqa: BLE001 — never 500 on read
            log.exception("advice for %s (%s) failed", top1, lang)
    severity = None
    if row["severity_pct"] is not None:
        severity = {"pct": row["severity_pct"], "band": row["severity_band"], "lesion_url": file_url(row["lesion_file"])}
    return {
        "id": row["id"], "created_at": row["created_at"], "crop": row["crop"], "organ": row["organ"],
        "region": ctx.region(row["region_id"]), "plot_id": row["plot_id"], "lat": row["lat"], "lon": row["lon"],
        "lang": row["lang"], "status": row["status"], "reason": row["reason"],
        "top": top, "severity": severity, "severity_note": _severity_note(row),
        "evidence": (ctx.classes.get(top1) or {}).get("evidence") if ok and top1 else None,
        "image_url": file_url(row["image_file"]), "thumb_url": file_url(row["thumb_file"]),
        "cam_url": file_url(row["cam_file"]),
        "advice": advice,
        "impact": json.loads(row["impact_json"]) if row["impact_json"] else None,
        "weather": json.loads(row["weather_json"]) if row["weather_json"] else None,
        "referred": bool(row["referred"]), "review": review_payload(ctx, conn, row["id"], lang),
        "seeded": bool(row["seeded"]), "model_version": row["model_version"], "latency_ms": row["latency_ms"],
        "scores": {"blur": row["blur_score"], "brightness": row["brightness"],
                   "foreground_frac": row["foreground_frac"], "plant_prob": row["plant_prob"],
                   "ood_score": row["ood_score"], "ood_threshold": row["ood_threshold"]},
    }


def list_item(ctx: AppContext, row, lang: str = "en") -> dict:
    """DiagnosisListItem; `row` from BASE_FROM with SELECT_COLS."""
    return {"id": row["id"], "created_at": row["created_at"], "crop": row["crop"], "organ": row["organ"],
            "region": ctx.region(row["region_id"]), "status": row["status"],
            "top1": _pred(ctx, row["top1_class_id"], row["top1_prob"], lang) if row["top1_class_id"] else None,
            "band": row["severity_band"], "severity_pct": row["severity_pct"], "thumb_url": file_url(row["thumb_file"]),
            "referred": bool(row["referred"]), "reviewed": row["review_id"] is not None,
            "farmer": row["farmer_name"], "seeded": bool(row["seeded"])}


def fetch_row(conn: sqlite3.Connection, diagnosis_id: str):
    return conn.execute("SELECT * FROM diagnoses WHERE id = ?", (diagnosis_id,)).fetchone()


def visible_row(conn: sqlite3.Connection, user, diagnosis_id: str):
    row = fetch_row(conn, diagnosis_id)
    if row is None:
        raise ApiError(404, "not_found", f"Diagnosis {diagnosis_id} not found")
    if user["role"] != "officer" and row["user_id"] != user["id"]:
        raise ApiError(403, "forbidden", "Not your diagnosis")
    return row


# ---------- filters (shared with the stats routes) ----------

def build_filters(ctx: AppContext, *, crop=None, organ=None, class_id=None, status=None, state=None, district=None,
                  date_from=None, date_to=None, referred=None, reviewed=None, user_id=None) -> tuple[list, list]:
    where, params = [], []
    if crop is not None:
        if crop not in CROPS:
            raise invalid("crop", f"must be one of {', '.join(CROPS)}")
        where.append("d.crop = ?"), params.append(crop)
    if organ is not None:
        if organ not in ORGANS:
            raise invalid("organ", f"must be one of {', '.join(ORGANS)}")
        where.append("d.organ = ?"), params.append(organ)
    if class_id is not None:
        if class_id not in ctx.classes:
            raise invalid("class_id", "unknown class")
        where.append("d.top1_class_id = ?"), params.append(class_id)
    if status is not None:
        if status not in STATUSES:
            raise invalid("status", f"must be one of {', '.join(STATUSES)}")
        where.append("d.status = ?"), params.append(status)
    if state:
        where.append("g.state = ? COLLATE NOCASE"), params.append(state.strip())
    if district:
        where.append("g.district = ? COLLATE NOCASE"), params.append(district.strip())
    d_from, d_to = parse_day(date_from, "from"), parse_day(date_to, "to")
    if d_from and d_to and d_from > d_to:
        raise invalid("from", "after to")
    lo, hi = day_bounds_utc(d_from, d_to)
    if lo:
        where.append("d.created_at >= ?"), params.append(lo)
    if hi:
        where.append("d.created_at < ?"), params.append(hi)
    ref = bool_arg(referred, "referred")
    if ref is not None:
        where.append("d.referred = ?"), params.append(int(ref))
    rev = bool_arg(reviewed, "reviewed")
    if rev is not None:
        where.append("r.id IS NOT NULL" if rev else "r.id IS NULL")
    if user_id is not None:
        where.append("d.user_id = ?"), params.append(user_id)
    return where, params


def where_sql(where: list) -> str:
    return (" WHERE " + " AND ".join(where)) if where else ""


# ---------- create ----------

def _save_upload(path, data: bytes, content_type: str) -> None:
    if content_type == "image/jpeg":
        path.write_bytes(data)
        return
    with Image.open(io.BytesIO(data)) as im:                       # PNG -> JPEG, so <id>.jpg is a JPEG
        im.convert("RGB").save(path, "JPEG", quality=92)


def _save_thumb(path, working: Image.Image | None) -> None:
    im = working.copy() if working is not None else Image.new("RGB", (THUMB_LONG_SIDE, THUMB_LONG_SIDE), (200, 200, 200))
    im.thumbnail((THUMB_LONG_SIDE, THUMB_LONG_SIDE), Image.BICUBIC)
    im.convert("RGB").save(path, "JPEG", quality=85)


def create_diagnosis(ctx: AppContext, conn: sqlite3.Connection, user, *, image: bytes, content_type: str, crop: str,
                     organ: str, lang: str, plot_id: int | None = None, state: str | None = None,
                     district: str | None = None, lat: float | None = None, lon: float | None = None,
                     created_at: str | None = None, seeded: bool = False, with_weather: bool = True) -> str:
    """Validate, run the pipeline, write files and the row (TDD 7.5). Returns the diagnosis id.
    Field types are already parsed; value rules are checked here so seed.py gets the same checks."""
    t0 = time.perf_counter()
    if content_type not in IMAGE_TYPES:
        raise invalid("image", "must be image/jpeg or image/png")
    if crop not in CROPS:
        raise invalid("crop", f"must be one of {', '.join(CROPS)}")
    if organ not in ORGANS:
        raise invalid("organ", f"must be one of {', '.join(ORGANS)}")
    enabled = ctx.organ_enabled(crop, organ)
    if enabled is None:
        raise invalid("organ", f"{organ} is not a plant part of {crop}")
    if not enabled:
        raise ApiError(400, "organ_disabled", f"{crop} {organ} diagnosis is disabled")
    if lang not in LANGS:
        raise invalid("lang", f"must be one of {', '.join(LANGS)}")
    plot = None
    if plot_id is not None:
        plot = conn.execute("SELECT * FROM plots WHERE id = ?", (plot_id,)).fetchone()
        if plot is None or plot["user_id"] != user["id"]:
            raise invalid("plot_id", "not one of your plots")
        if plot["crop"] != crop:
            raise invalid("plot_id", f"plot crop is {plot['crop']}, not {crop}")
    form_region = resolve_state_district(ctx, state, district, required=False)
    lat, lon = check_lat_lon(lat, lon)

    # region: plot -> state/district -> nearest(lat, lon) -> user default (FR-S02)
    region_id = (plot["region_id"] if plot is not None else None) or form_region
    if region_id is None and lat is not None:
        region_id = ctx.nearest_region_id(lat, lon)
    region_id = region_id or user["region_id"]
    if region_id is None:
        raise ApiError(400, "region_required", "No region: send a plot, state/district or a location")
    region = ctx.region(region_id)

    did = str(uuid.uuid4())
    s = ctx.settings
    image_file, thumb_file = f"{did}.jpg", f"{did}_thumb.jpg"
    try:
        _save_upload(s.uploads_dir / image_file, image, content_type)
    except Exception:                                                 # undecodable PNG: keep the bytes
        (s.uploads_dir / image_file).write_bytes(image)

    with MODEL_LOCK:
        res = ctx.pipeline.run(image, crop, organ)
    _save_thumb(s.derived_dir / thumb_file, res.working_image)
    lesion_file = cam_file = None
    if res.lesion_overlay is not None:
        lesion_file = f"{did}_lesion.jpg"
        res.lesion_overlay.convert("RGB").save(s.derived_dir / lesion_file, "JPEG", quality=85)
    if res.cam_overlay is not None:
        cam_file = f"{did}_cam.jpg"
        res.cam_overlay.convert("RGB").save(s.derived_dir / cam_file, "JPEG", quality=85)

    top1 = res.top[0]["class_id"] if res.top else None
    if top1 is not None and ctx.head_of(top1) != f"{crop}_{organ}":     # Data Model 3.1
        log.error("diagnosis %s: top-1 %s not in head %s_%s; stored as error", did, top1, crop, organ)
        res.status, res.reason, res.top, top1 = "error", "internal", [], None
        res.severity_pct = res.severity_band = None
    cls = ctx.classes.get(top1) or {}

    impact = weather = None
    if res.status == "ok" and top1:
        try:
            loss = ctx.kb.loss(top1)
        except Exception:                                             # noqa: BLE001
            log.exception("kb.loss(%s) failed", top1)
            loss = None
        if impact_svc.should_compute(res.status, cls, res.severity_pct, loss):
            baseline = ctx.baselines.lookup(crop, region["state"], region["district"]) if ctx.baselines else None
            if baseline is not None:
                price = external.price_for(ctx.price, crop, region)
                impact = impact_svc.estimate(res.severity_pct, loss, baseline,
                                             plot["area_ha"] if plot is not None else None, price)
        rule = cls.get("weather_rule", "none")
        if with_weather and rule and rule != "none":
            if lat is not None:
                wlat, wlon, basis = lat, lon, "gps"
            elif plot is not None and plot["lat"] is not None:
                wlat, wlon, basis = plot["lat"], plot["lon"], "plot"
            else:
                wlat, wlon, basis = region["lat"], region["lon"], "district"
            weather = external.weather_risk(s, wlat, wlon, rule, basis)

    latency_ms = round((time.perf_counter() - t0) * 1000)
    row = {
        "id": did, "user_id": user["id"], "plot_id": plot_id, "region_id": region_id, "crop": crop, "organ": organ,
        "lat": lat, "lon": lon, "lang": lang, "status": res.status, "reason": res.reason,
        "blur_score": res.blur_score, "brightness": res.brightness, "foreground_frac": res.foreground_frac,
        "plant_prob": res.plant_prob, "ood_score": res.ood_score, "ood_threshold": res.ood_threshold,
        "top1_class_id": top1, "top1_prob": res.top[0]["prob"] if res.top else None,
        "top3_json": json.dumps([{"class_id": t["class_id"], "prob": float(t["prob"])} for t in res.top[:3]])
        if res.top else None,
        "severity_pct": res.severity_pct, "severity_band": res.severity_band if res.severity_pct is not None else None,
        "image_file": image_file, "thumb_file": thumb_file, "lesion_file": lesion_file, "cam_file": cam_file,
        "impact_json": json.dumps(impact) if impact else None, "weather_json": json.dumps(weather) if weather else None,
        "referred": 1 if res.status == "unknown" else 0, "seeded": int(seeded),
        "model_version": res.model_version or ctx.model_version, "latency_ms": latency_ms,
        "created_at": created_at or now_iso(),
    }
    with conn:
        conn.execute(f"INSERT INTO diagnoses ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
                     tuple(row.values()))
    log.info("diagnosis id=%s head=%s_%s status=%s class=%s p=%s d=%s severity=%s total_ms=%d pipeline_ms=%d",
             did, crop, organ, res.status, top1, row["top1_prob"] and round(row["top1_prob"], 3),
             res.ood_score and round(res.ood_score, 3), res.severity_pct, latency_ms, res.latency_ms)
    return did


def _opt_int(v: str | None, name: str) -> int | None:
    if v is None or v == "":
        return None
    try:
        return int(v)
    except ValueError:
        raise invalid(name, "must be an integer") from None


def _opt_float(v: str | None, name: str) -> float | None:
    if v is None or v == "":
        return None
    try:
        return float(v)
    except ValueError:
        raise invalid(name, "must be a number") from None


@router.post("/diagnoses", status_code=201)
def post_diagnosis(image: UploadFile | None = File(None), crop: str | None = Form(None),
                   organ: str | None = Form(None), plot_id: str | None = Form(None),
                   state: str | None = Form(None), district: str | None = Form(None),
                   lat: str | None = Form(None), lon: str | None = Form(None), lang: str | None = Form(None),
                   user=Depends(auth.farmer), ctx: AppContext = Depends(get_ctx),
                   conn: sqlite3.Connection = Depends(get_conn)):
    if image is None:
        raise invalid("image", "required")
    data = image.file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise ApiError(413, "image_too_large", "Image is larger than 8 MB")
    if not data:
        raise invalid("image", "empty file")
    for name, v in (("crop", crop), ("organ", organ), ("lang", lang)):
        if not v:
            raise invalid(name, "required")
    did = create_diagnosis(ctx, conn, user, image=data, content_type=(image.content_type or "").lower(),
                           crop=crop, organ=organ, lang=lang, plot_id=_opt_int(plot_id, "plot_id"),
                           state=state or None, district=district or None,
                           lat=_opt_float(lat, "lat"), lon=_opt_float(lon, "lon"))
    return diagnosis_result(ctx, conn, fetch_row(conn, did), lang)


# ---------- read ----------

@router.get("/diagnoses")
def list_diagnoses(crop: str | None = None, organ: str | None = None, class_id: str | None = None,
                   status: str | None = None, state: str | None = None, district: str | None = None,
                   date_from: str | None = Query(None, alias="from"), date_to: str | None = Query(None, alias="to"),
                   referred: str | None = None, reviewed: str | None = None, sort: str | None = None,
                   page: int | None = None, page_size: int | None = None, lang: str | None = None,
                   user=Depends(auth.current_user), ctx: AppContext = Depends(get_ctx),
                   conn: sqlite3.Connection = Depends(get_conn)):
    page, page_size = page_args(page, page_size)
    sort = sort or "created_desc"
    if sort not in SORTS:
        raise invalid("sort", f"must be one of {', '.join(SORTS)}")
    lang = check_lang(lang) or user["language"]
    where, params = build_filters(ctx, crop=crop, organ=organ, class_id=class_id, status=status, state=state,
                                  district=district, date_from=date_from, date_to=date_to, referred=referred,
                                  reviewed=reviewed, user_id=None if user["role"] == "officer" else user["id"])
    w = where_sql(where)
    total = conn.execute(f"SELECT COUNT(*) {BASE_FROM}{w}", params).fetchone()[0]
    rows = conn.execute(f"SELECT {SELECT_COLS} {BASE_FROM}{w} ORDER BY {SORTS[sort]} LIMIT ? OFFSET ?",
                        (*params, page_size, (page - 1) * page_size)).fetchall()
    return {"items": [list_item(ctx, r, lang) for r in rows], "page": page, "page_size": page_size, "total": total}


@router.get("/diagnoses/{diagnosis_id}")
def get_diagnosis(diagnosis_id: str, lang: str | None = None, user=Depends(auth.current_user),
                  ctx: AppContext = Depends(get_ctx), conn: sqlite3.Connection = Depends(get_conn)):
    row = visible_row(conn, user, diagnosis_id)
    return diagnosis_result(ctx, conn, row, check_lang(lang))


@router.post("/diagnoses/{diagnosis_id}/refer")
def refer(diagnosis_id: str, lang: str | None = None, user=Depends(auth.current_user),
          ctx: AppContext = Depends(get_ctx), conn: sqlite3.Connection = Depends(get_conn)):
    row = fetch_row(conn, diagnosis_id)
    if row is None:
        raise ApiError(404, "not_found", f"Diagnosis {diagnosis_id} not found")
    if row["user_id"] != user["id"]:
        raise ApiError(403, "forbidden", "Only the farmer who submitted it can refer a diagnosis")
    if row["status"] not in REFERABLE:
        raise invalid("status", f"a {row['status']} result cannot be referred")
    with conn:
        conn.execute("UPDATE diagnoses SET referred = 1 WHERE id = ?", (diagnosis_id,))
    return diagnosis_result(ctx, conn, fetch_row(conn, diagnosis_id), check_lang(lang))


class ReviewIn(BaseModel):
    verdict: str
    label_class_id: str | None = None
    note: str | None = None


@router.post("/diagnoses/{diagnosis_id}/review")
def review(diagnosis_id: str, body: ReviewIn, lang: str | None = None, user=Depends(auth.officer),
           ctx: AppContext = Depends(get_ctx), conn: sqlite3.Connection = Depends(get_conn)):
    row = fetch_row(conn, diagnosis_id)
    if row is None:
        raise ApiError(404, "not_found", f"Diagnosis {diagnosis_id} not found")
    if conn.execute("SELECT 1 FROM reviews WHERE diagnosis_id = ?", (diagnosis_id,)).fetchone():
        raise ApiError(409, "already_reviewed", "This diagnosis already has a review")
    v, status = body.verdict, row["status"]
    if v not in VERDICTS:
        raise invalid("verdict", f"must be one of {', '.join(VERDICTS)}")
    note = (body.note or "").strip() or None
    if note is not None and len(note) > 500:
        raise invalid("note", "at most 500 characters")
    label = body.label_class_id or None
    if v == "confirmed":
        if status not in ("ok", "uncertain"):
            raise invalid("verdict", "confirmed is allowed only for ok and uncertain results")
        if label is not None and label != row["top1_class_id"]:
            raise invalid("label_class_id", "confirmed takes the model's top-1; use corrected for another class")
        label = row["top1_class_id"]
    elif v == "corrected":
        if status in ("bad_quality", "error"):
            raise invalid("verdict", f"corrected is not allowed for {status} results")
        if label is None:
            raise invalid("label_class_id", "required for corrected")
        if label not in ctx.classes or ctx.head_of(label) != f"{row['crop']}_{row['organ']}":
            raise invalid("label_class_id", f"must be a class of {row['crop']}_{row['organ']}")
    else:
        if label is not None:
            raise invalid("label_class_id", f"not allowed for {v}")
        if v == "new_condition":
            if status in ("bad_quality", "error"):
                raise invalid("verdict", f"new_condition is not allowed for {status} results")
            if note is None:
                raise invalid("note", "required for new_condition (1 to 500 characters)")
    try:
        with conn:
            conn.execute("INSERT INTO reviews (diagnosis_id, reviewer_id, verdict, label_class_id, note, created_at) "
                         "VALUES (?, ?, ?, ?, ?, ?)", (diagnosis_id, user["id"], v, label, note, now_iso()))
    except sqlite3.IntegrityError:
        raise ApiError(409, "already_reviewed", "This diagnosis already has a review") from None
    return diagnosis_result(ctx, conn, fetch_row(conn, diagnosis_id), check_lang(lang))
