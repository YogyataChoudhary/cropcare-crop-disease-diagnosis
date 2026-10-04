"""Regions (TDD §9.3, Data Model §6.1): load, get, nearest, states, districts; sanity of the
committed regions.csv, district_alias.csv and yield_baselines.csv."""
import csv
import sqlite3
from pathlib import Path

import pytest

from app.services.regions import Regions, haversine_km, norm_name

DATA = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture
def regions(tmp_path):
    p = tmp_path / "regions.csv"
    p.write_text("state,district,lat,lon\n"
                 "Karnataka,Kolar,13.1360,78.1290\n"
                 "Karnataka,Bengaluru Urban,12.9716,77.5946\n"
                 "Karnataka,Mysuru,12.2958,76.6394\n"
                 "Tamil Nadu,Krishnagiri,12.5186,78.2137\n"
                 "Uttar Pradesh,Agra,27.1767,78.0081\n")
    return Regions.load(p)


def test_load_and_get(regions):
    assert len(regions) == 5
    r = regions.get(1)
    assert r == {"id": 1, "state": "Karnataka", "district": "Kolar", "lat": 13.136, "lon": 78.129}
    assert regions.get("2")["district"] == "Bengaluru Urban"
    assert regions.get(99) is None and regions.get(None) is None and regions.get("x") is None
    r["district"] = "mutated"
    assert regions.get(1)["district"] == "Kolar"  # callers get copies


def test_states_and_districts(regions):
    assert regions.states() == ["Karnataka", "Tamil Nadu", "Uttar Pradesh"]
    assert [d["district"] for d in regions.districts("Karnataka")] == [
        "Bengaluru Urban", "Kolar", "Mysuru"]
    assert [d["district"] for d in regions.districts("  karnataka ")] == [
        "Bengaluru Urban", "Kolar", "Mysuru"]
    assert regions.districts("Atlantis") == []
    assert len(regions.all()) == 5 and regions.all()[0]["district"] == "Bengaluru Urban"


def test_nearest(regions):
    assert regions.nearest(12.97, 77.59)["district"] == "Bengaluru Urban"
    assert regions.nearest(13.0, 78.2)["district"] == "Kolar"
    assert regions.nearest(12.6, 78.25)["district"] == "Krishnagiri"  # across a state border
    assert regions.nearest("27.2", "78.0")["district"] == "Agra"
    for bad in ((None, 1), ("x", 1), (float("nan"), 77), (95, 77), (12, 200)):
        assert regions.nearest(*bad) is None
    assert Regions([]).nearest(12.9, 77.6) is None


def test_find_and_from_db(regions):
    assert regions.find("KARNATAKA", "bengaluru  urban")["id"] == 2
    assert regions.find("Karnataka", "Nowhere") is None
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE regions (id INTEGER PRIMARY KEY, state TEXT, district TEXT, "
              "lat REAL, lon REAL)")
    c.execute("INSERT INTO regions VALUES (42, 'Goa', 'North Goa', 15.5, 73.9)")
    r = Regions.from_db(c)
    assert r.get(42)["district"] == "North Goa" and r.nearest(15.4, 73.8)["id"] == 42


def test_haversine_and_norm():
    assert haversine_km(12.9716, 77.5946, 13.0827, 80.2707) == pytest.approx(290, abs=5)
    assert norm_name("  Bengaluru   Urban ") == "bengaluru urban"


@pytest.mark.skipif(not (DATA / "regions.csv").exists(), reason="regions.csv not built")
def test_committed_regions_csv():
    reg = Regions.load(DATA / "regions.csv")
    assert len(reg) > 600
    keys = [(norm_name(r["state"]), norm_name(r["district"])) for r in reg.all()]
    assert len(keys) == len(set(keys))
    for r in reg.all():
        assert 6.0 <= r["lat"] <= 37.6 and 68.0 <= r["lon"] <= 97.5, r
    assert reg.nearest(12.9716, 77.5946)["district"] == "Bengaluru Urban"
    assert reg.find("Karnataka", "Kolar") is not None
    # every alias target is a region (TDD §9.4 name matching)
    with open(DATA / "district_alias.csv", newline="") as f:
        for a in csv.DictReader(f):
            assert a["source"] == "agmarknet"
            assert reg.find(a["state"], a["des_district"]) is not None, a


@pytest.mark.skipif(not (DATA / "yield_baselines.csv").exists(), reason="not built")
def test_committed_yield_baselines():
    with open(DATA / "yield_baselines.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    assert list(rows[0]) == ["crop", "level", "state", "district", "yield_kg_ha", "years",
                             "source"]
    nat = {r["crop"]: int(r["yield_kg_ha"]) for r in rows if r["level"] == "national"}
    assert nat == {"tomato": 25100, "potato": 25500, "maize": 3280}
    assert all(r["level"] in ("district", "state", "national") for r in rows)


def test_nearest_rejects_far_points(regions):
    assert regions.nearest(37.42, -122.08) is None          # Mountain View (emulator default fix)
    assert regions.nearest(12.0, 77.59, max_km=1.0) is None
