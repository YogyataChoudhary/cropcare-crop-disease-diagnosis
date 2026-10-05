"""/stats/overview, /stats/map, /stats/trends (03 Data Model 9.3) and /model/report."""
from datetime import date, timedelta

import pytest

from app import db
from app.routes.portal import dominant_class, week_start


def _set_time(settings, did, iso):
    conn = db.connect(settings.db_path)
    with conn:
        conn.execute("UPDATE diagnoses SET created_at = ? WHERE id = ?", (iso, did))
    conn.close()


@pytest.fixture
def data(client, api, settings):
    """Hassan farmer: ok late blight x2 (mild 1 %), unknown, blurry, uncertain; Jalandhar farmer: ok potato late
    blight (moderate 15 %), not_plant. Times spread over two weeks."""
    a, b = api.farmer(), api.farmer(state="Punjab", district="Jalandhar")
    plan = [(a, "tomato_leaf_ok", "2026-09-14T06:00:00Z"), (a, "tomato_leaf_ok", "2026-09-15T06:00:00Z"),
            (a, "unknown", "2026-09-16T06:00:00Z"), (a, "blurry", "2026-09-16T07:00:00Z"),
            (a, "uncertain", "2026-09-29T06:00:00Z"), (b, "potato_leaf_ok", "2026-09-29T07:00:00Z"),
            (b, "not_plant", "2026-09-30T06:00:00Z")]
    ids = []
    for h, fx, t in plan:
        did = api.diagnose(h, fx).json()["id"]
        _set_time(settings, did, t)
        ids.append(did)
    o = api.officer()
    client.post(f"/diagnoses/{ids[0]}/review", headers=o, json={"verdict": "confirmed"})
    client.post(f"/diagnoses/{ids[4]}/review", headers=o, json={"verdict": "corrected",
                                                                 "label_class_id": "tomato_leaf_leaf_mold"})
    client.post(f"/diagnoses/{ids[6]}/review", headers=o, json={"verdict": "unusable"})
    return o, ids


def test_overview(client, data):
    o, ids = data
    s = client.get("/stats/overview", headers=o).json()
    assert s["total"] == 7
    assert s["by_status"] == {"ok": 3, "uncertain": 1, "unknown": 1, "not_plant": 1, "bad_quality": 1, "error": 0}
    assert s["by_band"] == {"healthy": 0, "mild": 2, "moderate": 1, "severe": 0, "critical": 0}
    assert s["unknown_rate"] == round(1 / 6, 4)                       # 1 unknown / (7 - 1 bad_quality)
    assert s["top_classes"][0] == {"class_id": "tomato_leaf_late_blight", "name": "Late blight", "count": 2}
    assert s["pending_reviews"] == 1                                   # unknown; uncertain was reviewed
    assert s["expert_agreement"] == 0.5                                # 1 confirmed / (1 + 1 corrected)
    assert [i["id"] for i in s["latest"]][:2] == [ids[6], ids[5]]
    f = client.get("/stats/overview", headers=o, params={"state": "Punjab"}).json()
    assert f["total"] == 2 and f["unknown_rate"] == 0.0 and f["expert_agreement"] is None
    assert client.get("/stats/overview", headers=o, params={"from": "2026-09-28", "to": "2026-09-30"}).json()[
        "total"] == 3
    assert client.get("/stats/overview", headers=o, params={"crop": "rice"}).status_code == 400


def test_map(client, data):
    o, _ = data
    m = {p["region"]["district"]: p for p in client.get("/stats/map", headers=o).json()}
    assert set(m) == {"Hassan", "Jalandhar"}
    assert m["Hassan"]["count"] == 5 and m["Hassan"]["dominant_class_id"] == "tomato_leaf_late_blight"
    assert m["Hassan"]["dominant_class_name"] == "Late blight" and m["Hassan"]["worst_band"] == "mild"
    assert m["Hassan"]["unknown_rate"] == 0.25                         # 1 / (5 - 1 blurry)
    assert m["Jalandhar"]["worst_band"] == "moderate" and m["Jalandhar"]["unknown_rate"] == 0.0
    assert client.get("/stats/map", headers=o, params={"crop": "maize"}).json() == []


def test_dominant_class_tie_goes_to_latest():
    rows = [{"status": "ok", "top1_class_id": "a", "created_at": "1"}, {"status": "ok", "top1_class_id": "b",
                                                                         "created_at": "2"},
            {"status": "unknown", "top1_class_id": "a", "created_at": "3"}]
    assert dominant_class(rows) == "b"
    assert dominant_class([]) is None


def test_trends(client, data):
    o, _ = data
    t = client.get("/stats/trends", headers=o, params={"from": "2026-09-14", "to": "2026-10-04"}).json()
    assert [w["week_start"] for w in t] == ["2026-09-14", "2026-09-21", "2026-09-28"]
    w1, gap, w3 = t
    assert w1["total"] == 4 and w1["unknown"] == 1 and w1["by_band"]["mild"] == 2
    assert w1["by_class"] == {"tomato_leaf_late_blight": 2} and w1["unknown_rate"] == round(1 / 3, 4)
    assert gap == {"week_start": "2026-09-21", "by_band": {b: 0 for b in ("healthy", "mild", "moderate", "severe",
                                                                          "critical")},
                   "unknown": 0, "total": 0, "unknown_rate": None, "by_class": {}}
    assert w3["total"] == 3 and w3["by_band"]["moderate"] == 1
    one = client.get("/stats/trends", headers=o, params={"from": "2026-09-14", "to": "2026-10-04",
                                                         "class_id": "potato_leaf_late_blight"}).json()
    assert [w["by_class"] for w in one] == [{"potato_leaf_late_blight": 0}, {"potato_leaf_late_blight": 0},
                                           {"potato_leaf_late_blight": 1}]
    assert client.get("/stats/trends", headers=o, params={"class_id": "x"}).status_code == 400
    open_range = client.get("/stats/trends", headers=o).json()
    assert open_range[0]["week_start"] == "2026-09-14"
    assert open_range[-1]["week_start"] == week_start(date.today()).isoformat()
    assert client.get("/stats/trends", headers=o, params={"crop": "maize"}).json() == []


def test_week_start_is_monday():
    assert week_start(date(2026, 10, 4)) == date(2026, 9, 28)         # Sunday -> Monday before
    assert week_start(date(2026, 9, 28)) == date(2026, 9, 28)
    assert week_start(date(2026, 9, 28) + timedelta(days=6)).weekday() == 0


def test_model_report(client, api, data):
    o, _ = data
    r = client.get("/model/report", headers=o).json()
    assert r["eval"] == {"model_version": "fake", "status": {"E1": "pass"}}
    assert r["accepted_fallbacks"]["E4"]["measured"] == 0.33
    assert r["expert_agreement"] == 0.5 and r["reviews"] == 3
    assert "thresholds" in r            # models/thresholds.json or null when absent
    assert client.get("/model/report", headers=api.farmer()).status_code == 403


def test_model_report_without_files(client, api, settings):
    (settings.model_dir / "eval_report.json").unlink()
    (settings.model_dir / "accepted_fallbacks.json").unlink()
    r = client.get("/model/report", headers=api.officer()).json()
    assert r == {"eval": None, "accepted_fallbacks": {}, "expert_agreement": None, "reviews": 0,
                 "thresholds": None}
