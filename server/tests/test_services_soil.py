"""SoilGrids (TDD §9.5): conversions, missing data and failures -> None."""
import httpx
import pytest

from app.services import soil


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def boom(*a, **k):
        raise httpx.ConnectError("network disabled in tests")
    monkeypatch.setattr(httpx, "request", boom)


def response(**means):
    vals = {"phh2o": 64, "soc": 276, "nitrogen": 208, "clay": 246, "sand": 536}
    vals.update(means)
    return {"type": "Feature", "properties": {"layers": [
        {"name": n, "depths": [{"label": "0-5cm", "values": {"mean": v}}]}
        for n, v in vals.items()]}}


def test_parse_conversions():
    out = soil.parse(response())
    assert out == {"ph": 6.4, "soc_g_kg": 27.6, "n_g_kg": 2.08, "clay_pct": 24.6,
                   "sand_pct": 53.6, "depth": "0-5cm", "source": "ISRIC SoilGrids v2.0"}


def test_parse_missing_value_is_none():
    assert soil.parse(response(soc=None)) is None
    assert soil.parse({}) is None
    assert soil.parse({"properties": {"layers": []}}) is None


def test_get_soil_ok(monkeypatch):
    seen = {}

    def fake(method, url, **kw):
        seen.update(url=url, params=kw["params"], timeout=kw["timeout"])
        return response()
    monkeypatch.setattr(soil, "http_json", fake)
    out = soil.get_soil(13.136, 78.129, conn=None)
    assert out["ph"] == 6.4
    assert seen["url"].startswith("https://rest.isric.org/soilgrids/v2.0/properties/query")
    assert ("property", "nitrogen") in seen["params"] and ("depth", "0-5cm") in seen["params"]
    assert seen["timeout"] == 3.0


@pytest.mark.parametrize("resp", [None, [], {"detail": "error"}, "x"])
def test_get_soil_failure_none(monkeypatch, resp):
    monkeypatch.setattr(soil, "http_json", lambda *a, **k: resp)
    assert soil.get_soil(13.1, 78.1) is None


def test_network_off_and_bad_input():
    assert soil.get_soil(13.1, 78.1) is None
    assert soil.get_soil("x", 78.1) is None
    assert soil.get_soil(95, 78.1) is None
