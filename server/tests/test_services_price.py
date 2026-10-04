"""Price service (TDD §9.4): fetch with mocked HTTP, fallback chain district -> state ->
national -> price_last -> prices_seed.csv, name matching with district_alias.csv."""
import sqlite3
from datetime import date, timedelta

import httpx
import pytest

from app.services import price
from app.services.cache import API_CACHE_DDL, put_cached
from app.services.price import PriceService, last_key, price_key

TODAY = date.today()


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def boom(*a, **k):
        raise httpx.ConnectError("network disabled in tests")
    monkeypatch.setattr(httpx, "request", boom)


@pytest.fixture
def data_dir(tmp_path):
    (tmp_path / "prices_seed.csv").write_text(
        "commodity,modal_price_per_quintal,level,arrival_date,source\n"
        "Tomato,1824,national,2026-09-25,seed src\nPotato,1224,national,2026-09-25,seed src\n"
        "Maize,2307,national,2026-09-25,seed src\n")
    (tmp_path / "district_alias.csv").write_text(
        "source,state,source_district,des_district\n"
        "agmarknet,Karnataka,Bengaluru,Bengaluru Urban\n"
        "agmarknet,Uttar Pradesh,Khiri (Lakhimpur),Lakhimpur Kheri\n")
    return tmp_path


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "app.db"
    c = sqlite3.connect(path)
    c.executescript(API_CACHE_DDL)
    c.executescript("""
      CREATE TABLE regions (id INTEGER PRIMARY KEY, state TEXT, district TEXT, lat REAL, lon REAL);
      CREATE TABLE users (id INTEGER PRIMARY KEY, region_id INTEGER);
      INSERT INTO regions VALUES (1, 'Karnataka', 'Kolar', 13.1, 78.1),
                                 (2, 'Karnataka', 'Bengaluru Urban', 12.97, 77.59);
      INSERT INTO users VALUES (1, 1), (2, 2), (3, NULL);
    """)
    c.commit()
    c.close()
    return path


def svc(data_dir, db, **kw):
    return PriceService(data_dir, lambda: sqlite3.connect(db), request_gap_s=0, **kw)


def rec(state, district, p, d="2026-10-02"):
    return {"state": state, "district": district, "market": None, "modal_price": p,
            "arrival_date": d}


PAYLOAD = {"commodity": "Tomato", "source": price.SOURCE, "records": [
    rec(None, None, 1887.05),
    rec("Karnataka", None, 1421.81),
    rec("Keralam", None, 3000),
    rec("Karnataka", "Kolar", 1330.4),
    rec("Karnataka", "Bengaluru", 3500, "2026-10-01"),
    rec("Uttar Pradesh", "Khiri (Lakhimpur)", 1500),
]}


def store(db, key, payload, ttl=3600):
    c = sqlite3.connect(db)
    put_cached(c, key, payload, ttl)
    c.close()


def test_district_state_national_levels(data_dir, db):
    store(db, price_key("Tomato", TODAY), PAYLOAD)
    ps = svc(data_dir, db)
    got = ps.get_price("tomato", {"state": "Karnataka", "district": "Kolar"})
    assert got == {"price_per_quintal": 1330, "price_level": "district",
                   "price_date": "2026-10-02", "price_is_seed": False,
                   "price_source": price.SOURCE}
    got = ps.get_price("tomato", {"state": "Karnataka", "district": "Hassan"})
    assert (got["price_per_quintal"], got["price_level"]) == (1422, "state")
    got = ps.get_price("tomato", {"state": "Goa", "district": "North Goa"})
    assert (got["price_per_quintal"], got["price_level"]) == (1887, "national")
    got = ps.get_price("tomato", None)
    assert got["price_level"] == "national"


def test_alias_and_normalised_names(data_dir, db):
    store(db, price_key("Tomato", TODAY), PAYLOAD)
    ps = svc(data_dir, db)
    got = ps.get_price("Tomato", {"state": "  karnataka ", "district": "BENGALURU   URBAN"})
    assert (got["price_per_quintal"], got["price_level"], got["price_date"]) == (
        3500, "district", "2026-10-01")
    got = ps.get_price("tomato", {"state": "Uttar Pradesh", "district": "Lakhimpur Kheri"})
    assert (got["price_per_quintal"], got["price_level"]) == (1500, "district")
    # Agmarknet "Keralam" is matched to "Kerala" by the state alias table
    got = ps.get_price("tomato", {"state": "Kerala", "district": "Idukki"})
    assert (got["price_per_quintal"], got["price_level"]) == (3000, "state")


