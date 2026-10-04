"""api_cache helper, the shared HTTP call, and the network-off check for every external service
(doc 06 phase 4 gate: weather, price and soil failures return nulls, never raise)."""
import sqlite3
import time
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.services import cache, price, soil, weather
from app.services.cache import API_CACHE_DDL, get_cached, http_json, put_cached


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def boom(*a, **k):
        raise httpx.ConnectError("network disabled in tests")
    monkeypatch.setattr(httpx, "request", boom)


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:", check_same_thread=False)
    c.executescript(API_CACHE_DDL)
    yield c
    c.close()


def test_put_get_roundtrip(conn):
    put_cached(conn, "k", {"a": 1, "b": [1, 2]}, 60)
    assert get_cached(conn, "k") == {"a": 1, "b": [1, 2]}
    assert get_cached(conn, "missing") is None


def test_overwrite(conn):
    put_cached(conn, "k", {"v": 1}, 60)
    put_cached(conn, "k", {"v": 2}, 60)
    assert get_cached(conn, "k") == {"v": 2}
    assert conn.execute("SELECT COUNT(*) FROM api_cache").fetchone()[0] == 1


def test_ttl_expiry(conn, monkeypatch):
    t0 = datetime(2026, 10, 4, 6, 0, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(cache, "utcnow", lambda: t0)
    put_cached(conn, "weather:12.97:77.59:2026-10-04", {"x": 1}, 3 * 3600)
    monkeypatch.setattr(cache, "utcnow", lambda: t0 + timedelta(hours=2, minutes=59))
    assert get_cached(conn, "weather:12.97:77.59:2026-10-04") == {"x": 1}
    monkeypatch.setattr(cache, "utcnow", lambda: t0 + timedelta(hours=3, seconds=1))
    assert get_cached(conn, "weather:12.97:77.59:2026-10-04") is None


def test_never_expires(conn, monkeypatch):
    put_cached(conn, "price_last:Tomato", {"x": 1}, None)
    row = conn.execute("SELECT expires_at FROM api_cache").fetchone()
    assert row[0] == cache.NEVER_EXPIRES
    monkeypatch.setattr(cache, "utcnow",
                        lambda: datetime(2100, 1, 1, tzinfo=timezone.utc))
    assert get_cached(conn, "price_last:Tomato") == {"x": 1}


def test_timestamps_iso_utc(conn):
    put_cached(conn, "k", {}, 10)
    fetched, expires = conn.execute("SELECT fetched_at, expires_at FROM api_cache").fetchone()
    for ts in (fetched, expires):
        datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")


def test_does_not_commit_callers_transaction(conn):
    conn.execute("CREATE TABLE t (x INTEGER)")
    conn.commit()
    conn.execute("INSERT INTO t VALUES (1)")  # opens a transaction
    put_cached(conn, "k", {"v": 1}, 60)
    conn.rollback()
    assert conn.execute("SELECT COUNT(*) FROM t").fetchone()[0] == 0


def test_no_table_or_no_conn_never_raises():
    c = sqlite3.connect(":memory:")
    assert get_cached(c, "k") is None
    put_cached(c, "k", {"v": 1}, 60)  # logs, does not raise
    assert get_cached(None, "k") is None
    put_cached(None, "k", {}, 1)


def test_corrupt_value_is_a_miss(conn):
    conn.execute("INSERT INTO api_cache VALUES ('k', 'not json', '2026-01-01T00:00:00Z', "
                 "'9999-12-31T23:59:59Z')")
    assert get_cached(conn, "k") is None


def test_http_json_failures_return_none(monkeypatch):
    assert http_json("GET", "https://example.invalid/") is None  # network off

    def slow(*a, **k):
        time.sleep(1.0)
        raise httpx.ReadTimeout("slow")
    monkeypatch.setattr(httpx, "request", slow)
    t = time.monotonic()
    assert http_json("GET", "https://example.invalid/", timeout=0.2) is None
    assert time.monotonic() - t < 0.8  # hard total budget

    class Bad:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): raise ValueError("bad json")
    monkeypatch.setattr(httpx, "request", lambda *a, **k: Bad())
    assert http_json("GET", "https://example.invalid/") is None

    class Err:
        def raise_for_status(self):
            raise httpx.HTTPStatusError("503", request=None, response=None)
    monkeypatch.setattr(httpx, "request", lambda *a, **k: Err())
    assert http_json("GET", "https://example.invalid/") is None


def test_network_off_every_service(conn, tmp_path):
    """Network forced off: weather and soil return None, prices fall back to the seed, nothing
    raises (doc 06 phase 4 exit gate)."""
    assert weather.get_weather_risk(12.97, 77.59, "late_blight", conn=conn) is None
    assert weather.get_weather_risk(12.97, 77.59, "humid_wet", conn=None) is None
    assert soil.get_soil(12.97, 77.59, conn=conn) is None

    (tmp_path / "prices_seed.csv").write_text(
        "commodity,modal_price_per_quintal,level,arrival_date,source\n"
        "Tomato,1824,national,2026-09-25,seed\nPotato,1224,national,2026-09-25,seed\n"
        "Maize,2307,national,2026-09-25,seed\n")
    db = tmp_path / "app.db"
    c = sqlite3.connect(db)
    c.executescript(API_CACHE_DDL)
    c.close()
    ps = price.PriceService(tmp_path, lambda: sqlite3.connect(db), request_gap_s=0)
    summary = ps.refresh_all()
    assert all(v is None for v in summary.values())
    region = {"state": "Karnataka", "district": "Kolar"}
    for crop, p in (("tomato", 1824), ("potato", 1224), ("maize", 2307)):
        got = ps.get_price(crop, region)
        assert got["price_per_quintal"] == p and got["price_is_seed"] is True
        assert got["price_level"] == "national"
    ps.start()
    ps.stop()
