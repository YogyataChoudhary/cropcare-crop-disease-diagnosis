"""Phase 7 consistency check (doc 06 phase 7, test 2): for the latest N diagnoses of one farmer, compare
the farmer's API view (what the app shows), the officer's API view (what the portal detail shows) and the DB row
(probability compared at the API's 4 decimals; the DB keeps full precision).
Class, probability, severity, band and impact must match exactly.

  .venv/bin/python scripts/consistency_check.py --farmer <username> [--n 10] [--url http://127.0.0.1:8000]

The farmer password is asked for (not echoed, never stored); the officer password is read from .env
(SEED_OFFICER_PASSWORD, user officer1). The DB is read-only. Prints one row per diagnosis with the values to compare
against the phone screen, and exits 1 on any mismatch.
"""
import argparse
import getpass
import json
import sqlite3
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def env_value(key):
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip()
    return None


def call(url, path, token=None, body=None):
    req = urllib.request.Request(url + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"content-type": "application/json",
                                          **({"authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read() or b"null")


def login(url, user, pw):
    try:
        return call(url, "/auth/login", body={"username": user, "password": pw})["token"]
    except urllib.error.HTTPError as e:
        sys.exit(f"login failed for {user} ({e.code}); for officer1 check SEED_OFFICER_PASSWORD in .env and that "
                 f"`seed.py` ran against this server's data dir")


def key_fields(d):
    """From an API DiagnosisResult."""
    top = d["top"][0] if d.get("top") else None
    sev = d.get("severity") or {}
    return {"status": d["status"], "class": top["class_id"] if top else None,
            "prob": round(top["prob"], 4) if top else None, "severity": sev.get("pct"), "band": sev.get("band"),
            "impact": d.get("impact")}


def db_fields(row):
    impact = json.loads(row["impact_json"]) if row["impact_json"] else None
    return {"status": row["status"], "class": row["top1_class_id"],
            "prob": round(row["top1_prob"], 4) if row["top1_prob"] is not None else None,
            "severity": row["severity_pct"], "band": row["severity_band"], "impact": impact}


def screen_text(f):
    """The values a tester reads off the phone and the portal."""
    parts = [f["status"]]
    if f["class"]:
        parts.append(f"{f['class']} {round(f['prob'] * 100)}%")
    if f["severity"] is not None:
        parts.append(f"{f['severity']}% {f['band']}")
    imp = f["impact"]
    if imp:
        parts.append(f"loss untreated {imp.get('kg_lost_untreated')} kg / Rs {imp.get('rupees_untreated')}")
    return " | ".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--farmer", required=True)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--url", default="http://127.0.0.1:8000")
    ap.add_argument("--db", default=str(ROOT / "data" / "app.db"))
    a = ap.parse_args()

    ftok = login(a.url, a.farmer, getpass.getpass(f"password for {a.farmer}: "))
    otok = login(a.url, "officer1", env_value("SEED_OFFICER_PASSWORD"))
    items = call(a.url, f"/diagnoses?page_size={a.n}&sort=created_desc", ftok)["items"]
    db = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    bad = 0
    for it in items:
        did = it["id"]
        farmer = key_fields(call(a.url, f"/diagnoses/{did}", ftok))
        officer = key_fields(call(a.url, f"/diagnoses/{did}", otok))
        row = db.execute("SELECT * FROM diagnoses WHERE id = ?", (did,)).fetchone()
        dbf = db_fields(row) if row else None
        same = farmer == officer == dbf
        bad += not same
        print(("SAME " if same else "DIFF ") + f"{did[:8]}  {screen_text(farmer)}")
        if not same:
            for k in farmer:
                vals = (farmer[k], officer[k], dbf[k] if dbf else "missing row")
                if not (vals[0] == vals[1] == vals[2]):
                    print(f"      {k}: app={vals[0]!r} portal={vals[1]!r} db={vals[2]!r}")
    print(f"\n{len(items) - bad} of {len(items)} identical (app view, portal view, DB).")
    print("Now compare each SAME line with the phone (history) and the portal detail page by eye.")
    sys.exit(1 if bad or len(items) < a.n else 0)


if __name__ == "__main__":
    main()
