"""Shared route plumbing: the app context, errors (03 Data Model 9.5), DB dependency, serialisers, filters."""
import re
import sqlite3
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any

from fastapi import Request

from .. import db

LANGS = ("en", "kn", "hi", "ta")
CROPS = ("tomato", "potato", "maize")
ORGANS = ("leaf", "tuber")
STATUSES = ("ok", "uncertain", "unknown", "not_plant", "bad_quality", "error")
BANDS = ("healthy", "mild", "moderate", "severe", "critical")
INDIA_LAT, INDIA_LON = (6.0, 38.0), (68.0, 98.0)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def invalid(field_name: str, why: str = "invalid value") -> ApiError:
    return ApiError(400, "invalid_input", f"{field_name}: {why}")


def norm(s: str | None) -> str:
    """Name matching: lower-case, trimmed, spaces collapsed (TDD 9.4)."""
    return re.sub(r"\s+", " ", (s or "").strip()).lower()


@dataclass
class AppContext:
    settings: Any
    taxonomy: dict
    classes: dict                       # class_id -> classes.yaml entry
    kb: Any
    regions_svc: Any                    # services.regions.Regions (agent B) — used for nearest()
    pipeline: Any
    price: Any = None
    baselines: Any = None
    regions: dict = field(default_factory=dict)      # id -> Region dict
    region_keys: dict = field(default_factory=dict)  # (norm state, norm district) -> id

    # ---- taxonomy ----
    def name(self, class_id: str | None, lang: str = "en") -> str | None:
        if class_id is None:
            return None
        names = (self.classes.get(class_id) or {}).get("names") or {}
        return names.get(lang) or names.get("en") or class_id

    def head_of(self, class_id: str) -> str | None:
        c = self.classes.get(class_id)
        return f"{c['crop']}_{c['organ']}" if c else None

    def organ_enabled(self, crop: str, organ: str) -> bool | None:
        """True/False if the organ exists for the crop, None if it does not exist at all."""
        o = (self.taxonomy.get("organs", {}).get(crop) or {}).get(organ)
        return None if o is None else bool(o.get("enabled"))

    @property
    def tuber_enabled(self) -> bool:
        return bool(self.organ_enabled("potato", "tuber"))

    @property
    def model_version(self) -> str:
        return str(getattr(self.pipeline, "model_version", "") or "")

    # ---- regions ----
    def region(self, region_id: int | None) -> dict | None:
        return self.regions.get(region_id) if region_id is not None else None

    def region_id(self, state: str | None, district: str | None) -> int | None:
        return self.region_keys.get((norm(state), norm(district)))

    def nearest_region_id(self, lat: float, lon: float) -> int | None:
        r = self.regions_svc.nearest(lat, lon) if self.regions_svc is not None else None
        return self.region_id(r.get("state"), r.get("district")) if r else None


def get_ctx(request: Request) -> AppContext:
    return request.app.state.ctx


def get_conn(request: Request):
    conn = db.connect(request.app.state.ctx.settings.db_path)
    try:
        yield conn
    finally:
        conn.close()


# ---------- validation helpers ----------

def check_lang(lang: str | None, field_name: str = "lang") -> str | None:
    if lang is not None and lang not in LANGS:
        raise invalid(field_name, f"must be one of {', '.join(LANGS)}")
    return lang


def resolve_state_district(ctx: AppContext, state: str | None, district: str | None,
                           required: bool = True) -> int | None:
    if state is None and district is None and not required:
        return None
    if not state or not str(state).strip():
        raise invalid("state", "required")
    if not district or not str(district).strip():
        raise invalid("district", "required")
    rid = ctx.region_id(state, district)
    if rid is None:
        raise invalid("district", f"unknown state/district: {state} / {district}")
    return rid


def check_lat_lon(lat: float | None, lon: float | None) -> tuple[float | None, float | None]:
    """Both or neither; India bounding box (03 Data Model 9.2); rounded to 4 decimals (3.1)."""
    if (lat is None) != (lon is None):
        raise invalid("lat" if lat is None else "lon", "lat and lon must be sent together")
    if lat is None:
        return None, None
    if not INDIA_LAT[0] <= lat <= INDIA_LAT[1]:
        raise invalid("lat", "outside India (6 to 38 N)")
    if not INDIA_LON[0] <= lon <= INDIA_LON[1]:
        raise invalid("lon", "outside India (68 to 98 E)")
    return round(lat, 4), round(lon, 4)


def page_args(page: int | None, page_size: int | None) -> tuple[int, int]:
    page = 1 if page is None else page
    page_size = 25 if page_size is None else page_size
    if page < 1:
        raise invalid("page", "must be >= 1")
    if not 1 <= page_size <= 100:
        raise invalid("page_size", "must be 1 to 100")
    return page, page_size


def parse_day(s: str | None, field_name: str) -> date | None:
    if s is None or s == "":
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        raise invalid(field_name, "expected YYYY-MM-DD") from None


def local_tz():
    return datetime.now().astimezone().tzinfo


def day_bounds_utc(d_from: date | None, d_to: date | None) -> tuple[str | None, str | None]:
    """Inclusive local dates -> [start, end) UTC ISO strings comparable with created_at."""
    tz = local_tz()
    lo = db.now_iso(datetime.combine(d_from, time.min, tz)) if d_from else None
    hi = db.now_iso(datetime.combine(d_to + timedelta(days=1), time.min, tz)) if d_to else None
    return lo, hi


def local_date(created_at: str) -> date:
    return db.parse_iso(created_at).astimezone(local_tz()).date()


def bool_arg(v: str | None, field_name: str) -> bool | None:
    if v is None or v == "":
        return None
    s = v.strip().lower()
    if s in ("1", "true", "yes"):
        return True
    if s in ("0", "false", "no"):
        return False
    raise invalid(field_name, "expected true or false")


# ---------- serialisers (shared/types.ts) ----------

def user_payload(ctx: AppContext, u: sqlite3.Row) -> dict:
    return {"id": u["id"], "username": u["username"], "role": u["role"], "display_name": u["display_name"],
            "language": u["language"], "region": ctx.region(u["region_id"])}


def file_url(name: str | None) -> str | None:
    return f"/files/{name}" if name else None
