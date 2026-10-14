"""Seed accounts and sample data (FRD FR-S06, TDD 7.1).

    cd server && ../.venv/bin/python seed.py                 officers officer1, officer2
    cd server && ../.venv/bin/python seed.py --sample          + 8 farmers (login ravi), 2 plots, 40 diagnoses (real pipeline)
    cd server && ../.venv/bin/python seed.py --sample --fake   same 40 rows from the fake pipeline fixtures

Passwords come from .env (SEED_OFFICER_PASSWORD, SEED_FARMER_PASSWORD). If .env is missing it is created from
.env.example with random passwords; they are never printed. Sample diagnoses: 8 districts in 4 states, created_at
spread evenly over the previous 8 weeks, seeded = 1. Every run first deletes all seeded rows and their files.
Seeded rows get no weather (it is a forecast for today, not for the back-dated row).
"""
import argparse
import csv
import io
import random
import secrets
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

SERVER = Path(__file__).resolve().parent
sys.path.insert(0, str(SERVER))

from app import auth, db  # noqa: E402
from app.config import ENV_FILE, ROOT, load_settings, read_env_file  # noqa: E402

N_SAMPLE = 40
WEEKS = 8
OFFICERS = [("officer1", "Officer 1"), ("officer2", "Officer 2")]
# One farmer per district (same order as DISTRICTS); the first is the app login with the two plots.
# All use SEED_FARMER_PASSWORD. The UI never shows the word "sample" (user feedback 2026-10-14).
FARMERS = [("ravi", "Ravi Gowda"), ("manjunath", "Manjunath R"), ("sunita", "Sunita Devi"), ("ramesh", "Ramesh Yadav"),
           ("sachin", "Sachin Patil"), ("anita", "Anita Pawar"), ("gurpreet", "Gurpreet Singh"),
           ("harjeet", "Harjeet Kaur")]
LEGACY_FARMERS = ["sample_farmer"]                            # removed on reseed when it has no other diagnoses
# Preferred sample districts (potato / maize / tomato areas); any missing pair is replaced from regions.csv.
SAMPLE_DISTRICTS = [("Karnataka", "Hassan"), ("Karnataka", "Kolar"), ("Uttar Pradesh", "Agra"),
                  ("Uttar Pradesh", "Farrukhabad"), ("Maharashtra", "Pune"), ("Maharashtra", "Nashik"),
                  ("Punjab", "Jalandhar"), ("Punjab", "Hoshiarpur")]
FAKE_CYCLE = ["tomato_leaf_ok", "potato_leaf_ok", "maize_leaf_ok", "tomato_leaf_healthy", "maize_leaf_pest",
              "uncertain", "tomato_leaf_ok", "potato_leaf_ok", "unknown", "blurry"]
HEAD_SHARE = {"tomato_leaf": 16, "potato_leaf": 12, "maize_leaf": 12}
UPLOAD_LONG_SIDE = 1280                                     # as the app uploads (FRD FR-A24)


def ensure_env(env_file: Path = ENV_FILE) -> None:
    """Create .env from .env.example and fill empty seed passwords with random ones (never printed)."""
    example = env_file.with_name(".env.example")
    lines = env_file.read_text().splitlines() if env_file.exists() else \
        (example.read_text().splitlines() if example.exists() else [])
    have = read_env_file(env_file) if env_file.exists() else {}
    changed = not env_file.exists()
    out, seen = [], set()
    for line in lines:
        k = line.split("=", 1)[0].strip() if "=" in line and not line.lstrip().startswith("#") else None
        if k in ("SEED_OFFICER_PASSWORD", "SEED_FARMER_PASSWORD"):
            seen.add(k)
            if not have.get(k):
                line, changed = f"{k}={secrets.token_urlsafe(12)}", True
        out.append(line)
    for k in ("SEED_OFFICER_PASSWORD", "SEED_FARMER_PASSWORD"):
        if k not in seen:
            out.append(f"{k}={secrets.token_urlsafe(12)}")
            changed = True
    if changed:
        env_file.write_text("\n".join(out) + "\n")
        env_file.chmod(0o600)
        print(f"wrote {env_file} (generated seed passwords; read them there)")


