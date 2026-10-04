"""POST /diagnoses for all 6 statuses (fake pipeline), validation, region resolution, degraded dependencies,
list/detail/refer and /files (TDD 7.4, 7.5, 03 Data Model 9)."""
import json
import time

import pytest

from app import db
from conftest import FIXTURES, FakePrice

EXPECTED = {k: v for k, v in json.loads((FIXTURES / "expected.json").read_text()).items() if "skipped" not in v}


@pytest.mark.parametrize("fixture", sorted(EXPECTED))
def test_post_each_fixture(client, api, fixture):
    exp = EXPECTED[fixture]
    r = api.diagnose(api.farmer(), fixture)
    assert r.status_code == 201, r.text
    d = r.json()
    assert (d["status"], d["reason"]) == (exp["status"], exp["reason"])
    assert (d["top"][0]["class_id"] if d["top"] else None) == exp["top1"]
    assert d["severity_note"] == exp["severity_note"]
    if exp["severity_pct"] is not None:
        assert d["severity"]["pct"] == exp["severity_pct"]
    assert d["image_url"] == f"/files/{d['id']}.jpg" and d["thumb_url"] == f"/files/{d['id']}_thumb.jpg"
    assert d["referred"] is (exp["status"] == "unknown")                       # unknown auto-referred
    assert d["model_version"] == "fake" and d["seeded"] is False and d["review"] is None
    ok = d["status"] == "ok"
    assert (d["advice"] is not None) is ok and (d["evidence"] is not None) is ok
    assert (d["cam_url"] is not None) is (d["status"] in ("ok", "uncertain", "unknown"))
    if d["status"] in ("not_plant", "bad_quality"):
        assert d["top"] == [] and d["impact"] is None and d["weather"] is None
    assert set(d["scores"]) == {"blur", "brightness", "foreground_frac", "plant_prob", "ood_score", "ood_threshold"}


def test_error_status_for_undecodable_image(client, api):
    h = api.farmer()
    r = api.diagnose(h, content=b"\xff\xd8 not really a jpeg")
    assert r.status_code == 201
    d = r.json()
    assert (d["status"], d["reason"], d["top"], d["severity"], d["cam_url"]) == ("error", "internal", [], None, None)
    assert d["scores"]["blur"] is None
    assert client.get(d["thumb_url"], headers=h).status_code == 200            # placeholder thumbnail


def test_ok_result_details(client, api, external):
    h = api.farmer()
    d = api.diagnose(h, "potato_leaf_ok", crop="potato", lat=13.2, lon=76.2).json()
    assert d["region"]["district"] == "Hassan"                                  # nearest to GPS
    assert d["severity"] == {"pct": 15, "band": "moderate", "lesion_url": f"/files/{d['id']}_lesion.jpg"}
    assert d["top"][0] == {"class_id": "potato_leaf_late_blight", "name": "Late blight", "prob": 0.91}
    assert d["evidence"] == "strong" and d["advice"]["class_id"] == "potato_leaf_late_blight"
    # impact: cap 75 -> slope 1.5; 15 % -> 22.5 %; Hassan district 18,450 kg/ha; per hectare; ₹1,824/q
    im = d["impact"]
    assert (im["loss_pct"], im["kg_lost_untreated"], im["rupees_untreated"]) == (22.5, 4151, 75719)
    assert im["per_hectare"] is True and im["baseline_level"] == "district" and im["price_level"] == "national"
    assert d["weather"]["location_basis"] == "gps" and d["weather"]["rule"] == "late_blight"
    assert external["weather"] == [(13.2, 76.2, "late_blight")]
    assert (d["lat"], d["lon"]) == (13.2, 76.2)


def test_impact_rules(client, api):
    h = api.farmer()
    assert api.diagnose(h, "tomato_leaf_healthy").json()["impact"] is None     # healthy
    assert api.diagnose(h, "maize_leaf_ok").json()["impact"] is None           # severity not measured
    assert api.diagnose(h, "uncertain").json()["impact"] is None
    pid = client.post("/plots", headers=h, json={"name": "P", "crop": "potato", "state": "Karnataka",
                                                 "district": "Hassan", "area_ha": 2.0}).json()["id"]
    im = api.diagnose(h, "potato_leaf_ok", plot_id=pid).json()["impact"]
    assert im["per_hectare"] is False and im["area_ha"] == 2.0 and im["kg_lost_untreated"] == 8303


