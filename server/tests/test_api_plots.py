"""/plots CRUD and SoilGrids handling (TDD 7.4, 9.5)."""
import time

PLOT = {"name": "North field", "crop": "potato", "state": "Karnataka", "district": "Hassan", "area_ha": 1.2}


def test_create_list_get_patch_delete(client, api, external):
    h = api.farmer()
    r = client.post("/plots", headers=h, json={**PLOT, "lat": 13.01234, "lon": 76.09876})
    assert r.status_code == 201
    p = r.json()
    assert p["name"] == "North field" and p["region"]["district"] == "Hassan" and p["area_ha"] == 1.2
    assert (p["lat"], p["lon"]) == (13.0123, 76.0988)                           # 4 decimals
    assert p["soil"]["ph"] == 6.5 and external["soil"] == [(13.0123, 76.0988)]  # plot coordinates
    assert (p["last_status"], p["last_band"], p["last_diagnosis_at"]) == (None, None, None)
    assert [x["id"] for x in client.get("/plots", headers=h).json()] == [p["id"]]
    assert client.get(f"/plots/{p['id']}", headers=h).json()["soil"]["clay_pct"] == 30.0
    assert len(external["soil"]) == 1                                           # stored, not refetched
    r = client.patch(f"/plots/{p['id']}", headers=h, json={"name": "South", "area_ha": 2.5})
    assert (r.json()["name"], r.json()["area_ha"]) == ("South", 2.5) and r.json()["soil"] is not None
    r = client.patch(f"/plots/{p['id']}", headers=h, json={"state": "Karnataka", "district": "Kolar"})
    assert r.json()["region"]["district"] == "Kolar" and r.json()["soil"] is None      # moved: soil refetched
    assert client.get(f"/plots/{p['id']}", headers=h).json()["soil"] is not None
    assert client.delete(f"/plots/{p['id']}", headers=h).status_code == 204
    assert client.get(f"/plots/{p['id']}", headers=h).json()["error"]["code"] == "not_found"


def test_soil_at_district_centroid_without_coordinates(client, api, external):
    h = api.farmer()
    client.post("/plots", headers=h, json=PLOT)
    assert external["soil"] == [(13.0072, 76.096)]


def test_soil_failure_is_null_and_retried_on_detail_only(client, api, external):
    def down(lat, lon, *, conn=None, timeout=3.0):
        raise OSError("network is unreachable")

    external["patch"]("soil", "get_soil", down)
    h = api.farmer()
    r = client.post("/plots", headers=h, json=PLOT)
    assert r.status_code == 201 and r.json()["soil"] is None
    pid = r.json()["id"]
    calls = []
    external["patch"]("soil", "get_soil", lambda lat, lon, *, conn=None, timeout=3.0: calls.append(1) or None)
    client.get("/plots", headers=h)
    assert calls == []                                                           # list never calls SoilGrids
    client.get(f"/plots/{pid}", headers=h)
    assert calls == [1]                                                          # detail retries
    external["patch"]("soil", "get_soil", lambda lat, lon, *, conn=None, timeout=3.0: {"ph": 7.0})
    assert client.get(f"/plots/{pid}", headers=h).json()["soil"] == {"ph": 7.0}


def test_soil_timeout_is_null(client, api, external):
    def slow(lat, lon, *, conn=None, timeout=3.0):
        time.sleep(3)
        return {"ph": 1}

    external["patch"]("soil", "get_soil", slow)
    t0 = time.perf_counter()
    r = client.post("/plots", headers=api.farmer(), json=PLOT)
    assert r.status_code == 201 and r.json()["soil"] is None
    assert time.perf_counter() - t0 < 2.5                                       # budget 1 s + 0.5 s grace


def test_validation(client, api):
    h = api.farmer()
    for patch, field in [({"name": ""}, "name"), ({"crop": "rice"}, "crop"), ({"area_ha": 0}, "area_ha"),
                         ({"area_ha": 101}, "area_ha"), ({"district": "Atlantis"}, "district"),
                         ({"lat": 13.0}, "lon"), ({"lat": 50.0, "lon": 76.0}, "lat"),
                         ({"lat": 13.0, "lon": 120.0}, "lon"), ({"area_ha": "big"}, "area_ha")]:
        r = client.post("/plots", headers=h, json={**PLOT, **patch})
        assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_input", patch
        assert field in r.json()["error"]["message"], (patch, r.json())
    pid = client.post("/plots", headers=h, json=PLOT).json()["id"]
    for body in ({"crop": "maize"}, {"area_ha": None}, {"area_ha": 500}, {"district": "Kolar"}):
        r = client.patch(f"/plots/{pid}", headers=h, json=body)
        assert r.status_code == 400, body


def test_ownership_and_roles(client, api):
    a, b, o = api.farmer(), api.farmer(), api.officer()
    pid = client.post("/plots", headers=a, json=PLOT).json()["id"]
    for method in ("get", "patch", "delete"):
        r = getattr(client, method)(f"/plots/{pid}", headers=b, **({"json": {}} if method == "patch" else {}))
        assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden", method
    assert client.get("/plots", headers=b).json() == []
    assert client.post("/plots", headers=o, json=PLOT).status_code == 403
    assert client.get("/plots/99999", headers=a).status_code == 404
    assert client.get("/plots").status_code == 401


def test_last_diagnosis_and_delete_keeps_history(client, api):
    h = api.farmer()
    pid = client.post("/plots", headers=h, json=PLOT).json()["id"]
    d = api.diagnose(h, "potato_leaf_ok", plot_id=pid).json()
    p = client.get(f"/plots/{pid}", headers=h).json()
    assert (p["last_status"], p["last_band"], p["last_diagnosis_at"]) == ("ok", "moderate", d["created_at"])
    client.delete(f"/plots/{pid}", headers=h)
    after = client.get(f"/diagnoses/{d['id']}", headers=h).json()
    assert after["plot_id"] is None and after["status"] == "ok"
