"""Officer endpoints: /review-queue, /reviews/export.csv, /stats/*, /model/report (TDD 7.4, 03 Data Model 9.3)."""
import csv
import io
import json
import logging
import sqlite3
from collections import Counter
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from .. import auth
from .common import (BANDS, STATUSES, AppContext, check_lang, get_conn, get_ctx, local_date, page_args, parse_day,
                     file_url, invalid)
from .diagnoses import BASE_FROM, SELECT_COLS, _pred, build_filters, list_item, where_sql

router = APIRouter(tags=["portal"])
log = logging.getLogger("cropcare")

QUEUE_WHERE = "r.id IS NULL AND (d.referred = 1 OR d.status IN ('unknown','uncertain'))"   # Data Model 3.2
BAND_ORDER = {b: i for i, b in enumerate(BANDS)}
STAT_COLS = "d.id, d.status, d.severity_band, d.top1_class_id, d.created_at, d.region_id, d.referred, " \
            "r.id AS review_id, r.verdict AS verdict"


def _filtered(ctx, conn, crop, organ, state, district, date_from, date_to):
    where, params = build_filters(ctx, crop=crop, organ=organ, state=state, district=district,
                                  date_from=date_from, date_to=date_to)
    return conn.execute(f"SELECT {STAT_COLS} {BASE_FROM}{where_sql(where)} ORDER BY d.created_at",
                        params).fetchall(), where, params


def unknown_rate(rows) -> float:
    """unknown / (all except bad_quality and error) (Data Model 9.3); 0 when there is nothing to divide."""
    denom = sum(1 for r in rows if r["status"] not in ("bad_quality", "error"))
    return round(sum(1 for r in rows if r["status"] == "unknown") / denom, 4) if denom else 0.0


def expert_agreement(verdicts) -> float | None:
    c = Counter(verdicts)
    n = c["confirmed"] + c["corrected"]
    return round(c["confirmed"] / n, 4) if n else None


def dominant_class(rows) -> str | None:
    """Most frequent top-1 among ok results; ties broken by the latest (rows are in time order)."""
    counts, latest = Counter(), {}
    for r in rows:
        if r["status"] == "ok" and r["top1_class_id"]:
            counts[r["top1_class_id"]] += 1
            latest[r["top1_class_id"]] = r["created_at"]
    if not counts:
        return None
    return max(counts, key=lambda c: (counts[c], latest[c]))


def worst_band(rows) -> str | None:
    bands = [r["severity_band"] for r in rows if r["status"] == "ok" and r["severity_band"]]
    return max(bands, key=BAND_ORDER.get) if bands else None


# ---------- review queue and export ----------

@router.get("/review-queue")
def review_queue(page: int | None = None, page_size: int | None = None, lang: str | None = None,
                 user=Depends(auth.officer), ctx: AppContext = Depends(get_ctx),
                 conn: sqlite3.Connection = Depends(get_conn)):
    page, page_size = page_args(page, page_size)
    lang = check_lang(lang) or "en"
    total = conn.execute(f"SELECT COUNT(*) {BASE_FROM} WHERE {QUEUE_WHERE}").fetchone()[0]
    rows = conn.execute(f"SELECT {SELECT_COLS} {BASE_FROM} WHERE {QUEUE_WHERE} "
                        "ORDER BY d.created_at ASC, d.id ASC LIMIT ? OFFSET ?",
                        (page_size, (page - 1) * page_size)).fetchall()
    items = []
    for r in rows:
        item = list_item(ctx, r, lang)
        item.update(queue_reason=r["status"] if r["status"] in ("unknown", "uncertain") else "referred",
                    top=[_pred(ctx, t["class_id"], t["prob"], lang) for t in json.loads(r["top3_json"] or "[]")],
                    cam_url=file_url(r["cam_file"]), image_url=file_url(r["image_file"]))
        items.append(item)
    return {"items": items, "page": page, "page_size": page_size, "total": total}


EXPORT_COLS = ["diagnosis_id", "image_file", "crop", "organ", "model_top1", "model_prob", "status", "verdict",
               "label_class_id", "note", "reviewer", "reviewed_at"]


