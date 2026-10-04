"""Auth (TDD 7.3): scrypt hashing, token expiry, roles, /auth/* and /me."""
from datetime import datetime, timedelta, timezone

from app import auth, db


def test_scrypt_format_and_verify():
    h = auth.hash_password("secret1")
    algo, salt, digest = h.split("$")
    assert algo == "scrypt" and len(bytes.fromhex(salt)) == 16 and len(bytes.fromhex(digest)) == 32
    assert auth.verify_password("secret1", h)
    assert not auth.verify_password("secret2", h)
    assert auth.hash_password("secret1") != h                         # random salt
    assert not auth.verify_password("x", "garbage") and not auth.verify_password("x", "md5$00$00")


def test_token_expiry(tmp_path):
    p = tmp_path / "a.db"
    db.init_db(p)
    conn = db.connect(p)
    with conn:
        conn.execute("INSERT INTO users (username, password_hash, role, display_name, created_at) "
                     "VALUES ('u1', 'x', 'farmer', 'U', ?)", (db.now_iso(),))
    live = auth.issue_token(conn, 1, 30)
    old = auth.issue_token(conn, 1, 30, now=datetime.now(timezone.utc) - timedelta(days=31))
    assert auth.user_for_token(conn, live)["username"] == "u1"
    assert auth.user_for_token(conn, old) is None
    assert conn.execute("SELECT COUNT(*) FROM sessions WHERE token = ?", (old,)).fetchone()[0] == 0   # deleted
    assert auth.user_for_token(conn, None) is None and auth.user_for_token(conn, "nope") is None


def test_register_login_logout_me(client):
    r = client.post("/auth/register", json={"username": "Ravi_1", "password": "secret1", "display_name": "Ravi",
                                            "language": "kn", "state": "karnataka", "district": "hassan"})
    assert r.status_code == 201
    body = r.json()
    assert body["user"] == {"id": body["user"]["id"], "username": "ravi_1", "role": "farmer", "display_name": "Ravi",
                            "language": "kn", "region": {"id": body["user"]["region"]["id"], "state": "Karnataka",
                                                         "district": "Hassan", "lat": 13.0072, "lon": 76.096}}
    h = {"Authorization": f"Bearer {body['token']}"}
    assert client.get("/me", headers=h).json()["username"] == "ravi_1"
    r = client.post("/auth/login", json={"username": "ravi_1", "password": "secret1"})
    assert r.status_code == 200 and r.json()["token"] != body["token"]
    assert client.post("/auth/logout", headers=h).status_code == 204
    assert client.get("/me", headers=h).status_code == 401


def test_register_invalid(client):
    base = {"username": "abc", "password": "secret1", "display_name": "A", "language": "en", "state": "Karnataka",
            "district": "Kolar"}
    for patch, field in [({"username": "ab"}, "username"), ({"username": "a b c"}, "username"),
                         ({"password": "12345"}, "password"), ({"display_name": ""}, "display_name"),
                         ({"display_name": "x" * 61}, "display_name"), ({"language": "fr"}, "language"),
                         ({"district": "Nowhere"}, "district")]:
        r = client.post("/auth/register", json={**base, **patch})
        assert r.status_code == 400, patch
        assert r.json()["error"]["code"] == "invalid_input" and field in r.json()["error"]["message"]
    r = client.post("/auth/register", json={k: v for k, v in base.items() if k != "state"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_input"
    assert client.post("/auth/register", json=base).status_code == 201
    r = client.post("/auth/register", json={**base, "username": "ABC"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "username_taken"


def test_login_invalid(client, api):
    api.farmer("meena")
    for body in ({"username": "meena", "password": "wrongpw"}, {"username": "nobody", "password": "secret1"}):
        r = client.post("/auth/login", json=body)
        assert r.status_code == 401 and r.json()["error"]["code"] == "unauthorised"
    assert client.post("/auth/login", json={"username": "meena"}).status_code == 400


def test_missing_and_bad_tokens(client):
    assert client.get("/me").json() == {"error": {"code": "unauthorised", "message": "Missing or expired token"}}
    assert client.get("/me", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.post("/auth/logout").status_code == 401


def test_patch_me(client, api):
    h = api.farmer()
    r = client.patch("/me", headers=h, json={"display_name": "New", "language": "ta", "state": "Punjab",
                                             "district": "Jalandhar"})
    assert r.status_code == 200
    u = r.json()
    assert (u["display_name"], u["language"], u["region"]["district"]) == ("New", "ta", "Jalandhar")
    assert client.patch("/me", headers=h, json={}).json()["display_name"] == "New"
    for body in ({"language": "xx"}, {"display_name": " "}, {"state": "Punjab"}, {"state": "Punjab",
                                                                                    "district": "Kolar"}):
        r = client.patch("/me", headers=h, json=body)
        assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_input", body


def test_roles(client, api):
    f, o = api.farmer(), api.officer()
    assert client.get("/review-queue", headers=f).json()["error"]["code"] == "forbidden"
    assert client.get("/stats/overview", headers=f).status_code == 403
    assert client.get("/plots", headers=o).status_code == 403
    assert client.get("/me", headers=o).json()["role"] == "officer"
    assert client.get("/me", headers=o).json()["region"] is None
