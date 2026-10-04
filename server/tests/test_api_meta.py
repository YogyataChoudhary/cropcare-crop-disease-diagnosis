"""/health, /taxonomy, /regions*, /kb, startup refusal, portal mount, access log (TDD 7)."""
import logging

import pytest
from fastapi.testclient import TestClient

from app.main import Hooks, StartupError, _StripQuery, create_app


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "model_version": "fake", "tuber_enabled": False}


def test_taxonomy(client, api):
    t = client.get("/taxonomy").json()
    assert t["organs"]["potato"] == {"leaf": {"enabled": True}, "tuber": {"enabled": False}}
    assert len(t["classes"]) == 26
    c = next(c for c in t["classes"] if c["id"] == "tomato_leaf_late_blight")
    assert c == {"id": "tomato_leaf_late_blight", "crop": "tomato", "organ": "leaf", "kind": "fungal", "weather_rule": "late_blight", "healthy": False,
                 "severity": True, "evidence": "strong", "name": "Late blight"}
    assert client.get("/taxonomy?lang=kn").status_code == 200          # falls back to English names
    assert client.get("/taxonomy", headers=api.farmer(language="hi")).status_code == 200
    r = client.get("/taxonomy?lang=fr")
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_input"


def test_regions(client):
    assert client.get("/regions/states").json() == ["Karnataka", "Maharashtra", "Punjab", "Uttar Pradesh"]
    ds = client.get("/regions", params={"state": "karnataka"}).json()
    assert [d["district"] for d in ds] == ["Hassan", "Kolar"] and set(ds[0]) == {"id", "state", "district", "lat",
                                                                                   "lon"}
    assert client.get("/regions", params={"state": "Atlantis"}).json() == []
    assert client.get("/regions").status_code == 400
    n = client.get("/regions/nearest", params={"lat": 18.6, "lon": 73.9}).json()
    assert n["district"] == "Pune"
    for q in ({"lat": 18.6}, {"lon": 73.9}, {"lat": 95, "lon": 73.9}, {"lat": "x", "lon": 1}):
        r = client.get("/regions/nearest", params=q)
        assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_input", q


def test_kb_farmer_and_officer(client, api):
    f, o = api.farmer(language="hi"), api.officer()
    a = client.get("/kb/potato_leaf_early_blight", headers=f).json()
    assert a["summary"].endswith("(hi)") and "loss" not in a
    k = client.get("/kb/potato_leaf_early_blight?lang=en", headers=o).json()
    assert k["loss"]["slope"] == 0.26 and k["control_efficacy"] == 0.6
    assert (k["weather_rule"], k["evidence"], k["severity"]) == ("humid_wet", "strong", True)
    assert client.get("/kb/nope", headers=o).json()["error"]["code"] == "not_found"
    assert client.get("/kb/potato_leaf_early_blight?lang=xx", headers=o).status_code == 400
    assert client.get("/kb/potato_leaf_early_blight").status_code == 401


def test_refuses_to_start_with_broken_kb(settings, hooks, external, capsys):
    class KBError(Exception):
        pass

    def broken(data_dir, classes):
        raise KBError("kb/tomato_leaf_early_blight.yaml: source TN-XX not in sources.yaml")

    hooks.kb_loader = broken
    with pytest.raises(StartupError) as e:
        with TestClient(create_app(settings, hooks)):
            pass
    assert "TN-XX" in str(e.value)
    assert "refuses to start" in capsys.readouterr().err


def test_refuses_to_start_without_models(settings, hooks, external):
    from app.pipeline import ArtefactError

    def missing(s):
        raise ArtefactError(["models/heads.pt: missing"])

    hooks.pipeline_loader = missing
    with pytest.raises(StartupError, match="heads.pt"):
        with TestClient(create_app(settings, hooks)):
            pass


def test_price_service_failure_does_not_block_start(settings, hooks, external):
    class Broken:
        def start(self):
            raise OSError("no network")

        def stop(self):
            pass

    hooks.price_factory = lambda s, cf: Broken()
    with TestClient(create_app(settings, hooks)) as c:
        assert c.get("/health").status_code == 200


def test_real_loader_path_selects_fake(settings):
    from app.main import default_pipeline_loader
    from app.pipeline.fake import FakePipeline
    assert isinstance(default_pipeline_loader(settings), FakePipeline)


def test_portal_static(client, settings):
    (settings.portal_dir.parent / "secret.txt").write_text("SECRET")
    assert client.get("/portal/").text.startswith("<!doctype html>")
    assert client.get("/portal/review/queue").text.startswith("<!doctype html>")      # client-side route
    assert client.get("/portal/app.js").text == "console.log(1)"
    assert client.get("/portal/missing.js").status_code == 404
    for p in ("/portal/..%2Fsecret.txt", "/portal/%2E%2E/secret.txt"):              # never escapes the dir
        assert "SECRET" not in client.get(p).text
    r = client.get("/", follow_redirects=False)
    assert r.status_code in (302, 307) and r.headers["location"] == "/portal/"


def test_unknown_route_and_method(client):
    assert client.get("/nope").json()["error"]["code"] == "not_found"
    assert client.delete("/health").json()["error"]["code"] == "method_not_allowed"


def test_access_log_strips_query_strings(client, api, settings):
    rec = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d',
                            ("127.0.0.1:1", "GET", "/files/x.jpg?t=SECRET", "1.1", 200), None)
    _StripQuery().filter(rec)
    assert "SECRET" not in rec.getMessage() and "/files/x.jpg" in rec.getMessage()
    client.get("/files/x.jpg?t=SECRETTOKEN")
    for h in logging.getLogger("cropcare").handlers:
        h.flush()
    text = (settings.logs_dir / "server.log").read_text()
    assert "GET /files/x.jpg 401" in text and "SECRETTOKEN" not in text


def test_taxonomy_exposes_kind(client):
    cls = client.get("/taxonomy").json()["classes"]
    assert {c["id"]: c["kind"] for c in cls}["maize_leaf_fall_armyworm"] == "pest"