def test_median_of_records(data_dir, db):
    payload = {"source": "x", "records": [
        rec("Karnataka", "Kolar", 1000), rec("Karnataka", "Kolar", 3000),
        rec("Karnataka", "Kolar", 1500), rec("Bihar", "Patna", 100), rec("Bihar", "Gaya", 300)]}
    store(db, price_key("Tomato", TODAY), payload)
    ps = svc(data_dir, db)
    assert ps.get_price("tomato", {"state": "Karnataka", "district": "Kolar"})[
        "price_per_quintal"] == 1500
    # no state-level record: median of the state's district records
    got = ps.get_price("tomato", {"state": "Bihar", "district": "Gaya X"})
    assert (got["price_per_quintal"], got["price_level"]) == (200, "state")
    # no national record: median of all records
    got = ps.get_price("tomato", {"state": "Goa", "district": "North Goa"})
    assert (got["price_per_quintal"], got["price_level"]) == (1000, "national")


def test_price_last_then_seed(data_dir, db):
    ps = svc(data_dir, db)
    seed = ps.get_price("potato", {"state": "Karnataka", "district": "Kolar"})
    assert seed == {"price_per_quintal": 1224, "price_level": "national",
                    "price_date": "2026-09-25", "price_is_seed": True,
                    "price_source": "seed src"}
    old = {"source": price.SOURCE, "records": [rec(None, None, 900, "2026-09-30"),
                                               rec("Karnataka", "Kolar", 950, "2026-09-30")]}
    store(db, price_key("Potato", TODAY - timedelta(days=1)), old)  # yesterday's key: ignored
    store(db, last_key("Potato"), old, None)
    got = ps.get_price("potato", {"state": "Karnataka", "district": "Kolar"})
    assert (got["price_per_quintal"], got["price_level"], got["price_date"],
            got["price_is_seed"]) == (950, "district", "2026-09-30", False)
    # today's key wins over price_last
    store(db, price_key("Potato", TODAY), {"source": "x", "records": [rec(None, None, 1100)]})
    got = ps.get_price("potato", {"state": "Karnataka", "district": "Kolar"})
    assert (got["price_per_quintal"], got["price_level"]) == (1100, "national")


def test_unknown_crop_and_broken_db(data_dir, tmp_path):
    def broken():
        raise sqlite3.OperationalError("db gone")
    ps = PriceService(data_dir, broken, request_gap_s=0)
    assert ps.get_price("rice", None) is None
    got = ps.get_price("maize", {"state": "Karnataka", "district": "Kolar"})
    assert got["price_is_seed"] and got["price_per_quintal"] == 2307
    # no seed file either
    empty = tmp_path / "empty"
    empty.mkdir()
    assert PriceService(empty, broken).get_price("maize", None) is None


# ---------------------------------------------------------------- fetch with mocked HTTP

FILTERS = {"status": True, "data": {
    "state_data": [{"state_id": 100006, "state_name": "All States/UTs"},
                   {"state_id": 16, "state_name": "Karnataka"}],
    "district_data": [{"id": 100007, "state_id": None, "district_name": "All Districts"},
                      {"id": 258, "state_id": 16, "district_name": "Kolar"},
                      {"id": 243, "state_id": 16, "district_name": "Bengaluru"}],
}}


def marketwise(as_on, one=None, two=None):
    return {"status": "success", "data": {
        "columns": [{"key": "price_group", "columns": [
            {"key": "as_on_price", "title": "02 Oct, 2026"},
            {"key": "one_day_ago_price", "title": "01 Oct, 2026"},
            {"key": "two_day_ago_price", "title": "30 Sep, 2026"}]}],
        "records": [{"as_on_price": as_on, "one_day_ago_price": one, "two_day_ago_price": two,
                     "reported_date": "02-10-2026"}]}}


