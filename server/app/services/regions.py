"""District list with centroids (TDD §9.3, Data Model §6.1).

Region dicts carry the `regions.csv` columns (state, district, lat, lon) plus `id`. With
`Regions.load(csv)` the id is the 1-based row order of the file; with `Regions.from_db(conn)` it is
`regions.id` from SQLite (use this one inside the API so ids match foreign keys).
"""
from __future__ import annotations

import csv
import math
import re
from pathlib import Path


def norm_name(s: str | None) -> str:
    """Lower-case, trim and collapse spaces (TDD §9.4 name matching)."""
    return re.sub(r"\s+", " ", (s or "").strip()).lower()


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


class Regions:
    def __init__(self, rows: list[dict]):
        self._rows = [dict(r) for r in rows]
        self._by_id = {r["id"]: r for r in self._rows}
        self._by_state: dict[str, list[dict]] = {}
        for r in self._rows:
            self._by_state.setdefault(norm_name(r["state"]), []).append(r)
        for lst in self._by_state.values():
            lst.sort(key=lambda r: norm_name(r["district"]))
        self._by_name = {(norm_name(r["state"]), norm_name(r["district"])): r for r in self._rows}

    @classmethod
    def load(cls, path) -> "Regions":
        rows = []
        with open(Path(path), newline="", encoding="utf-8") as f:
            for i, rec in enumerate(csv.DictReader(f), start=1):
                rows.append({"id": i, "state": rec["state"].strip(),
                             "district": rec["district"].strip(),
                             "lat": float(rec["lat"]), "lon": float(rec["lon"])})
        return cls(rows)

    @classmethod
    def from_db(cls, conn) -> "Regions":
        cur = conn.execute("SELECT id, state, district, lat, lon FROM regions")
        return cls([{"id": int(r[0]), "state": r[1], "district": r[2],
                     "lat": float(r[3]), "lon": float(r[4])} for r in cur.fetchall()])

    def __len__(self) -> int:
        return len(self._rows)

    def all(self) -> list[dict]:
        return sorted((dict(r) for r in self._rows),
                      key=lambda r: (norm_name(r["state"]), norm_name(r["district"])))

    def get(self, region_id) -> dict | None:
        try:
            r = self._by_id.get(int(region_id))
        except (TypeError, ValueError):
            return None
        return dict(r) if r else None

    def find(self, state: str, district: str) -> dict | None:
        """Region by state and district name (case-insensitive, spaces collapsed)."""
        r = self._by_name.get((norm_name(state), norm_name(district)))
        return dict(r) if r else None

    def nearest(self, lat, lon, max_km: float = 250.0) -> dict | None:
        """Region with the nearest centroid (haversine), or None for invalid input / no regions / nothing
        within max_km (a fix outside India must not map to a far-away district)."""
        try:
            lat, lon = float(lat), float(lon)
        except (TypeError, ValueError):
            return None
        if not (math.isfinite(lat) and math.isfinite(lon)
                and -90 <= lat <= 90 and -180 <= lon <= 180) or not self._rows:
            return None
        best = min(self._rows, key=lambda r: haversine_km(lat, lon, r["lat"], r["lon"]))
        return dict(best) if haversine_km(lat, lon, best["lat"], best["lon"]) <= max_km else None

    def states(self) -> list[str]:
        return sorted({lst[0]["state"] for lst in self._by_state.values()}, key=norm_name)

    def districts(self, state: str) -> list[dict]:
        return [dict(r) for r in self._by_state.get(norm_name(state), [])]
