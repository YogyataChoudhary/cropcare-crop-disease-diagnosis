"""Phase 0 step 9: capture national median modal price per commodity -> server/data/prices_seed.csv.

Needs DATAGOV_API_KEY in the environment (or in .env).
"""
import csv
import json
import os
import statistics
import urllib.parse
import urllib.request
from pathlib import Path

RESOURCE = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"
COMMODITIES = ("Tomato", "Potato", "Maize")
OUT = Path("server/data/prices_seed.csv")


def api_key():
    key = os.environ.get("DATAGOV_API_KEY")
    if not key and Path(".env").exists():
        for line in Path(".env").read_text().splitlines():
            if line.startswith("DATAGOV_API_KEY="):
                key = line.split("=", 1)[1].strip()
    if not key:
        raise SystemExit("DATAGOV_API_KEY not set")
    return key


def fetch(commodity, key):
    records, offset = [], 0
    while True:
        q = urllib.parse.urlencode({"api-key": key, "format": "json", "limit": 1000,
                                    "offset": offset, "filters[commodity]": commodity})
        with urllib.request.urlopen(f"{RESOURCE}?{q}", timeout=30) as r:
            page = json.load(r).get("records", [])
        if not page:
            return records
        records += page
        offset += len(page)


def main():
    key = api_key()
    rows = []
    for c in COMMODITIES:
        recs = [r for r in fetch(c, key) if str(r.get("modal_price", "")).strip()]
        if not recs:
            raise SystemExit(f"no records for {c}")
        median = int(round(statistics.median(float(r["modal_price"]) for r in recs)))
        date = max(r["arrival_date"] for r in recs)   # dd/mm/yyyy from API
        d, m, y = date.split("/")
        rows.append({"commodity": c, "modal_price_per_quintal": median, "level": "national",
                     "arrival_date": f"{y}-{m}-{d}", "source": "Agmarknet via data.gov.in"})
        print(c, median, len(recs), "records")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
