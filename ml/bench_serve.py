"""E13 server latency (TDD 6.12, 12.1): 50 POST /diagnoses against the running server -> data/reports/latency.json.

    make serve            # terminal 1 (real models)
    make bench            # terminal 2: .venv/bin/python ml/bench_serve.py [--url http://127.0.0.1:8000]

In-distribution test-split leaf images (seed 42, spread over the three leaf heads), resized to the app's upload
size (1,280 px long side, JPEG 85). A temporary farmer account is registered; 3 untimed warm-up requests at the
same coordinates fill the weather cache, then 50 sequential requests are timed (wall time per request, client
side on the same machine). Afterwards the bench user, its diagnoses and their files are deleted (--keep to skip).
Standalone: no torch import, run from the repository root.
"""
import argparse
import csv
import io
import json
import random
import secrets
import sqlite3
import statistics
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import httpx
import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "data" / "reports"
LEAF_HEADS = ("tomato_leaf", "potato_leaf", "maize_leaf")
UPLOAD_LONG_SIDE = 1280


def upload_bytes(path: Path) -> bytes:
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
    s = UPLOAD_LONG_SIDE / max(im.size)
    if s < 1:
        im = im.resize((round(im.width * s), round(im.height * s)), Image.BICUBIC)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def bundled_images(n: int, seed: int = 42) -> list[tuple[str, Path]]:
    """data/seed_images (40 test-split images) + data/sample (16 sample/E2E images), shuffled (seeded), cycled to n."""
    pool = []
    idx = ROOT / "data" / "seed_images" / "index.json"
    if idx.exists():
        pool += [(it["crop"], idx.parent / it["file"]) for it in json.loads(idx.read_text(encoding="utf-8"))]
    man = ROOT / "sample" / "manifest.json"
    if man.exists():
        pool += [(it["crop"], ROOT / "data" / "sample" / f"{it['name']}.jpg")
                 for it in json.loads(man.read_text(encoding="utf-8"))["images"] if not it.get("missing")]
    pool = [(c, p) for c, p in pool if p.exists()]
    if not pool:
        raise SystemExit("no data/manifest.csv and no bundled images (data/seed_images, data/sample)")
    random.Random(seed).shuffle(pool)
    return [pool[i % len(pool)] for i in range(n)]


def test_images(n: int, seed: int = 42, min_side: int = 0) -> list[tuple[str, Path]]:
    """n test-split leaf images, round-robin over heads, random within head (seeded); optionally only images
    whose long side is >= min_side (field photos, which reach the 1,280 px upload size).
    Without the training data (the Windows laptop) the bundled data/seed_images and data/sample images are used,
    cycled to n (min_side is then ignored)."""
    if not (ROOT / "data" / "manifest.csv").exists():
        return bundled_images(n, seed)
    rows = [r for r in csv.DictReader((ROOT / "data" / "manifest.csv").open(newline="", encoding="utf-8"))
            if r["split"] == "test" and r["head"] in LEAF_HEADS
            and max(int(r["width"] or 0), int(r["height"] or 0)) >= min_side]
    rng = random.Random(seed)
    pools = {h: [r for r in rows if r["head"] == h] for h in LEAF_HEADS}
    for p in pools.values():
        rng.shuffle(p)
    out, i = [], 0
    while len(out) < n and any(pools.values()):
        p = pools[LEAF_HEADS[i % len(LEAF_HEADS)]]
        i += 1
        while p:
            r = p.pop()
            path = ROOT / "data" / "raw" / r["path"]
            if path.exists():
                out.append((r["head"].split("_")[0], path))
                break
    return out