def fake_http(calls, national_ok=True):
    def fn(method, url, **kw):
        calls.append((method, url, kw.get("json_body"), kw.get("headers")))
        if "dashboard-filters" in url:
            return FILTERS
        body = kw["json_body"]
        if body["dashboard"] == "statewise_price_arrival_sp":
            assert body["from_date"] == body["to_date"] == "2026-10-02"
            return {"status": "success", "data": {"records": [
                {"state_name": "Karnataka", "as_on": "1421.81"},
                {"state_name": "Bihar", "as_on": None}]}}
        if "district" in body:
            if body["district"] == [258]:
                return marketwise("1330.40")
            return marketwise(None, None, "1800.00")  # Bengaluru: only 2 days ago
        return marketwise("1887.05") if national_ok else None
    return fn


def test_refresh_all_stores_today_and_last(data_dir, db, monkeypatch):
    calls = []
    monkeypatch.setattr(price, "http_json", fake_http(calls))
    ps = svc(data_dir, db)
    summary = ps.refresh_all(today=TODAY)
    assert summary == {"Tomato": 4, "Potato": 4, "Maize": 4}
    # users' regions (Kolar; Bengaluru Urban via reverse alias) fetched at district level
    district_calls = [b for _, _, b, _ in calls if b and "district" in b]
    assert sorted(b["district"][0] for b in district_calls) == [243, 243, 243, 258, 258, 258]
    assert all("Mozilla" in h["User-Agent"] for _, _, _, h in calls)
    c = sqlite3.connect(db)
    keys = {r[0] for r in c.execute("SELECT key FROM api_cache")}
    c.close()
    for com in ("Tomato", "Potato", "Maize"):
        assert price_key(com, TODAY) in keys and last_key(com) in keys
    got = ps.get_price("tomato", {"state": "Karnataka", "district": "Bengaluru Urban"})
    assert (got["price_per_quintal"], got["price_level"], got["price_date"]) == (
        1800, "district", "2026-09-30")
    got = ps.get_price("tomato", {"state": "Karnataka", "district": "Mandya"})
    assert (got["price_per_quintal"], got["price_level"]) == (1422, "state")


def test_refresh_failure_keeps_previous_data(data_dir, db, monkeypatch):
    store(db, last_key("Tomato"), {"source": "x", "records": [rec(None, None, 1700)]}, None)
    calls = []
    monkeypatch.setattr(price, "http_json", fake_http(calls, national_ok=False))
    ps = svc(data_dir, db)
    assert ps.refresh_all(today=TODAY) == {"Tomato": None, "Potato": None, "Maize": None}
    assert ps.get_price("tomato", None)["price_per_quintal"] == 1700
    assert ps.get_price("potato", None)["price_is_seed"] is True


def test_agmarknet_error_status_is_failure(data_dir, db, monkeypatch):
    monkeypatch.setattr(price, "http_json",
                        lambda *a, **k: {"status": False, "message": "No data available."})
    ps = svc(data_dir, db)
    assert ps.fetch_filters() is None
    assert ps.refresh_all(today=TODAY)["Tomato"] is None


def test_latest_marketwise_price_and_ttl():
    assert price.latest_marketwise_price(marketwise("10.5")) == (10.5, "2026-10-02")
    assert price.latest_marketwise_price(marketwise(None, "11")) == (11.0, "2026-10-01")
    assert price.latest_marketwise_price(marketwise(None, None, None)) is None
    assert price.latest_marketwise_price({}) is None
    assert price.latest_marketwise_price(None) is None
    from datetime import datetime
    now = datetime(2026, 10, 4, 23, 0, 0).astimezone()
    assert price.seconds_until_local_midnight(now) == 59 * 60 + 59


def test_background_thread_start_stop(data_dir, db, monkeypatch):
    calls = []
    monkeypatch.setattr(price, "http_json", fake_http(calls))
    ps = svc(data_dir, db, refresh_s=3600)
    ps.start()
    import time
    for _ in range(100):
        if ps.last_refresh:
            break
        time.sleep(0.02)
    ps.stop()
    assert ps.last_refresh and ps.last_refresh["records"]["Tomato"] == 4
    assert ps._thread is None
