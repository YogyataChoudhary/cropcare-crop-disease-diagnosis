"""Mandi prices (TDD §9.4, Data Model §3.3, §6.3, §6.4).

Source decision (phase 4): the data.gov.in Agmarknet resource refused connections when checked
(2026-10-04) and no API key is configured, so prices come from the **Agmarknet 2.0 public API**
(`api.agmarknet.gov.in/v1`, no key, no captcha). Its captcha'd daily report is never used.
That API returns aggregated prices (₹/quintal) per commodity for all-India, per state
(`statewise_price_arrival_sp`, one call for all states) and per district (`marketwise_price_arrival`
with state and district ids, one call per district), not per-market records. So:

- national and state prices are fetched for every commodity;
- district prices are fetched only for districts in use (users' default regions, plots and
  diagnoses of the last 90 days, plus any `extra_regions`), at most `max_districts` per refresh;
- requests are spaced `request_gap_s` (1 s) apart with a browser User-Agent.

The cached payload keeps the TDD shape ("all records for the day"): a list of records with
`state`, `district`, `modal_price`, `arrival_date`; national and state records have
`district = None` (and national `state = None`). `get_price` takes the median of the matching
records, district → state → national, from today's key, then `price_last`, then `prices_seed.csv`.

Fetching never happens inside `get_price` (cache reads only). Nothing here raises.
"""
from __future__ import annotations

import csv
import logging
import statistics
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable

from .cache import get_cached, http_json, put_cached
from .regions import norm_name

log = logging.getLogger("cropcare.services.price")

API_BASE = "https://api.agmarknet.gov.in/v1"
DATA_URL = f"{API_BASE}/dashboard-data/"
FILTERS_URL = f"{API_BASE}/dashboard-filters/"
SOURCE = "Agmarknet 2.0 (api.agmarknet.gov.in)"
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"),
    "Accept": "application/json",
    "Content-Type": "application/json",
}

# crop -> (Agmarknet commodity name, Agmarknet 2.0 commodity id)
COMMODITIES = {"tomato": ("Tomato", 65), "potato": ("Potato", 24), "maize": ("Maize", 4)}

# Agmarknet 2.0 state names -> names used in regions.csv (normalised). District-level
# differences live in district_alias.csv.
STATE_ALIASES = {
    "chattisgarh": "chhattisgarh",
    "keralam": "kerala",
    "pondicherry": "puducherry",
    "nct of delhi": "delhi",
    "andaman and nicobar": "andaman and nicobar islands",
    "dadra and nagar haveli": "dadra and nagar haveli and daman and diu",
    "daman and diu": "dadra and nagar haveli and daman and diu",
}

REFRESH_S = 6 * 3600
LEVELS = ("district", "state", "national")


# ----------------------------------------------------------------------------- helpers

def price_key(commodity: str, day: date) -> str:
    return f"price:{commodity}:{day.isoformat()}"


def last_key(commodity: str) -> str:
    return f"price_last:{commodity}"


def seconds_until_local_midnight(now: datetime | None = None) -> int:
    """TTL for `price:<c>:<date>`: until 23:59:59 local time (Data Model §3.3)."""
    now = now or datetime.now().astimezone()
    end = now.replace(hour=23, minute=59, second=59, microsecond=0)
    return max(60, int((end - now).total_seconds()))


