"""Modelled topsoil properties from ISRIC SoilGrids v2.0 (TDD §9.5, Data Model §9 `SoilSnapshot`).

Soil is not cached in `api_cache` (Data Model §3.3: it is stored on the plot as `soil_json`).
`conn` is accepted for interface symmetry and is unused. Returns None on any failure.
"""
from __future__ import annotations

import logging
import math

from .cache import http_json, safe

log = logging.getLogger("cropcare.services.soil")

SOILGRIDS_URL = "https://rest.isric.org/soilgrids/v2.0/properties/query"
PROPERTIES = ("phh2o", "soc", "nitrogen", "clay", "sand")
DEPTH = "0-5cm"
SOURCE = "ISRIC SoilGrids v2.0"

# TDD §9.5 conversions: output key, divisor, decimals
CONVERSIONS = {
    "phh2o": ("ph", 10.0, 1),
    "soc": ("soc_g_kg", 10.0, 1),
    "nitrogen": ("n_g_kg", 100.0, 2),
    "clay": ("clay_pct", 10.0, 1),
    "sand": ("sand_pct", 10.0, 1),
}


def parse(data: dict) -> dict | None:
    """SoilSnapshot dict from a SoilGrids query response, or None if any property is missing."""
    layers = (data or {}).get("properties", {}).get("layers") or []
    means: dict[str, float] = {}
    for layer in layers:
        name = layer.get("name")
        for d in layer.get("depths") or []:
            if d.get("label") == DEPTH:
                v = (d.get("values") or {}).get("mean")
                if isinstance(v, (int, float)) and math.isfinite(v):
                    means[name] = float(v)
    if any(p not in means for p in PROPERTIES):
        return None  # e.g. water, urban or no-data pixel
    out = {key: round(means[p] / div, nd) for p, (key, div, nd) in CONVERSIONS.items()}
    out["depth"] = DEPTH
    out["source"] = SOURCE
    return out


@safe
def get_soil(lat: float, lon: float, *, conn=None, timeout: float = 3.0) -> dict | None:
    """SoilSnapshot for the point, or None (bad input, timeout, network off, no data)."""
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    params = [("lon", f"{lon:.4f}"), ("lat", f"{lat:.4f}")]
    params += [("property", p) for p in PROPERTIES]
    params += [("depth", DEPTH), ("value", "mean")]
    data = http_json("GET", SOILGRIDS_URL, params=params, timeout=timeout)
    if not isinstance(data, dict):
        return None
    return parse(data)