class Session:
    """A temporary farmer on the running server."""

    def __init__(self, url: str, timeout: float = 60.0):
        self.c = httpx.Client(base_url=url, timeout=timeout)
        health = self.c.get("/health")
        health.raise_for_status()
        self.health = health.json()
        states = self.c.get("/regions/states").json()
        self.region = self.c.get("/regions", params={"state": states[0]}).json()[0]
        self.username = f"bench_{secrets.token_hex(4)}"
        r = self.c.post("/auth/register", json={"username": self.username, "password": secrets.token_urlsafe(12),
                                                "display_name": "Bench", "language": "en",
                                                "state": self.region["state"], "district": self.region["district"]})
        r.raise_for_status()
        self.user_id = r.json()["user"]["id"]
        self.c.headers["Authorization"] = f"Bearer {r.json()['token']}"

    def diagnose(self, crop: str, data: bytes) -> tuple[float, httpx.Response]:
        form = {"crop": crop, "organ": "leaf", "lang": "en", "lat": f"{self.region['lat']:.4f}",
                "lon": f"{self.region['lon']:.4f}"}
        t0 = time.perf_counter()
        r = self.c.post("/diagnoses", data=form, files={"image": ("photo.jpg", data, "image/jpeg")})
        return time.perf_counter() - t0, r

    def cleanup(self) -> int:
        """Delete the temporary user, its diagnoses and files (direct DB access, same laptop)."""
        sys.path.insert(0, str(ROOT / "server"))
        from app.config import load_settings
        s = load_settings()
        conn = sqlite3.connect(s.db_path, timeout=10)
        conn.execute("PRAGMA foreign_keys = ON")
        # The DB comes from this process's environment, which may not be the server's (e.g. a server started with
        # another CROPCARE_DATA_DIR). Only delete when id AND the temporary username match, so a different DB is
        # never touched (2026-10-14: an id-only delete removed real officer accounts).
        hit = conn.execute("SELECT 1 FROM users WHERE id = ? AND username = ?", (self.user_id, self.username)).fetchone()
        if not hit:
            print(f"cleanup skipped: temporary user {self.username} not found in {s.db_path} "
                  f"(server uses another data dir); its rows stay on the server", file=sys.stderr)
            conn.close()
            return 0
        rows = conn.execute("SELECT image_file, thumb_file, lesion_file, cam_file FROM diagnoses WHERE user_id = ?",
                            (self.user_id,)).fetchall()
        for image, *derived in rows:
            (s.uploads_dir / image).unlink(missing_ok=True)
            for f in derived:
                if f:
                    (s.derived_dir / f).unlink(missing_ok=True)
        with conn:
            conn.execute("DELETE FROM diagnoses WHERE user_id = ?", (self.user_id,))
            conn.execute("DELETE FROM users WHERE id = ?", (self.user_id,))       # sessions cascade
        conn.close()
        return len(rows)


def pct(xs, q):
    return round(float(np.percentile(xs, q)), 3)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--warmup", type=int, default=3)
    ap.add_argument("--out", default=str(REPORTS / "latency.json"))
    ap.add_argument("--keep", action="store_true", help="keep the bench user's diagnoses")
    ap.add_argument("--min-side", type=int, default=0,
                    help="only test images with long side >= this (e.g. 1280: full upload-size photos)")
    args = ap.parse_args()

    images = [(crop, upload_bytes(p)) for crop, p in test_images(args.n + args.warmup, min_side=args.min_side)]
    s = Session(args.url)
    print(f"server model {s.health['model_version']}, region {s.region['district']}, {len(images)} images "
          f"(mean upload {statistics.mean(len(b) for _, b in images) / 1024:.0f} KB)")
    weather_seen = False
    try:
        for crop, data in images[:args.warmup]:
            _, r = s.diagnose(crop, data)
            r.raise_for_status()
            weather_seen |= r.json().get("weather") is not None
        wall, server, statuses, errors = [], [], Counter(), 0
        for crop, data in images[args.warmup:]:
            dt, r = s.diagnose(crop, data)
            if r.status_code != 201:
                errors += 1
                print("HTTP", r.status_code, r.text[:200])
                continue
            j = r.json()
            wall.append(dt)
            server.append(j["latency_ms"] / 1000)
            statuses[j["status"]] += 1
            weather_seen |= j.get("weather") is not None
    finally:
        removed = 0 if args.keep else s.cleanup()
    out = {"n": len(wall), "p50_s": pct(wall, 50), "p95_s": pct(wall, 95),
           "measured": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "max_s": round(max(wall), 3), "mean_s": round(statistics.mean(wall), 3),
           "server_p50_s": pct(server, 50), "server_p95_s": pct(server, 95),
           "scope": "wall time per POST /diagnoses on localhost (upload, pipeline, weather from cache, DB, response)",
           "model_version": s.health["model_version"], "statuses": dict(statuses), "http_errors": errors,
           "weather_returned": weather_seen, "warmup": args.warmup, "removed_rows": removed,
           "min_side": args.min_side, "mean_upload_kb": round(statistics.mean(len(b) for _, b in images) / 1024)}
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
    print(f"E13 p95 {out['p95_s']} s (target <= 1.5 s): {'PASS' if out['p95_s'] <= 1.5 else 'FAIL'}")


if __name__ == "__main__":
    main()
