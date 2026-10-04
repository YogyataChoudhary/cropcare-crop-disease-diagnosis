"""Weather-based disease risk from Open-Meteo (TDD §9.1, Data Model §3.3 and §9 `WeatherRisk`).

`get_weather_risk` returns the `WeatherRisk` payload or None on any failure; it never raises and
never blocks a diagnosis for longer than `timeout` seconds.
"""
from __future__ import annotations

import logging
import math
from datetime import date

from .cache import get_cached, http_json, put_cached, safe

log = logging.getLogger("cropcare.services.weather")

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
DAILY_VARS = "temperature_2m_max,temperature_2m_min,precipitation_sum,relative_humidity_2m_mean"
TTL_S = 3 * 3600
RULES = ("late_blight", "humid_wet")
BASES = ("gps", "plot", "district")

# TDD §9.1 thresholds
RH_MIN = 80.0
LB_T_LOW, LB_T_HIGH = 10.0, 25.0
PRECIP_MIN_MM = 2.0


def cache_key(lat: float, lon: float, day: date | None = None) -> str:
    day = day or date.today()
    return f"weather:{lat:.2f}:{lon:.2f}:{day.isoformat()}"


def day_counts(rule: str, t_max: float, t_min: float, rh_mean: float, precip_mm: float) -> bool:
    """Whether one forecast day counts towards the risk, per TDD §9.1."""
    if rule == "late_blight":
        t_mean = (t_max + t_min) / 2.0
        return rh_mean >= RH_MIN and LB_T_LOW <= t_mean <= LB_T_HIGH
    if rule == "humid_wet":
        return rh_mean >= RH_MIN or precip_mm >= PRECIP_MIN_MM
    raise ValueError(f"unknown weather rule {rule!r}")


def level_for(n_days: int) -> str:
    """0 days low, 1 medium, 2 or 3 high."""
    if n_days <= 0:
        return "low"
    if n_days == 1:
        return "medium"
    return "high"


def _num(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def evaluate(daily: dict, rule: str, location_basis: str = "gps") -> dict | None:
    """Build the WeatherRisk payload from Open-Meteo's `daily` block (first 3 days)."""
    if rule not in RULES or not isinstance(daily, dict):
        return None
    times = daily.get("time") or []
    cols = [daily.get(k) or [] for k in
            ("temperature_2m_max", "temperature_2m_min", "relative_humidity_2m_mean",
             "precipitation_sum")]
    days = []
    for i, d in enumerate(times[:3]):
        vals = [_num(c[i]) if i < len(c) else None for c in cols]
        if any(v is None for v in vals):
            continue  # a day with a missing value cannot be judged; leave it out
        t_max, t_min, rh, precip = vals
        days.append({
            "date": str(d), "t_max": round(t_max, 1), "t_min": round(t_min, 1),
            "rh_mean": round(rh, 1), "precip_mm": round(precip, 1),
            "counts": day_counts(rule, t_max, t_min, rh, precip),
        })
    if not days:
        return None
    n = sum(1 for d in days if d["counts"])
    return {
        "rule": rule,
        "level": level_for(n),
        "days": days,
        "location_basis": location_basis if location_basis in BASES else "gps",
        "source": "Open-Meteo",
    }


def fetch_daily(lat: float, lon: float, *, timeout: float = 3.0) -> dict | None:
    """Open-Meteo daily block for 3 days, or None."""
    params = {
        "latitude": f"{lat:.2f}", "longitude": f"{lon:.2f}", "daily": DAILY_VARS,
        "forecast_days": 3, "timezone": "auto",
    }
    data = http_json("GET", OPEN_METEO_URL, params=params, timeout=timeout)
    if not isinstance(data, dict) or not isinstance(data.get("daily"), dict):
        return None
    return data["daily"]


@safe
def get_weather_risk(lat: float, lon: float, weather_rule: str | None, *, conn=None,
                     timeout: float = 3.0, location_basis: str = "gps") -> dict | None:
    """WeatherRisk dict for the class's `weather_rule`, or None (rule `none`, bad input, failure).

    `location_basis` ('gps' | 'plot' | 'district') is echoed into the payload; the caller knows
    which coordinates it passed (TDD §7.5).
    """
    if weather_rule not in RULES:
        return None
    lat, lon = _num(lat), _num(lon)
    if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    key = cache_key(lat, lon)
    daily = get_cached(conn, key)
    if daily is None:
        daily = fetch_daily(lat, lon, timeout=timeout)
        if daily is None:
            return None
        put_cached(conn, key, daily, TTL_S)
    return evaluate(daily, weather_rule, location_basis)
