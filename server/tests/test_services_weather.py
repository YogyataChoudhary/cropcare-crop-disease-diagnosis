"""Weather risk (TDD §9.1): day counts per rule, levels, caching, failure -> None."""
import sqlite3
from datetime import date

import httpx
import pytest

from app.services import weather
from app.services.cache import API_CACHE_DDL, get_cached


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


def daily(tmax, tmin, rh, precip):
    return {"time": ["2026-10-04", "2026-10-05", "2026-10-06"][: len(tmax)],
            "temperature_2m_max": tmax, "temperature_2m_min": tmin,
            "relative_humidity_2m_mean": rh, "precipitation_sum": precip}


@pytest.mark.parametrize("tmax,tmin,rh,precip,expected", [
    (20, 10, 80, 0, True),     # mean 15, RH exactly 80
    (20, 10, 79.9, 0, False),  # RH just below
    (14, 6, 90, 0, True),      # mean exactly 10
    (12, 6, 90, 0, False),     # mean 9
    (30, 20, 90, 0, True),     # mean exactly 25
    (31, 20, 90, 0, False),    # mean 25.5
    (31, 20, 90, 50, False),   # rain does not matter for late blight
])
def test_late_blight_day(tmax, tmin, rh, precip, expected):
    assert weather.day_counts("late_blight", tmax, tmin, rh, precip) is expected


@pytest.mark.parametrize("rh,precip,expected", [
    (80, 0, True), (79, 0, False), (50, 2.0, True), (50, 1.9, False), (95, 10, True),
])
def test_humid_wet_day(rh, precip, expected):
    assert weather.day_counts("humid_wet", 35, 25, rh, precip) is expected


def test_levels():
    assert [weather.level_for(n) for n in range(4)] == ["low", "medium", "high", "high"]


@pytest.mark.parametrize("rule,d,n_counts,level", [
    ("late_blight", daily([20, 20, 20], [12, 12, 12], [70, 70, 70], [0, 0, 0]), 0, "low"),
    ("late_blight", daily([20, 20, 20], [12, 12, 12], [85, 70, 70], [0, 0, 0]), 1, "medium"),
    ("late_blight", daily([20, 20, 32], [12, 12, 24], [85, 85, 85], [0, 0, 0]), 2, "high"),
    ("late_blight", daily([20, 20, 20], [12, 12, 12], [85, 85, 85], [0, 0, 0]), 3, "high"),
    ("humid_wet", daily([30, 30, 30], [20, 20, 20], [60, 60, 60], [0, 0, 0]), 0, "low"),
    ("humid_wet", daily([30, 30, 30], [20, 20, 20], [60, 60, 60], [0, 5, 0]), 1, "medium"),
    ("humid_wet", daily([30, 30, 30], [20, 20, 20], [85, 60, 60], [0, 5, 0]), 2, "high"),
])
def test_evaluate_counts(rule, d, n_counts, level):
    out = weather.evaluate(d, rule, "plot")
    assert sum(x["counts"] for x in out["days"]) == n_counts
    assert out["level"] == level
    assert out["rule"] == rule and out["source"] == "Open-Meteo"
    assert out["location_basis"] == "plot"
    assert set(out["days"][0]) == {"date", "t_max", "t_min", "rh_mean", "precip_mm", "counts"}


def test_evaluate_skips_missing_values_and_bad_rule():
    d = daily([20, None, 20], [12, 12, 12], [85, 85, 85], [0, 0, 0])
    out = weather.evaluate(d, "late_blight")
    assert len(out["days"]) == 2 and out["level"] == "high"
    assert weather.evaluate(daily([None], [None], [None], [None]), "late_blight") is None
    assert weather.evaluate(d, "none") is None


def test_get_weather_risk_fetches_and_caches(conn, monkeypatch):
    calls = []

    def fake(method, url, **kw):
        calls.append(kw["params"])
        return {"daily": daily([20, 20, 20], [12, 12, 12], [85, 70, 70], [0, 0, 0])}
    monkeypatch.setattr(weather, "http_json", fake)
    out = weather.get_weather_risk(12.9716, 77.5946, "late_blight", conn=conn)
    assert out["level"] == "medium" and out["location_basis"] == "gps"
    assert calls[0]["latitude"] == "12.97" and calls[0]["longitude"] == "77.59"
    key = f"weather:12.97:77.59:{date.today().isoformat()}"
    assert get_cached(conn, key) is not None
    # same cell, second call is served from the cache and can use another rule
    out2 = weather.get_weather_risk(12.9701, 77.5899, "humid_wet", conn=conn, location_basis="district")
    assert len(calls) == 1
    assert out2["rule"] == "humid_wet" and out2["location_basis"] == "district"


def test_rule_none_or_bad_coords_does_not_call(monkeypatch):
    monkeypatch.setattr(weather, "http_json", lambda *a, **k: pytest.fail("should not call"))
    assert weather.get_weather_risk(12.97, 77.59, "none") is None
    assert weather.get_weather_risk(12.97, 77.59, None) is None
    assert weather.get_weather_risk(float("nan"), 77.59, "late_blight") is None
    assert weather.get_weather_risk(123.0, 77.59, "late_blight") is None


@pytest.mark.parametrize("resp", [None, {}, {"daily": "x"}, {"daily": {}}, ["bad"]])
def test_failure_returns_none(conn, monkeypatch, resp):
    monkeypatch.setattr(weather, "http_json", lambda *a, **k: resp)
    assert weather.get_weather_risk(12.97, 77.59, "late_blight", conn=conn) is None


def test_timeout_and_network_off_return_none(conn, monkeypatch):
    assert weather.get_weather_risk(12.97, 77.59, "late_blight", conn=conn) is None  # network off

    def slow(*a, **k):
        import time
        time.sleep(1.0)
    monkeypatch.setattr(httpx, "request", slow)
    import time
    t = time.monotonic()
    assert weather.get_weather_risk(12.97, 77.59, "late_blight", conn=conn, timeout=0.2) is None
    assert time.monotonic() - t < 0.8


def test_unexpected_exception_returns_none(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("bug")
    monkeypatch.setattr(weather, "fetch_daily", boom)
    assert weather.get_weather_risk(12.97, 77.59, "late_blight") is None