def _num(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def _parse_title_date(title: str) -> str | None:
    """'02 Oct, 2026' -> '2026-10-02'."""
    for fmt in ("%d %b, %Y", "%d %B, %Y", "%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(title.strip(), fmt).date().isoformat()
        except (ValueError, AttributeError):
            continue
    return None


def latest_marketwise_price(resp: dict) -> tuple[float, str] | None:
    """(price, date) of the most recent non-null day in a marketwise_price_arrival response."""
    data = (resp or {}).get("data") or {}
    recs = data.get("records") or []
    if not recs:
        return None
    titles: dict[str, str] = {}
    for grp in data.get("columns") or []:
        for col in grp.get("columns") or []:
            if col.get("key") and col.get("title"):
                titles[col["key"]] = col["title"]
    rec = recs[0]
    for k in ("as_on_price", "one_day_ago_price", "two_day_ago_price"):
        p = _num(rec.get(k))
        d = _parse_title_date(titles.get(k, ""))
        if k == "as_on_price" and d is None and rec.get("reported_date"):
            d = _parse_title_date(rec["reported_date"])
        if p is not None and d is not None:
            return p, d
    return None


def load_aliases(path: Path) -> dict[tuple[str, str], str]:
    """(state, agmarknet district) -> regions.csv district, all normalised."""
    out: dict[tuple[str, str], str] = {}
    try:
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if (r.get("source") or "agmarknet").strip().lower() != "agmarknet":
                    continue
                out[(norm_name(r["state"]), norm_name(r["source_district"]))] = norm_name(
                    r["des_district"])
    except (OSError, KeyError) as exc:
        log.warning("district_alias.csv not loaded: %s", exc)
    return out


def load_seed(path: Path) -> dict[str, dict]:
    """Commodity -> {price, date, source} from prices_seed.csv."""
    out: dict[str, dict] = {}
    try:
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                p = _num(r.get("modal_price_per_quintal"))
                if p is None:
                    continue
                out[r["commodity"].strip()] = {
                    "price": p, "date": (r.get("arrival_date") or "").strip() or None,
                    "source": (r.get("source") or "").strip() or SOURCE}
    except (OSError, KeyError) as exc:
        log.warning("prices_seed.csv not loaded: %s", exc)
    return out


def canon_state(name: str | None) -> str:
    n = norm_name(name)
    return STATE_ALIASES.get(n, n)


# ----------------------------------------------------------------------------- service

class PriceService:
    def __init__(self, data_dir: Path, conn_factory: Callable, *, refresh_s: int = REFRESH_S,
                 request_gap_s: float = 1.0, http_timeout: float = 20.0, max_districts: int = 40,
                 extra_regions: list[dict] | None = None):
        """`data_dir` holds district_alias.csv and prices_seed.csv (server/data).

        `conn_factory()` must return a new sqlite3 connection; the service closes it after use.
        """
        self.data_dir = Path(data_dir)
        self.conn_factory = conn_factory
        self.refresh_s = refresh_s
        self.request_gap_s = request_gap_s
        self.http_timeout = http_timeout
        self.max_districts = max_districts
        self.extra_regions = list(extra_regions or [])
        self.aliases = load_aliases(self.data_dir / "district_alias.csv")
        self.seed = load_seed(self.data_dir / "prices_seed.csv")
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_request = 0.0
        self.last_refresh: dict | None = None

    # -- lifecycle --------------------------------------------------------------------------
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="price-refresh", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        t = self._thread
        if t and t.is_alive():
            t.join(timeout=5)
        self._thread = None

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.refresh_all()
            except Exception:  # noqa: BLE001
                log.exception("price refresh failed")
            if self._stop.wait(self.refresh_s):
                break

    # -- fetching ---------------------------------------------------------------------------
    def _request(self, method: str, url: str, **kw):
        """Polite HTTP: at least `request_gap_s` between calls; None on failure or stop."""
        wait = self.request_gap_s - (time.monotonic() - self._last_request)
        if wait > 0 and self._stop.wait(wait):
            return None
        self._last_request = time.monotonic()
        data = http_json(method, url, headers=HEADERS, timeout=self.http_timeout, **kw)
        if isinstance(data, dict) and data.get("status") in (False, "error"):
            log.debug("agmarknet: %s for %s", data.get("message"), kw.get("json_body"))
            return None
        return data

    def fetch_filters(self) -> dict | None:
        """Agmarknet 2.0 state and district ids (public filter master, no captcha)."""
        data = self._request("GET", FILTERS_URL,
                             params={"dashboard_name": "marketwise_price_arrival"})
        if not isinstance(data, dict) or not isinstance(data.get("data"), dict):
            return None
        d = data["data"]
        states = {s["state_id"]: s["state_name"] for s in d.get("state_data") or []
                  if s.get("state_id") and s["state_id"] < 100000}
        districts = [x for x in d.get("district_data") or [] if x.get("state_id") in states]
        return {"states": states, "districts": districts}

    def _active_regions(self) -> list[dict]:
        """Regions in use, most relevant first (users' default region, plots, recent diagnoses)."""
        out: list[dict] = []
        seen: set[tuple[str, str]] = set()

        def add(state, district):
            k = (norm_name(state), norm_name(district))
            if k not in seen and k[0] and k[1]:
                seen.add(k)
                out.append({"state": state, "district": district})

        for r in self.extra_regions:
            add(r.get("state"), r.get("district"))
        conn = None
        try:
            conn = self.conn_factory()
            since = (date.today() - timedelta(days=90)).isoformat()
            for sql, args in (
                ("SELECT r.state, r.district FROM users u JOIN regions r ON r.id = u.region_id", ()),
                ("SELECT r.state, r.district FROM plots p JOIN regions r ON r.id = p.region_id", ()),
                ("SELECT r.state, r.district FROM diagnoses d JOIN regions r ON r.id = d.region_id "
                 "WHERE d.created_at >= ?", (since,)),
            ):
                try:
                    for row in conn.execute(sql, args).fetchall():
                        add(row[0], row[1])
                except Exception as exc:  # noqa: BLE001 - table may not exist yet
                    log.debug("active regions query skipped: %s", exc)
        except Exception as exc:  # noqa: BLE001
            log.warning("active regions not read: %s", exc)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:  # noqa: BLE001
                    pass
        return out[: self.max_districts]

    def _district_ids(self, filters: dict, regions: list[dict]) -> list[tuple[int, int, str, str]]:
        """Map regions (regions.csv names) to (state_id, district_id, agm_state, agm_district)."""
        sources: dict[tuple[str, str], list[str]] = {}
        for (s, src), des in self.aliases.items():
            sources.setdefault((s, des), []).append(src)
        by_name: dict[tuple[str, str], tuple[int, int, str, str]] = {}
        for x in filters["districts"]:
            st = filters["states"][x["state_id"]]
            by_name[(canon_state(st), norm_name(x["district_name"]))] = (
                x["state_id"], x["id"], st, x["district_name"])
        out = []
        for r in regions:
            s, d = norm_name(r["state"]), norm_name(r["district"])
            # one region can have several Agmarknet districts (e.g. a renamed duplicate)
            for name in [d] + sources.get((s, d), []):
                hit = by_name.get((s, name))
                if hit and hit not in out:
                    out.append(hit)
        return out

    def fetch_commodity(self, commodity: str, cid: int, today: date, filters: dict | None,
                        districts: list[tuple[int, int, str, str]]) -> dict | None:
        """One day's records for a commodity, or None if the national call fails."""
        body = {"dashboard": "marketwise_price_arrival", "date": today.isoformat(),
                "commodity": [cid], "format": "json"}
        nat = latest_marketwise_price(self._request("POST", DATA_URL, json_body=body))
        if nat is None:
            return None
        records = [{"state": None, "district": None, "market": None,
                    "modal_price": nat[0], "arrival_date": nat[1]}]
        # all states in one call, for the latest day with an all-India price
        sbody = {"dashboard": "statewise_price_arrival_sp", "from_date": nat[1],
                 "to_date": nat[1], "commodity": [cid], "limit": 100, "format": "json"}
        sresp = self._request("POST", DATA_URL, json_body=sbody)
        for rec in ((sresp or {}).get("data") or {}).get("records") or []:
            p = _num(rec.get("as_on"))
            if p is not None and rec.get("state_name"):
                records.append({"state": rec["state_name"], "district": None, "market": None,
                                "modal_price": p, "arrival_date": nat[1]})
        for sid, did, sname, dname in districts:
            if self._stop.is_set():
                break
            dbody = {"dashboard": "marketwise_price_arrival", "date": today.isoformat(),
                     "commodity": [cid], "state": sid, "district": [did], "format": "json"}
            got = latest_marketwise_price(self._request("POST", DATA_URL, json_body=dbody))
            if got is not None:
                records.append({"state": sname, "district": dname, "market": None,
                                "modal_price": got[0], "arrival_date": got[1]})
        return {"commodity": commodity, "fetched_at": datetime.now().astimezone().isoformat(
            timespec="seconds"), "source": SOURCE, "records": records}

    def refresh_all(self, today: date | None = None) -> dict:
        """Fetch all 3 commodities and store them; returns {commodity: n_records or None}."""
        today = today or date.today()
        summary: dict[str, int | None] = {}
        filters = self.fetch_filters()
        districts = self._district_ids(filters, self._active_regions()) if filters else []
        for crop, (commodity, cid) in COMMODITIES.items():
            if self._stop.is_set():
                break
            try:
                payload = self.fetch_commodity(commodity, cid, today, filters, districts)
            except Exception:  # noqa: BLE001
                log.exception("price fetch failed for %s", commodity)
                payload = None
            summary[commodity] = len(payload["records"]) if payload else None
            if payload:
                self._store(commodity, today, payload)
        self.last_refresh = {"at": datetime.now().astimezone().isoformat(timespec="seconds"),
                             "records": summary}
        log.info("price refresh: %s", summary)
        return summary

    def _store(self, commodity: str, today: date, payload: dict) -> None:
        conn = None
        try:
            conn = self.conn_factory()
            put_cached(conn, price_key(commodity, today), payload, seconds_until_local_midnight())
            put_cached(conn, last_key(commodity), payload, None)
        except Exception as exc:  # noqa: BLE001
            log.warning("price store failed: %s", exc)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:  # noqa: BLE001
                    pass

    # -- lookup -----------------------------------------------------------------------------
    def _canon_district(self, state_c: str, district: str | None) -> str:
        d = norm_name(district)
        return self.aliases.get((state_c, d), d)

    def match(self, payload: dict, region: dict | None) -> dict | None:
        """Median price at the most specific level available for the region."""
        recs = [r for r in (payload or {}).get("records") or [] if _num(r.get("modal_price"))]
        if not recs:
            return None
        levels: list[tuple[str, list[dict]]] = []
        if region and region.get("state"):
            rs = norm_name(region["state"])
            in_state = [r for r in recs if r.get("state") and canon_state(r["state"]) == rs]
            if region.get("district"):
                rd = norm_name(region["district"])
                levels.append(("district", [r for r in in_state if r.get("district")
                                            and self._canon_district(rs, r["district"]) == rd]))
            state_rows = [r for r in in_state if not r.get("district")]
            levels.append(("state", state_rows or [r for r in in_state if r.get("district")]))
        nat_rows = [r for r in recs if not r.get("state")]
        levels.append(("national", nat_rows or recs))
        for level, rows in levels:
            if rows:
                return {
                    "price_per_quintal": int(round(statistics.median(
                        float(r["modal_price"]) for r in rows))),
                    "price_level": level,
                    "price_date": max(str(r.get("arrival_date") or "") for r in rows) or None,
                    "price_is_seed": False,
                    "price_source": payload.get("source") or SOURCE,
                }
        return None

    def get_price(self, crop: str, region: dict | None) -> dict | None:
        """Price for an impact estimate: {price_per_quintal, price_level, price_date,
        price_is_seed, price_source}, or None if the crop is unknown and no seed exists."""
        try:
            crop_l = norm_name(crop)
            commodity = COMMODITIES.get(crop_l, (crop.strip().title() if crop else "", 0))[0]
            if crop_l not in COMMODITIES and commodity not in {c for c, _ in COMMODITIES.values()}:
                return None
            conn = None
            try:
                conn = self.conn_factory()
                for key in (price_key(commodity, date.today()), last_key(commodity)):
                    got = self.match(get_cached(conn, key), region)
                    if got:
                        return got
            except Exception as exc:  # noqa: BLE001
                log.warning("price cache read failed: %s", exc)
            finally:
                if conn is not None:
                    try:
                        conn.close()
                    except Exception:  # noqa: BLE001
                        pass
            seed = self.seed.get(commodity)
            if seed:
                return {"price_per_quintal": int(round(seed["price"])),
                        "price_level": "national", "price_date": seed["date"],
                        "price_is_seed": True, "price_source": seed["source"]}
            return None
        except Exception:  # noqa: BLE001
            log.exception("get_price failed")
            return None