def upsert_user(conn, username, display, role, password, region_id=None) -> int:
    row = conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
    with conn:
        if row:
            conn.execute("UPDATE users SET password_hash = ?, role = ?, display_name = ?, region_id = ? WHERE id = ?",
                         (auth.hash_password(password), role, display, region_id, row["id"]))
            return row["id"]
        return conn.execute("INSERT INTO users (username, password_hash, role, display_name, language, region_id, "
                            "created_at) VALUES (?, ?, ?, ?, 'en', ?, ?)",
                            (username, auth.hash_password(password), role, display, region_id,
                             db.now_iso())).lastrowid


def delete_seeded(conn, settings) -> int:
    rows = conn.execute("SELECT id, image_file, thumb_file, lesion_file, cam_file FROM diagnoses "
                        "WHERE seeded = 1").fetchall()
    for r in rows:
        (settings.uploads_dir / r["image_file"]).unlink(missing_ok=True)
        for f in (r["thumb_file"], r["lesion_file"], r["cam_file"]):
            if f:
                (settings.derived_dir / f).unlink(missing_ok=True)
    with conn:
        conn.execute("DELETE FROM diagnoses WHERE seeded = 1")              # reviews cascade
    return len(rows)


def pick_districts(ctx) -> list[dict]:
    chosen = [ctx.region(ctx.region_id(s, d)) for s, d in SAMPLE_DISTRICTS if ctx.region_id(s, d)]
    if len(chosen) < 8:                                                      # fill from regions.csv: 4 states x 2
        by_state: dict[str, list] = {}
        for r in sorted(ctx.regions.values(), key=lambda r: (r["state"], r["district"])):
            by_state.setdefault(r["state"], []).append(r)
        for rs in sorted(by_state.values(), key=len, reverse=True):
            for r in rs[:2]:
                if r not in chosen and len(chosen) < 8:
                    chosen.append(r)
    if not chosen:
        raise SystemExit("no regions loaded: build server/data/regions.csv first")
    return chosen[:8]


def upload_bytes(path: Path) -> bytes:
    from PIL import Image, ImageOps
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
    s = UPLOAD_LONG_SIDE / max(im.size)
    if s < 1:
        im = im.resize((round(im.width * s), round(im.height * s)), Image.BICUBIC)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def test_images(n_by_head: dict, seed: int = 42) -> list[tuple[str, Path]]:
    """In-distribution test-split leaf images, classes interleaved per head (seeded)."""
    rows = list(csv.DictReader((ROOT / "data" / "manifest.csv").open(newline="", encoding="utf-8")))
    rng = random.Random(seed)
    out = []
    for head, n in n_by_head.items():
        by_class: dict[str, list] = {}
        for r in rows:
            if r["split"] == "test" and r["head"] == head and (ROOT / "data" / "raw" / r["path"]).exists():
                by_class.setdefault(r["class_id"], []).append(r)
        for v in by_class.values():
            rng.shuffle(v)
        classes = sorted(by_class)
        rng.shuffle(classes)
        picked, i = [], 0
        while len(picked) < n and any(by_class.values()):
            c = classes[i % len(classes)]
            if by_class[c]:
                picked.append((head.split("_")[0], ROOT / "data" / "raw" / by_class[c].pop()["path"]))
            i += 1
        out += picked
    rng.shuffle(out)
    return out