def test_weather_location_basis(client, api, external):
    h = api.farmer()
    pid = client.post("/plots", headers=h, json={"name": "P", "crop": "tomato", "state": "Punjab",
                                                 "district": "Jalandhar", "area_ha": 1, "lat": 31.3,
                                                 "lon": 75.5}).json()["id"]
    assert api.diagnose(h, plot_id=pid).json()["weather"]["location_basis"] == "plot"
    d = api.diagnose(h, state="Maharashtra", district="Pune").json()
    assert d["weather"]["location_basis"] == "district" and external["weather"][-1][:2] == (18.5204, 73.8567)
    assert api.diagnose(h, "maize_leaf_pest").json()["weather"] is None        # weather_rule none


@pytest.mark.parametrize("failure", ["raise", "none", "timeout", "garbage"])
def test_external_failures_give_nulls(client, api, external, failure):
    def weather(lat, lon, rule, *, conn=None, timeout=3.0):
        if failure == "raise":
            raise OSError("network is unreachable")
        if failure == "timeout":
            time.sleep(3)
        return None if failure != "garbage" else "not a dict"

    class DownPrice(FakePrice):
        def get_price(self, crop, region):
            raise OSError("cache unreadable")

    external["patch"]("weather", "get_weather_risk", weather)
    client.app.state.ctx.price = DownPrice()
    t0 = time.perf_counter()
    r = api.diagnose(api.farmer(), "potato_leaf_ok", crop="potato")
    assert r.status_code == 201
    d = r.json()
    assert d["status"] == "ok" and d["weather"] is None
    assert d["impact"]["kg_lost_untreated"] == 4151 and d["impact"]["rupees_untreated"] is None
    assert time.perf_counter() - t0 < 2.5


def test_missing_price_gives_kg_only(client, api):
    FakePrice.value, saved = None, FakePrice.value
    try:
        im = api.diagnose(api.farmer(), "potato_leaf_ok", crop="potato").json()["impact"]
    finally:
        FakePrice.value = saved
    assert im["price_per_quintal"] is None and im["rupees_untreated"] is None and im["kg_lost_untreated"] == 4151


def test_validation(client, api):
    h = api.farmer()
    img = (FIXTURES / "tomato_leaf_ok.jpg").read_bytes()
    cases = [
        ({"crop": "rice"}, "crop"), ({"organ": "fruit"}, "organ"), ({"organ": "tuber", "crop": "tomato"}, "organ"),
        ({"lang": "fr"}, "lang"), ({"lang": None}, "lang"), ({"crop": None}, "crop"),
        ({"lat": "13.0"}, "lon"), ({"lat": "45", "lon": "76"}, "lat"), ({"lat": "x", "lon": "76"}, "lat"),
        ({"state": "Karnataka"}, "district"), ({"state": "Karnataka", "district": "Atlantis"}, "district"),
        ({"plot_id": "abc"}, "plot_id"), ({"plot_id": "999"}, "plot_id"),
    ]
    for form, field in cases:
        r = api.diagnose(h, **form)
        assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_input", form
        assert field in r.json()["error"]["message"], (form, r.json())
    r = api.diagnose(h, organ="tuber", crop="potato")
    assert r.status_code == 400 and r.json()["error"]["code"] == "organ_disabled"
    r = api.diagnose(h, ctype="image/gif")
    assert r.status_code == 400 and "image" in r.json()["error"]["message"]
    r = client.post("/diagnoses", headers=h, data={"crop": "tomato", "organ": "leaf", "lang": "en"})
    assert r.status_code == 400 and "image" in r.json()["error"]["message"]
    r = api.diagnose(h, content=img + b"\0" * (8 * 1024 * 1024))
    assert r.status_code == 413 and r.json()["error"]["code"] == "image_too_large"
    pid = client.post("/plots", headers=h, json={"name": "P", "crop": "potato", "state": "Karnataka",
                                                 "district": "Hassan", "area_ha": 1}).json()["id"]
    r = api.diagnose(h, plot_id=pid)                                            # tomato photo, potato plot
    assert r.status_code == 400 and "plot_id" in r.json()["error"]["message"]
    r = api.diagnose(api.farmer(), "potato_leaf_ok", crop="potato", plot_id=pid)  # someone else's plot
    assert r.status_code == 400 and "plot_id" in r.json()["error"]["message"]
    assert api.diagnose(api.officer()).status_code == 403
    assert api.diagnose({}).status_code == 401


