"""Build server/data/yield_baselines.csv (TDD §9.2, Data Model §6.2, doc 06 phase 4 step 4).

Inputs: DES Area-Production-Yield district exports (data.desagri.gov.in APY report) saved as CSV in
`data/external/des/`, or the dataful.in per-state mirrors of the same DES data in
`data/external/dataful/`. Column names are detected (year / state / district / crop / season /
area / production); area must be hectares and production tonnes.

- District baseline = 1000 × Σ production (t) ÷ Σ area (ha) over all seasons of the latest 5 crop
  years in which both are > 0 (kg/ha); at least 3 such years, else the district is left out and
  uses the state baseline.
- State baseline = the same over all districts of the state.
- National rows are always written (TDD §9.2): tomato 25,100 and potato 25,500 kg/ha (2020-21,
  Horticultural Statistics at a Glance 2021), maize 3,280 kg/ha (2023-24, ANGRAU Maize Outlook).

If no input file is present (DES unreachable and dataful.in downloads need an account, as on
2026-10-04), only the national rows are written: the doc 06 fallback ("other states use the
national baseline"). District names are kept as in the source (TDD §9.3); names that do not match
regions.csv are reported.

Run from ml/: `../.venv/bin/python build_yield_baselines.py`
"""
from __future__ import annotations

import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT_DIRS = [ROOT / "data" / "external" / "des", ROOT / "data" / "external" / "dataful"]
OUT = ROOT / "server" / "data" / "yield_baselines.csv"
REGIONS = ROOT / "server" / "data" / "regions.csv"

CROPS = {"maize": "maize", "potato": "potato"}
NATIONAL = [
    ("tomato", 25100, "2020-21", "Horticultural Statistics at a Glance 2021, MoA&FW"),
    ("potato", 25500, "2020-21", "Horticultural Statistics at a Glance 2021, MoA&FW"),
    ("maize", 3280, "2023-24", "ANGRAU Maize Outlook 2023-24 (356.73 lakh t / 108.87 lakh ha)"),
]
N_YEARS, MIN_YEARS = 5, 3
FIELDS = ["crop", "level", "state", "district", "yield_kg_ha", "years", "source"]

COLS = {
    "year": ("crop_year", "year", "fiscal_year", "crop year"),
    "state": ("state", "state_name", "state name"),
    "district": ("district", "district_name", "district name", "district_as_per_source"),
    "crop": ("crop", "crop_name", "crop name"),
    "area": ("area", "area (hectare)", "area_ha", "area (ha)", "area_hectare"),
    "production": ("production", "production (tonnes)", "production_t", "production (tonne)"),
}


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip()).lower()


def find_cols(header: list[str]) -> dict[str, str] | None:
    lower = {norm(h): h for h in header}
    out = {}
    for key, names in COLS.items():
        hit = next((lower[n] for n in names if n in lower), None)
        if hit is None:
            return None
        out[key] = hit
    return out


def num(x) -> float:
    try:
        return float(str(x).replace(",", ""))
    except (TypeError, ValueError):
        return 0.0


def year_key(y: str) -> str:
    """'2022-23' or '2022 - 2023' or '2022' -> '2022-23'."""
    m = re.match(r"\s*(\d{4})\s*(?:-\s*(\d{2,4}))?", str(y))
    if not m:
        return str(y).strip()
    a = int(m.group(1))
    return f"{a}-{(a + 1) % 100:02d}"


def read_rows():
    files = [p for d in INPUT_DIRS if d.exists() for p in sorted(d.glob("*.csv"))]
    rows, used = [], []
    for p in files:
        with open(p, newline="", encoding="utf-8-sig") as f:
            r = csv.DictReader(f)
            cols = find_cols(r.fieldnames or [])
            if cols is None:
                continue
            n0 = len(rows)
            for rec in r:
                crop = CROPS.get(norm(rec[cols["crop"]]))
                if not crop:
                    continue
                rows.append({"crop": crop, "year": year_key(rec[cols["year"]]),
                             "state": rec[cols["state"]].strip(),
                             "district": rec[cols["district"]].strip(),
                             "area": num(rec[cols["area"]]),
                             "production": num(rec[cols["production"]])})
            used.append((p.name, len(rows) - n0))
    return rows, used


def baseline(by_year: dict[str, list[float]]) -> tuple[int, str] | None:
    """by_year: year -> [Σ production t, Σ area ha]."""
    years = sorted(y for y, (p, a) in by_year.items() if p > 0 and a > 0)[-N_YEARS:]
    if len(years) < MIN_YEARS:
        return None
    p = sum(by_year[y][0] for y in years)
    a = sum(by_year[y][1] for y in years)
    return int(round(1000 * p / a)), f"{years[0]} to {years[-1]}"


def main() -> int:
    rows, used = read_rows()
    out = []
    covered: dict[str, set[str]] = defaultdict(set)
    if rows:
        src = "DES APY, data.desagri.gov.in"
        dist = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))
        state = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))
        for r in rows:
            if r["area"] <= 0 or r["production"] <= 0:
                continue  # a season with a missing value does not enter the sums
            for acc, key in ((dist, (r["crop"], r["state"], r["district"])),
                             (state, (r["crop"], r["state"]))):
                acc[key][r["year"]][0] += r["production"]
                acc[key][r["year"]][1] += r["area"]
        for (crop, st), by_year in sorted(state.items()):
            b = baseline(by_year)
            if b:
                out.append({"crop": crop, "level": "state", "state": st, "district": "",
                            "yield_kg_ha": b[0], "years": b[1], "source": src})
                covered[crop].add(st)
        for (crop, st, d), by_year in sorted(dist.items()):
            b = baseline(by_year)
            if b:
                out.append({"crop": crop, "level": "district", "state": st, "district": d,
                            "yield_kg_ha": b[0], "years": b[1], "source": src})
    for crop, y, years, src in NATIONAL:
        out.append({"crop": crop, "level": "national", "state": "", "district": "",
                    "yield_kg_ha": y, "years": years, "source": src})
    order = {"national": 0, "state": 1, "district": 2}
    out.sort(key=lambda r: (r["crop"], order[r["level"]], r["state"], r["district"]))
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(out)

    print(f"inputs: {used or 'none (national baselines only, doc 06 fallback)'}")
    for crop in ("maize", "potato"):
        n_d = sum(1 for r in out if r["crop"] == crop and r["level"] == "district")
        print(f"{crop}: {len(covered[crop])} states, {n_d} districts: {sorted(covered[crop])}")
    if REGIONS.exists() and rows:
        with open(REGIONS, newline="", encoding="utf-8") as f:
            reg = {(norm(r["state"]), norm(r["district"])) for r in csv.DictReader(f)}
        miss = sorted({(r["state"], r["district"]) for r in out if r["level"] == "district"
                       and (norm(r["state"]), norm(r["district"])) not in reg})
        print(f"district baselines whose name is not in regions.csv: {len(miss)}")
    print(f"wrote {OUT} ({len(out)} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