def sample_items(fake: bool, fixtures_dir: Path) -> list[tuple[str, bytes]]:
    if fake:
        import json
        exp = json.loads((fixtures_dir / "expected.json").read_text())
        return [(exp[n]["crop"], (fixtures_dir / f"{n}.jpg").read_bytes())
                for n in (FAKE_CYCLE * (N_SAMPLE // len(FAKE_CYCLE) + 1))[:N_SAMPLE]]
    if not (ROOT / "data" / "manifest.csv").exists():          # laptop without the training data
        import json
        idx = ROOT / "data" / "seed_images" / "index.json"     # written by scripts/make_bundle.py: same 40 images
        if not idx.exists():
            raise SystemExit("no data/manifest.csv and no data/seed_images/index.json: use the bundle or --fake")
        return [(it["crop"], (idx.parent / it["file"]).read_bytes()) for it in json.loads(idx.read_text())]
    return [(crop, upload_bytes(p)) for crop, p in test_images(HEAD_SHARE)]


def seed(settings, sample: bool, fake: bool, hooks=None) -> dict:
    """Officers always; with sample, the farmer, plots and N_SAMPLE diagnoses. Returns a summary (no secrets)."""
    if sample and fake:
        settings.fake_pipeline = True
    if not settings.seed_officer_password or (sample and not settings.seed_farmer_password):
        raise SystemExit("SEED_OFFICER_PASSWORD / SEED_FARMER_PASSWORD missing in the environment or .env")
    if len(settings.seed_officer_password) < auth.MIN_PASSWORD or (sample and len(settings.seed_farmer_password)
                                                                  < auth.MIN_PASSWORD):
        raise SystemExit(f"seed passwords must have at least {auth.MIN_PASSWORD} characters")
    db.init_db(settings.db_path)
    conn = db.connect(settings.db_path)
    try:
        for username, display in OFFICERS:
            upsert_user(conn, username, display, "officer", settings.seed_officer_password)
    finally:
        conn.close()
    summary = {"officers": [u for u, _ in OFFICERS]}
    if not sample:
        return summary

    from app.main import Hooks, build_context, close_context
    ctx = build_context(settings, hooks or Hooks(), start_price=False)
    conn = db.connect(settings.db_path)
    try:
        districts = pick_districts(ctx)
        home = districts[0]
        users = []
        for (username, display), region in zip(FARMERS, districts):
            uid = upsert_user(conn, username, display, "farmer", settings.seed_farmer_password, region["id"])
            users.append(conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())
        farmer, fid = users[0], users[0]["id"]
        plots = {}
        for name, crop, area in (("Home tomato plot", "tomato", 0.8), ("River potato plot", "potato", 1.5)):
            p = conn.execute("SELECT id FROM plots WHERE user_id = ? AND name = ?", (fid, name)).fetchone()
            if p is None:
                with conn:
                    p = {"id": conn.execute(
                        "INSERT INTO plots (user_id, name, crop, region_id, area_ha, lat, lon, created_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (fid, name, crop, home["id"], area, round(home["lat"], 4),
                                                            round(home["lon"], 4), db.now_iso())).lastrowid}
            plots[crop] = p["id"]
        removed = delete_seeded(conn, settings)
        for legacy in LEGACY_FARMERS:
            row = conn.execute("SELECT id FROM users WHERE username = ?", (legacy,)).fetchone()
            if row and not conn.execute("SELECT 1 FROM diagnoses WHERE user_id = ?", (row["id"],)).fetchone():
                with conn:
                    conn.execute("DELETE FROM users WHERE id = ?", (row["id"],))   # plots and sessions cascade
        items = sample_items(fake, settings.fake_fixtures_dir)
        from app.routes.diagnoses import create_diagnosis
        start = datetime.now(timezone.utc) - timedelta(weeks=WEEKS)
        step = timedelta(weeks=WEEKS) / len(items)
        statuses = Counter()
        for i, (crop, data) in enumerate(items):
            k = i % len(districts)
            region, owner = districts[k], users[k % len(users)]
            plot_id = plots.get(crop) if owner["id"] == fid else None
            did = create_diagnosis(ctx, conn, owner, image=data, content_type="image/jpeg", crop=crop, organ="leaf",
                                   lang="en", plot_id=plot_id, state=region["state"], district=region["district"],
                                   created_at=db.now_iso(start + step * i), seeded=True, with_weather=False)
            statuses[conn.execute("SELECT status FROM diagnoses WHERE id = ?", (did,)).fetchone()[0]] += 1
        summary.update(farmer=FARMERS[0][0], farmers=len(users), plots=sorted(plots), removed=removed, created=len(items),
                       pipeline=ctx.model_version, districts=len({(d["state"], d["district"]) for d in districts}),
                       states=len({d["state"] for d in districts}), statuses=dict(statuses))
        return summary
    finally:
        conn.close()
        close_context(ctx)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", action="store_true", help="also 8 farmers (login: ravi), 2 plots and 40 diagnoses")
    ap.add_argument("--fake", action="store_true", help="with --sample: fake pipeline (fixtures), no models")
    args = ap.parse_args(argv)
    ensure_env()
    print(seed(load_settings(), args.sample, args.fake))


if __name__ == "__main__":
    main()
