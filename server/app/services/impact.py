"""Yield and money impact (TDD 9.6) and yield-baseline lookup (TDD 9.2, 03 Data Model 6.2)."""
import csv
import math
import re
from pathlib import Path

# National rows (TDD 9.2), used when yield_baselines.csv has no national row for the crop.
NATIONAL = {
    "tomato": {"yield_kg_ha": 25100, "years": "2020-21", "source": "Horticultural Statistics at a Glance 2021"},
    "potato": {"yield_kg_ha": 25500, "years": "2020-21", "source": "Horticultural Statistics at a Glance 2021"},
    "maize": {"yield_kg_ha": 3280, "years": "2023-24", "source": "ANGRAU Maize Outlook 2023-24"},
}
LEVELS = ("district", "state", "national")


def _norm(s: str | None) -> str:
    return re.sub(r"\s+", " ", (s or "").strip()).lower()


class YieldBaselines:
    """Rows of yield_baselines.csv; lookup falls back district -> state -> national."""

    def __init__(self, rows: list[dict]):
        self.by_key: dict[tuple, dict] = {}
        for r in rows:
            level = (r.get("level") or "").strip()
            if level not in LEVELS or not str(r.get("yield_kg_ha") or "").strip():
                continue
            key = (_norm(r.get("crop")), level, _norm(r.get("state")) if level != "national" else "",
                   _norm(r.get("district")) if level == "district" else "")
            self.by_key[key] = {"yield_kg_ha": int(round(float(r["yield_kg_ha"]))), "level": level,
                                "years": (r.get("years") or "").strip(), "source": (r.get("source") or "").strip()}
        for crop, v in NATIONAL.items():
            self.by_key.setdefault((crop, "national", "", ""), {**v, "level": "national"})

    @classmethod
    def load(cls, path: Path) -> "YieldBaselines":
        path = Path(path)
        if not path.exists():
            return cls([])
        with path.open(newline="", encoding="utf-8") as f:
            return cls(list(csv.DictReader(f)))

    def lookup(self, crop: str, state: str | None, district: str | None) -> dict | None:
        crop, s, d = _norm(crop), _norm(state), _norm(district)
        for key in ((crop, "district", s, d), (crop, "state", s, ""), (crop, "national", "", "")):
            if key in self.by_key and (key[1] == "national" or s):
                return self.by_key[key]
        return None


def _round(x: float) -> int:
    """Half-up to a whole number (Python's round() is half-to-even)."""
    return int(math.floor(x + 0.5))


def should_compute(status: str, cls: dict, severity_pct: int | None, loss: dict | None) -> bool:
    """Status ok, a non-healthy class with measured severity, and a KB loss cap (TDD 9.6)."""
    return (status == "ok" and not cls.get("healthy") and bool(cls.get("severity")) and severity_pct is not None
            and loss is not None and loss.get("cap_pct") is not None)


def price_fields(price: dict | None) -> tuple[float | None, str | None, str | None, bool]:
    """(₹ per quintal, level, date, is_seed) from services.price.get_price output (agent B)."""
    if not price:
        return None, None, None, False
    value = next((price[k] for k in ("price_per_quintal", "modal_price_per_quintal", "rupees_per_quintal", "price")
                  if price.get(k) is not None), None)
    if value is None:
        return None, None, None, False
    level = price.get("price_level") or price.get("level")
    is_seed = bool(price.get("price_is_seed") or price.get("is_seed")) or level == "seed"
    if level not in LEVELS:
        level = "national"                    # the seed price is the national median (TDD 9.4)
    date = price.get("price_date") or price.get("date") or price.get("arrival_date")
    return float(value), level, (str(date) if date else None), is_seed


def estimate(severity_pct: float, loss: dict, baseline: dict, area_ha: float | None, price: dict | None) -> dict:
    """Impact payload (shared/types.ts). kg rounded to whole kg, ₹ to whole rupees."""
    cap = float(loss["cap_pct"])
    slope = float(loss["slope"]) if loss.get("slope") is not None else cap / 50.0
    loss_pct = min(cap, slope * float(severity_pct))
    efficacy = float(loss.get("control_efficacy") or 0.0)
    per_hectare = area_ha is None
    area = 1.0 if per_hectare else float(area_ha)
    kg_untreated = baseline["yield_kg_ha"] * area * loss_pct / 100.0
    kg_treated = kg_untreated * (1.0 - efficacy) if efficacy > 0 else None
    ppq, level, date, is_seed = price_fields(price)
    per_kg = ppq / 100.0 if ppq is not None else None
    rs_untreated = _round(kg_untreated * per_kg) if per_kg is not None else None
    rs_treated = _round(kg_treated * per_kg) if per_kg is not None and kg_treated is not None else None
    return {
        "area_ha": round(area, 4), "per_hectare": per_hectare,
        "baseline_kg_ha": baseline["yield_kg_ha"], "baseline_level": baseline["level"],
        "baseline_years": baseline.get("years", ""), "baseline_source": baseline.get("source", ""),
        "loss_pct": round(loss_pct, 2), "loss_type": "yield",
        "price_per_quintal": ppq, "price_level": level, "price_date": date, "price_is_seed": is_seed,
        "kg_lost_untreated": _round(kg_untreated), "rupees_untreated": rs_untreated,
        "kg_lost_treated": _round(kg_treated) if kg_treated is not None else None, "rupees_treated": rs_treated,
        "treatment_delta_rupees": (rs_untreated - rs_treated) if rs_treated is not None else None,
        "control_efficacy": efficacy,
        "loss_source": loss.get("source_text") or "",
    }
