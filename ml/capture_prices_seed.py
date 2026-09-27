"""Phase 0 step 9: capture the all-India price per commodity -> server/data/prices_seed.csv.

Source: Agmarknet 2.0 public dashboard API (api.agmarknet.gov.in, no key, no captcha),
dashboard "marketwise_price_arrival" with all states. It returns the all-India price in
Rs./quintal for the latest reported date. data.gov.in (TDD 9.4) was down on 2026-09-27;
see docs/decisions.md.
"""
import csv
import json
import urllib.request
from datetime import date, timedelta
from pathlib import Path

API = "https://api.agmarknet.gov.in/v1/dashboard-data/"
COMMODITIES = {"Tomato": 65, "Potato": 24, "Maize": 4}   # Agmarknet cmdt_id
OUT = Path("server/data/prices_seed.csv")


def fetch(cmdt_id, day):
    body = json.dumps({"dashboard": "marketwise_price_arrival", "date": day.isoformat(),
                       "commodity": [cmdt_id]}).encode()
    req = urllib.request.Request(API, data=body, method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r)


def main():
    rows = []
    for name, cid in COMMODITIES.items():
        for back in range(0, 8):                   # walk back to the latest day with a price
            recs = (fetch(cid, date.today() - timedelta(days=back)).get("data") or {}).get("records") or []
            if recs and recs[0].get("as_on_price"):
                break
        else:
            raise SystemExit(f"no price for {name} in the last 8 days")
        rec = recs[0]
        d, m, y = rec["reported_date"].split("-")
        price = int(round(float(rec["as_on_price"])))
        rows.append({"commodity": name, "modal_price_per_quintal": price, "level": "national",
                     "arrival_date": f"{y}-{m}-{d}",
                     "source": "Agmarknet 2.0 (api.agmarknet.gov.in), all-India price"})
        print(name, price, rows[-1]["arrival_date"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
