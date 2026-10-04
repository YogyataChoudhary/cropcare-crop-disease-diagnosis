"""The API on the real KB, regions, yield baselines and price service (agents B and C), fake pipeline, network
patched out. Skipped until those modules exist."""
import importlib.util

import pytest
from fastapi.testclient import TestClient

from conftest import SERVER, Api

pytestmark = pytest.mark.skipif(
    any(importlib.util.find_spec(f"app.services.{m}") is None for m in ("kb", "regions", "price", "weather", "soil"))
    or not (SERVER / "data" / "regions.csv").exists(), reason="agent B/C services not present yet")


@pytest.fixture
def real_client(settings, external):
    from app.main import Hooks, create_app
    settings.static_data_dir = SERVER / "data"
    settings.start_price_thread = False
    with TestClient(create_app(settings, Hooks())) as c:
        yield c


def test_real_services(real_client):
    c, api = real_client, Api(real_client)
    states = c.get("/regions/states").json()
    assert states
    r0 = c.get("/regions", params={"state": states[0]}).json()[0]
    h = api.farmer(state=r0["state"], district=r0["district"])
    d = api.diagnose(h, "potato_leaf_ok").json()
    assert d["status"] == "ok" and d["advice"]["class_id"] == "potato_leaf_late_blight"
    assert d["advice"]["cultural"] and d["advice"]["cultural"][0]["source"]["url"]
    im = d["impact"]
    assert im is not None and im["price_per_quintal"] and im["baseline_kg_ha"] > 0
    assert im["loss_source"] and im["control_efficacy"] == 0.6
    o = api.officer()
    k = c.get("/kb/potato_leaf_early_blight?lang=hi", headers=o).json()
    assert k["loss"]["slope"] == 0.26 and k["weather_rule"] == "humid_wet"
    assert c.get("/kb/tomato_leaf_healthy", headers=h).json()["chemical_policy"] == "none"
    n = c.get("/regions/nearest", params={"lat": r0["lat"], "lon": r0["lon"]}).json()
    assert (n["state"], n["district"]) == (r0["state"], r0["district"])