@router.get("/reviews/export.csv")
def export_reviews(user=Depends(auth.officer), conn: sqlite3.Connection = Depends(get_conn)):
    rows = conn.execute(
        "SELECT d.id, d.image_file, d.crop, d.organ, d.top1_class_id, d.top1_prob, d.status, r.verdict, "
        "r.label_class_id, r.note, u.username, r.created_at FROM reviews r JOIN diagnoses d ON d.id = r.diagnosis_id "
        "JOIN users u ON u.id = r.reviewer_id ORDER BY r.created_at, r.id").fetchall()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(EXPORT_COLS)
    for r in rows:
        w.writerow(["" if v is None else (round(v, 4) if isinstance(v, float) else v) for v in tuple(r)])
    return Response(buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="cropcare_reviews.csv"'})


# ---------- stats ----------

@router.get("/stats/overview")
def overview(crop: str | None = None, organ: str | None = None, state: str | None = None,
             district: str | None = None, date_from: str | None = Query(None, alias="from"),
             date_to: str | None = Query(None, alias="to"), user=Depends(auth.officer),
             ctx: AppContext = Depends(get_ctx), conn: sqlite3.Connection = Depends(get_conn)):
    rows, where, params = _filtered(ctx, conn, crop, organ, state, district, date_from, date_to)
    by_status = {s: 0 for s in STATUSES}
    by_band = {b: 0 for b in BANDS}
    classes = Counter()
    for r in rows:
        by_status[r["status"]] += 1
        if r["status"] == "ok":
            if r["severity_band"]:
                by_band[r["severity_band"]] += 1
            if r["top1_class_id"]:
                classes[r["top1_class_id"]] += 1
    pending = sum(1 for r in rows if r["review_id"] is None
                  and (r["referred"] or r["status"] in ("unknown", "uncertain")))
    latest = conn.execute(f"SELECT {SELECT_COLS} {BASE_FROM}{where_sql(where)} "
                          "ORDER BY d.created_at DESC, d.id DESC LIMIT 8", params).fetchall()
    return {"total": len(rows), "by_status": by_status, "by_band": by_band, "unknown_rate": unknown_rate(rows),
            "top_classes": [{"class_id": c, "name": ctx.name(c, "en"), "count": n}
                            for c, n in sorted(classes.items(), key=lambda kv: (-kv[1], kv[0]))[:5]],
            "pending_reviews": pending, "expert_agreement": expert_agreement(r["verdict"] for r in rows),
            "latest": [list_item(ctx, r) for r in latest]}


@router.get("/stats/map")
def stats_map(crop: str | None = None, organ: str | None = None, state: str | None = None,
              district: str | None = None, date_from: str | None = Query(None, alias="from"),
              date_to: str | None = Query(None, alias="to"), user=Depends(auth.officer),
              ctx: AppContext = Depends(get_ctx), conn: sqlite3.Connection = Depends(get_conn)):
    rows, _, _ = _filtered(ctx, conn, crop, organ, state, district, date_from, date_to)
    by_region: dict[int, list] = {}
    for r in rows:
        by_region.setdefault(r["region_id"], []).append(r)
    out = []
    for rid, rs in by_region.items():
        dom = dominant_class(rs)
        out.append({"region": ctx.region(rid), "count": len(rs), "dominant_class_id": dom,
                    "dominant_class_name": ctx.name(dom, "en"), "worst_band": worst_band(rs),
                    "unknown_rate": unknown_rate(rs)})
    return sorted(out, key=lambda m: (-m["count"], m["region"]["state"] if m["region"] else "",
                                      m["region"]["district"] if m["region"] else ""))


def week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())                           # ISO week, Monday start


@router.get("/stats/trends")
def trends(crop: str | None = None, organ: str | None = None, state: str | None = None,
           district: str | None = None, date_from: str | None = Query(None, alias="from"),
           date_to: str | None = Query(None, alias="to"), class_id: str | None = None,
           user=Depends(auth.officer), ctx: AppContext = Depends(get_ctx),
           conn: sqlite3.Connection = Depends(get_conn)):
    if class_id is not None and class_id not in ctx.classes:
        raise invalid("class_id", "unknown class")
    rows, _, _ = _filtered(ctx, conn, crop, organ, state, district, date_from, date_to)
    d_from, d_to = parse_day(date_from, "from"), parse_day(date_to, "to")
    days = [local_date(r["created_at"]) for r in rows]
    lo = d_from or (min(days) if days else None)
    hi = d_to or (max(max(days), date.today()) if days else None)
    if lo is None or hi is None:
        return []
    weeks: dict[date, list] = {}
    w = week_start(lo)
    while w <= hi:
        weeks[w] = []
        w += timedelta(days=7)
    for r, d in zip(rows, days):
        weeks.setdefault(week_start(d), []).append(r)
    out = []
    for w in sorted(weeks):
        rs = weeks[w]
        by_band = {b: 0 for b in BANDS}
        by_class = Counter()
        for r in rs:
            if r["status"] == "ok":
                if r["severity_band"]:
                    by_band[r["severity_band"]] += 1
                if r["top1_class_id"]:
                    by_class[r["top1_class_id"]] += 1
        if class_id is not None:
            by_class = {class_id: by_class.get(class_id, 0)}
        out.append({"week_start": w.isoformat(), "by_band": by_band,
                    "unknown": sum(1 for r in rs if r["status"] == "unknown"), "total": len(rs),
                    "unknown_rate": unknown_rate(rs) if rs else None, "by_class": dict(by_class)})
    return out


# ---------- model report ----------

def _read_json(path):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return None
    except Exception:                                                # noqa: BLE001
        log.exception("cannot read %s", path)
        return None


@router.get("/model/report")
def model_report(user=Depends(auth.officer), ctx: AppContext = Depends(get_ctx),
                 conn: sqlite3.Connection = Depends(get_conn)):
    md = ctx.settings.model_dir
    ev = _read_json(md / "eval_report.json")
    fallbacks = _read_json(md / "accepted_fallbacks.json")
    if fallbacks is None:
        fallbacks = (ev or {}).get("accepted_fallbacks") or {}
    verdicts = [r[0] for r in conn.execute("SELECT verdict FROM reviews")]
    return {"eval": ev, "accepted_fallbacks": fallbacks, "expert_agreement": expert_agreement(verdicts),
            "reviews": len(verdicts), "thresholds": _read_json(md / "thresholds.json")}
