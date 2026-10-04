"""Review rules (03 Data Model 9.4), review queue (3.2) and CSV export."""
import csv
import io

import pytest


@pytest.fixture
def made(client, api):
    f = api.farmer()
    ids = {fx: api.diagnose(f, fx).json()["id"] for fx in
           ("tomato_leaf_ok", "uncertain", "unknown", "not_plant", "blurry", "potato_leaf_ok")}
    ids["error"] = api.diagnose(f, content=b"junk").json()["id"]
    return f, api.officer(), ids


def review(client, h, did, **body):
    return client.post(f"/diagnoses/{did}/review", headers=h, json=body)


@pytest.mark.parametrize("fixture,allowed", [("tomato_leaf_ok", True), ("uncertain", True), ("unknown", False),
                                             ("not_plant", False), ("blurry", False), ("error", False)])
def test_confirm_only_ok_and_uncertain(client, made, fixture, allowed):
    _, o, ids = made
    r = review(client, o, ids[fixture], verdict="confirmed")
    assert (r.status_code == 200) is allowed
    if allowed:
        rv = r.json()["review"]
        assert rv["verdict"] == "confirmed" and rv["label_class_id"] == r.json()["top"][0]["class_id"]
        assert rv["reviewer"] == "Officer1" and rv["label_name"]
    else:
        assert r.json()["error"]["code"] == "invalid_input"


def test_corrected_needs_label_from_same_head(client, made):
    _, o, ids = made
    assert review(client, o, ids["unknown"], verdict="corrected").json()["error"]["code"] == "invalid_input"
    r = review(client, o, ids["unknown"], verdict="corrected", label_class_id="potato_leaf_late_blight")
    assert r.status_code == 400 and "label_class_id" in r.json()["error"]["message"]
    assert review(client, o, ids["unknown"], verdict="corrected", label_class_id="nope").status_code == 400
    assert review(client, o, ids["blurry"], verdict="corrected",
                  label_class_id="tomato_leaf_healthy").status_code == 400                  # not for bad_quality
    r = review(client, o, ids["unknown"], verdict="corrected", label_class_id="tomato_leaf_leaf_mold",
               note="mould under the leaf")
    assert r.status_code == 200
    assert r.json()["review"]["label_class_id"] == "tomato_leaf_leaf_mold" and r.json()["review"]["note"]
    assert review(client, o, ids["not_plant"], verdict="corrected",
                  label_class_id="tomato_leaf_healthy").status_code == 200                  # any but bq / error


def test_new_condition_needs_note(client, made):
    _, o, ids = made
    for note in (None, "", "   ", "x" * 501):
        r = review(client, o, ids["unknown"], verdict="new_condition", note=note)
        assert r.status_code == 400 and "note" in r.json()["error"]["message"], note
    assert review(client, o, ids["error"], verdict="new_condition", note="x").status_code == 400
    assert review(client, o, ids["unknown"], verdict="new_condition", label_class_id="tomato_leaf_healthy",
                  note="x").status_code == 400
    r = review(client, o, ids["unknown"], verdict="new_condition", note="Powdery mildew")
    assert r.status_code == 200 and r.json()["review"]["note"] == "Powdery mildew"


def test_unusable_any_status_and_second_review_409(client, made):
    _, o, ids = made
    for k in ("blurry", "error", "tomato_leaf_ok"):
        assert review(client, o, ids[k], verdict="unusable").status_code == 200, k
    r = review(client, o, ids["blurry"], verdict="unusable")
    assert r.status_code == 409 and r.json()["error"]["code"] == "already_reviewed"
    assert review(client, o, ids["uncertain"], verdict="maybe").status_code == 400
    assert review(client, o, "nope", verdict="unusable").status_code == 404


def test_review_roles_and_farmer_sees_review(client, made):
    f, o, ids = made
    assert review(client, f, ids["uncertain"], verdict="confirmed").status_code == 403
    review(client, o, ids["uncertain"], verdict="confirmed")
    d = client.get(f"/diagnoses/{ids['uncertain']}", headers=f).json()
    assert d["review"]["verdict"] == "confirmed"
    assert client.get("/diagnoses", headers=f, params={"reviewed": "true"}).json()["total"] == 1


def test_review_queue(client, made):
    f, o, ids = made
    client.post(f"/diagnoses/{ids['tomato_leaf_ok']}/refer", headers=f)
    q = client.get("/review-queue", headers=o).json()
    assert q["total"] == 3
    reasons = {i["id"]: i["queue_reason"] for i in q["items"]}
    assert reasons == {ids["uncertain"]: "uncertain", ids["unknown"]: "unknown", ids["tomato_leaf_ok"]: "referred"}
    created = [i["created_at"] for i in q["items"]]
    assert created == sorted(created)                                        # oldest first
    item = q["items"][0]
    assert {"queue_reason", "top", "cam_url", "image_url"} <= set(item) and len(item["top"]) == 3
    review(client, o, ids["unknown"], verdict="new_condition", note="mildew")
    assert client.get("/review-queue", headers=o).json()["total"] == 2
    assert client.get("/review-queue", headers=o, params={"page_size": 1}).json()["items"].__len__() == 1
    assert client.get("/review-queue", headers=o, params={"page": 0}).status_code == 400
    assert client.get("/review-queue", headers=f).status_code == 403


def test_export_csv(client, made):
    f, o, ids = made
    review(client, o, ids["uncertain"], verdict="confirmed")
    review(client, o, ids["unknown"], verdict="corrected", label_class_id="tomato_leaf_leaf_mold", note="a, \"b\"")
    r = client.get("/reviews/export.csv", headers=o)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(r.text)))
    assert list(rows[0]) == ["diagnosis_id", "image_file", "crop", "organ", "model_top1", "model_prob", "status",
                             "verdict", "label_class_id", "note", "reviewer", "reviewed_at"]
    by = {x["diagnosis_id"]: x for x in rows}
    assert by[ids["unknown"]]["note"] == "a, \"b\"" and by[ids["unknown"]]["image_file"] == f"{ids['unknown']}.jpg"
    assert by[ids["uncertain"]]["model_top1"] == "tomato_leaf_verticillium_wilt" and by[ids["uncertain"]][
        "reviewer"] == "officer1"
    assert client.get("/reviews/export.csv", headers=f).status_code == 403
