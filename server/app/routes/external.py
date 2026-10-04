"""Calls into the external-data services (agent B's modules) with a hard time budget.

Every failure (exception, timeout, missing module) becomes None plus a log line: a diagnosis or a plot never
fails because of weather, soil or price (FR-S04, TDD 9). Each call that may hit the network runs in a worker
thread with its own DB connection, so a call that overruns its budget cannot touch the request's connection.
"""
import logging
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout

from .. import db

log = logging.getLogger("cropcare")
_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="external")
GRACE_S = 0.5                       # on top of the services' own 3 s httpx timeout


def _with_conn(db_path, fn, *args, **kw):
    conn = db.connect(db_path) if db_path else None
    try:
        return fn(*args, conn=conn, **kw)
    finally:
        if conn is not None:
            conn.close()


def call_with_budget(what: str, budget_s: float, db_path, fn, *args, **kw):
    try:
        fut = _POOL.submit(_with_conn, db_path, fn, *args, **kw)
        return fut.result(timeout=budget_s + GRACE_S)
    except FutureTimeout:
        log.warning("%s: over the %.1f s budget, returning null", what, budget_s)
    except Exception as e:                                        # noqa: BLE001 — degrade, never fail
        log.warning("%s failed (%s: %s), returning null", what, type(e).__name__, e)
    return None


def weather_risk(settings, lat: float, lon: float, rule: str, basis: str) -> dict | None:
    """WeatherRisk with location_basis set here (the service does not know where the point came from)."""
    try:
        from ..services import weather
    except Exception as e:                                        # noqa: BLE001
        log.warning("weather service unavailable (%s)", e)
        return None
    w = call_with_budget("weather", settings.weather_budget_s, settings.db_path, weather.get_weather_risk,
                         lat, lon, rule, timeout=settings.weather_budget_s)
    if not isinstance(w, dict):
        return None
    return {**w, "location_basis": basis}


def soil_snapshot(settings, lat: float, lon: float) -> dict | None:
    try:
        from ..services import soil
    except Exception as e:                                        # noqa: BLE001
        log.warning("soil service unavailable (%s)", e)
        return None
    s = call_with_budget("soil", settings.weather_budget_s, settings.db_path, soil.get_soil, lat, lon,
                         timeout=settings.weather_budget_s)
    return s if isinstance(s, dict) else None


def price_for(price_service, crop: str, region: dict | None) -> dict | None:
    """Cache-only read (TDD 9.4): no network, so no thread."""
    if price_service is None:
        return None
    try:
        p = price_service.get_price(crop, region)
        return p if isinstance(p, dict) else None
    except Exception as e:                                        # noqa: BLE001
        log.warning("price lookup failed (%s: %s), returning null", type(e).__name__, e)
        return None