def test_png_upload_stored_as_jpeg(client, api, settings):
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.open(FIXTURES / "tomato_leaf_ok.jpg").save(buf, "PNG")
    d = api.diagnose(api.farmer(), content=buf.getvalue(), ctype="image/png").json()
    assert (settings.uploads_dir / f"{d['id']}.jpg").read_bytes()[:2] == b"\xff\xd8"


def test_region_resolution_order(client, api, settings):
    h = api.farmer(state="Punjab", district="Jalandhar")
    pid = client.post("/plots", headers=h, json={"name": "P", "crop": "tomato", "state": "Karnataka",
                                                 "district": "Kolar", "area_ha": 1}).json()["id"]
    reg = lambda **f: api.diagnose(h, **f).json()["region"]["district"]       # noqa: E731
    assert reg(plot_id=pid, state="Maharashtra", district="Pune", lat=27.2, lon=78.0) == "Kolar"
    assert reg(state="Maharashtra", district="Pune", lat=27.2, lon=78.0) == "Pune"
    assert reg(lat=27.2, lon=78.0) == "Agra"
    assert reg() == "Jalandhar"
    conn = db.connect(settings.db_path)
    with conn:
        conn.execute("UPDATE users SET region_id = NULL")
    conn.close()
    r = api.diagnose(h)
    assert r.status_code == 400 and r.json()["error"]["code"] == "region_required"


def test_pipeline_exception_is_error_not_500(client, api):
    class Boom:
        model_version = "boom"

        def run(self, *a):
            from app.pipeline.model import PipelineResult
            return PipelineResult(status="error", reason="internal", model_version="boom")

    client.app.state.ctx.pipeline = Boom()
    d = api.diagnose(api.farmer()).json()
    assert d["status"] == "error" and d["model_version"] == "boom"


def test_files_are_written(client, api, settings):
    d = api.diagnose(api.farmer(), "tomato_leaf_ok").json()
    for name in (f"{d['id']}.jpg",):
        assert (settings.uploads_dir / name).exists()
    for suffix in ("_thumb", "_lesion", "_cam"):
        assert (settings.derived_dir / f"{d['id']}{suffix}.jpg").exists()
    from PIL import Image
    assert max(Image.open(settings.derived_dir / f"{d['id']}_thumb.jpg").size) == 256


# ---------- list, detail, refer ----------

def test_list_filters_sort_and_paging(client, api):
    a, b, o = api.farmer(), api.farmer(state="Punjab", district="Jalandhar"), api.officer()
    for fx in ("tomato_leaf_ok", "uncertain", "unknown", "blurry"):
        api.diagnose(a, fx)
    api.diagnose(b, "potato_leaf_ok", crop="potato")
    assert client.get("/diagnoses", headers=a).json()["total"] == 4           # farmer: own only
    page = client.get("/diagnoses", headers=o).json()
    assert page["total"] == 5 and page["page"] == 1 and page["page_size"] == 25
    item = next(i for i in page["items"] if i["status"] == "unknown")
    assert set(item) == {"id", "created_at", "crop", "organ", "region", "status", "top1", "band", "severity_pct",
                         "thumb_url", "referred", "reviewed", "farmer", "seeded"}
    assert item["referred"] is True and item["reviewed"] is False and item["farmer"].startswith("Farmer")
    q = lambda **p: client.get("/diagnoses", headers=o, params=p).json()     # noqa: E731
    assert q(crop="potato")["total"] == 1 and q(status="unknown")["total"] == 1
    assert q(state="punjab")["total"] == 1 and q(district="Hassan")["total"] == 4
    assert q(class_id="tomato_leaf_late_blight")["total"] == 2                 # ok + unknown top-1
    assert q(referred="true")["total"] == 1 and q(reviewed="false")["total"] == 5
    today = time.strftime("%Y-%m-%d")
    assert q(**{"from": today, "to": today})["total"] == 5 and q(**{"from": "2020-01-01", "to": "2020-01-02"})[
        "total"] == 0
    assert q(sort="severity_desc")["items"][0]["severity_pct"] == 15
    p2 = q(page=2, page_size=2)
    assert len(p2["items"]) == 2 and p2["page"] == 2
    asc = [i["created_at"] for i in q(sort="created_asc")["items"]]
    assert asc == sorted(asc)
    for bad in ({"page": 0}, {"page_size": 101}, {"sort": "x"}, {"status": "x"}, {"crop": "x"}, {"organ": "x"},
                {"class_id": "x"}, {"from": "2026-13-01"}, {"referred": "maybe"},
                {"from": "2026-10-05", "to": "2026-10-01"}):
        r = client.get("/diagnoses", headers=o, params=bad)
        assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_input", bad


