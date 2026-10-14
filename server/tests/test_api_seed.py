"""seed.py (FR-S06): officers, and --sample --fake with 40 rows over 8 districts / 4 states / 8 weeks."""
import sys
import seed as seed_mod

from app import auth, db


def test_ensure_env_generates_passwords(tmp_path):
    (tmp_path / ".env.example").write_text("CROPCARE_DATA_DIR=../data\nSEED_OFFICER_PASSWORD=\nSEED_FARMER_PASSWORD=\n")
    env = tmp_path / ".env"
    seed_mod.ensure_env(env)
    vals = dict(line.split("=", 1) for line in env.read_text().splitlines() if "=" in line)
    assert len(vals["SEED_OFFICER_PASSWORD"]) >= 12 and len(vals["SEED_FARMER_PASSWORD"]) >= 12
    assert vals["CROPCARE_DATA_DIR"] == "../data"
    if sys.platform != "win32":                          # Windows has no POSIX owner-only mode bits
        assert oct(env.stat().st_mode)[-3:] == "600"
    before = env.read_text()
    seed_mod.ensure_env(env)
    assert env.read_text() == before                                           # never overwrites


def test_seed_officers_only(settings):
    settings.seed_officer_password = "officerpw1"
    assert seed_mod.seed(settings, sample=False, fake=False) == {"officers": ["officer1", "officer2"]}
    conn = db.connect(settings.db_path)
    o = conn.execute("SELECT * FROM users WHERE username = 'officer2'").fetchone()
    assert o["role"] == "officer" and auth.verify_password("officerpw1", o["password_hash"])


def test_seed_sample_fake(settings, hooks, external):
    settings.seed_officer_password, settings.seed_farmer_password = "officerpw1", "farmerpw1"
    s1 = seed_mod.seed(settings, sample=True, fake=True, hooks=hooks)
    assert s1["created"] == 40 and s1["districts"] == 8 and s1["states"] == 4 and s1["pipeline"] == "fake"
    assert {"ok", "uncertain", "unknown", "bad_quality"} <= set(s1["statuses"])
    s2 = seed_mod.seed(settings, sample=True, fake=True, hooks=hooks)                 # replaces, not appends
    assert s2["removed"] == 40
    conn = db.connect(settings.db_path)
    rows = conn.execute("SELECT * FROM diagnoses ORDER BY created_at").fetchall()
    assert len(rows) == 40 and all(r["seeded"] == 1 for r in rows)
    span = db.parse_iso(rows[-1]["created_at"]) - db.parse_iso(rows[0]["created_at"])
    assert 7 * 7 <= span.days <= 8 * 7
    assert len({r["region_id"] for r in rows}) == 8
    assert sum(r["plot_id"] is not None for r in rows) > 0 and all(r["weather_json"] is None for r in rows)
    assert all((settings.derived_dir / r["thumb_file"]).exists() for r in rows)
    assert len(list(settings.uploads_dir.iterdir())) == 40                         # old files removed
    assert conn.execute("SELECT COUNT(*) FROM plots").fetchone()[0] == 2
    assert external["weather"] == []