def test_detail_permissions_and_lang(client, api):
    a, b, o = api.farmer(language="kn"), api.farmer(), api.officer()
    d = api.diagnose(a, "tomato_leaf_ok").json()
    assert client.get(f"/diagnoses/{d['id']}", headers=a).json()["advice"]["summary"].endswith("(en)")  # created en
    assert client.get(f"/diagnoses/{d['id']}?lang=hi", headers=a).json()["advice"]["summary"].endswith("(hi)")
    assert client.get(f"/diagnoses/{d['id']}", headers=o).status_code == 200
    assert client.get(f"/diagnoses/{d['id']}", headers=b).json()["error"]["code"] == "forbidden"
    assert client.get("/diagnoses/nope", headers=o).json()["error"]["code"] == "not_found"
    assert client.get(f"/diagnoses/{d['id']}?lang=xx", headers=o).status_code == 400
    stored = client.get(f"/diagnoses/{d['id']}", headers=a).json()
    assert {k: stored[k] for k in ("top", "severity", "impact", "weather", "scores")} == \
        {k: d[k] for k in ("top", "severity", "impact", "weather", "scores")}     # stored, not recomputed


def test_refer(client, api):
    a, b, o = api.farmer(), api.farmer(), api.officer()
    ok = api.diagnose(a, "tomato_leaf_ok").json()
    assert ok["referred"] is False
    r = client.post(f"/diagnoses/{ok['id']}/refer", headers=a)
    assert r.status_code == 200 and r.json()["referred"] is True
    assert client.post(f"/diagnoses/{ok['id']}/refer", headers=a).json()["referred"] is True   # idempotent
    assert client.post(f"/diagnoses/{ok['id']}/refer", headers=b).status_code == 403
    assert client.post(f"/diagnoses/{ok['id']}/refer", headers=o).status_code == 403
    assert client.post("/diagnoses/nope/refer", headers=a).status_code == 404
    blurry = api.diagnose(a, "blurry").json()
    r = client.post(f"/diagnoses/{blurry['id']}/refer", headers=a)
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_input"


def test_files_access(client, api):
    a, b, o = api.farmer(), api.farmer(), api.officer()
    d = api.diagnose(a, "tomato_leaf_ok").json()
    for url in (d["image_url"], d["thumb_url"], d["cam_url"], d["severity"]["lesion_url"]):
        r = client.get(url, headers=a)
        assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and r.content[:2] == b"\xff\xd8"
    token = o["Authorization"].split()[1]
    assert client.get(f"{d['thumb_url']}?t={token}").status_code == 200        # portal query token
    assert client.get(d["thumb_url"], headers=o).status_code == 200
    assert client.get(d["thumb_url"], headers=b).json()["error"]["code"] == "forbidden"
    assert client.get(d["thumb_url"]).status_code == 401
    assert client.get(f"{d['thumb_url']}?t=wrong").status_code == 401
    assert client.get("/files/../app.db", headers=o).status_code == 404
    assert client.get("/files/00000000-0000-0000-0000-000000000000.jpg", headers=o).status_code == 404
    blurry = api.diagnose(a, "blurry").json()
    assert client.get(f"/files/{blurry['id']}_cam.jpg", headers=a).status_code == 404   # not produced
