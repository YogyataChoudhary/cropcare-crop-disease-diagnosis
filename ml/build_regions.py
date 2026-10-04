"""Build server/data/regions.csv, regions_unresolved.csv and district_alias.csv (TDD §9.3, §9.4;
Data Model §6.1, §6.4; doc 06 phase 4 steps 3 and 7).

District list
-------------
TDD §9.3 takes the (state, district) pairs of the latest crop year of the DES APY export. On
2026-10-04 data.desagri.gov.in and aps.dac.gov.in did not accept connections, and the dataful.in
mirrors need a signed-in account. So the district list comes from the **Agmarknet 2.0 public
district master** (`GET api.agmarknet.gov.in/v1/dashboard-filters/?dashboard_name=
marketwise_price_arrival`, MoA&FW, no key, no captcha), the same list the price service uses.

Its names are Agmarknet spellings, some stale or misspelt. They are cleaned by hand below:
- `STATE_NAMES`: Agmarknet state -> official state/UT name.
- `RENAMES`: Agmarknet district -> official district name (also written to district_alias.csv so
  Agmarknet price records still match the region).
- `EXCLUDE`: entries that are not current districts (cities, markets, renamed or abolished
  districts). Those that duplicate a kept district are written to district_alias.csv as well.

Centroids
---------
Nominatim (OpenStreetMap), `"<district> district, <state>, India"`, 1 request per second, a
project User-Agent, responses cached in `data/external/nominatim_cache.sqlite` under
`nominatim:<state>:<district>` (Data Model §3.3; variant queries add a suffix). Free-text search
also matches banks, roads and peaks ("State Bank of India"), so a result is accepted only if it
lies in the right state AND is either a district boundary whose name matches (fuzzy) the district
or one of its `OSM_NAMES`; failing that, a town or city of the same name (the headquarters);
failing that, a place whose address names the district. Queries
tried in order: `"<district> district, <state>, India"`, `"<district>, <state>, India"`, then a
structured (county, state) search and `"<name> district, <state>"` for each name. Pairs that still
fail go to `regions_unresolved.csv`; `MANUAL` holds centroids placed by hand from OpenStreetMap.

Run from ml/: `../.venv/bin/python build_regions.py` (about 15 minutes cold, seconds when cached).
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sqlite3
import sys
import time
from difflib import SequenceMatcher
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "data" / "external"
SERVER_DATA = ROOT / "server" / "data"
AGM_FILTERS = EXT / "agmarknet" / "filters.json"
NOMINATIM_DB = EXT / "nominatim_cache.sqlite"

AGM_FILTERS_URL = ("https://api.agmarknet.gov.in/v1/dashboard-filters/"
                   "?dashboard_name=marketwise_price_arrival")
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
NOMINATIM_UA = "CropCare-academic-sample/0.1 (district centroids; ml/build_regions.py)"
BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")

# Agmarknet state name -> official state / UT name used in regions.csv
STATE_NAMES = {
    "Andaman and Nicobar": "Andaman and Nicobar Islands",
    "Chattisgarh": "Chhattisgarh",
    "Keralam": "Kerala",
    "Pondicherry": "Puducherry",
    "NCT of Delhi": "Delhi",
    "Dadra and Nagar Haveli": "Dadra and Nagar Haveli and Daman and Diu",
    "Daman and Diu": "Dadra and Nagar Haveli and Daman and Diu",
}

# (Agmarknet state, Agmarknet district) -> official district name
RENAMES = {
    ("Andhra Pradesh", "Anakapally"): "Anakapalli",
    ("Andhra Pradesh", "Chittor"): "Chittoor",
    ("Andhra Pradesh", "Dr.B.R.A.Konaseema"): "Dr. B.R. Ambedkar Konaseema",
    ("Andhra Pradesh", "SPSR Nellore"): "Sri Potti Sriramulu Nellore",
    ("Andhra Pradesh", "Tirupathi"): "Tirupati",
    ("Andhra Pradesh", "Vijayanagaram"): "Vizianagaram",
    ("Arunachal Pradesh", "Papum Pore"): "Papum Pare",
    ("Assam", "North Cachar Hills"): "Dima Hasao",
    ("Assam", "Sibsagar"): "Sivasagar",
    ("Bihar", "East Champaran/ Motihari"): "East Champaran",
    ("Bihar", "Gopalgang"): "Gopalganj",
    ("Bihar", "Kaimur/Bhabhua"): "Kaimur",
    ("Bihar", "Kaithar"): "Katihar",
    ("Bihar", "Luckeesarai"): "Lakhisarai",
    ("Bihar", "Munghair"): "Munger",
    ("Bihar", "Purnea"): "Purnia",
    ("Bihar", "West Chambaran"): "West Champaran",
    ("Dadra and Nagar Haveli", "Dadra & Nagar Haveli"): "Dadra and Nagar Haveli",
    ("Gujarat", "Banaskanth"): "Banaskantha",
    ("Gujarat", "Junagarh"): "Junagadh",
    ("Gujarat", "Panchmahals"): "Panchmahal",
    ("Gujarat", "Vadodara(Baroda)"): "Vadodara",
    ("Haryana", "Gurgaon"): "Gurugram",
    ("Haryana", "Hissar"): "Hisar",
    ("Haryana", "Jhajar"): "Jhajjar",
    ("Haryana", "Mahendragarh-Narnaul"): "Mahendragarh",
    ("Haryana", "Mewat"): "Nuh",
    ("Haryana", "Yamuna Nagar"): "Yamunanagar",
    ("Himachal Pradesh", "Kinnaur (At Kalpa)"): "Kinnaur",
    ("Himachal Pradesh", "Lahul & Spiti"): "Lahaul and Spiti",
    ("Himachal Pradesh", "Sirmore"): "Sirmaur",
    ("Jharkhand", "Deogarh"): "Deoghar",
    ("Jharkhand", "Sahebgang"): "Sahebganj",
    ("Jharkhand", "Saraikela(Kharsanwa)"): "Seraikela Kharsawan",
    ("Jharkhand", "West Singbhum"): "West Singhbhum",
    ("Karnataka", "Bellary"): "Ballari",
    ("Karnataka", "Bengaluru"): "Bengaluru Urban",
    ("Keralam", "Kasargod"): "Kasaragod",
    ("Keralam", "Kozhikode(Calicut)"): "Kozhikode",
    ("Keralam", "Palakad"): "Palakkad",
    ("Keralam", "Thirssur"): "Thrissur",
    ("Lakshadweep", "Kavaratti"): "Lakshadweep",
    ("Madhya Pradesh", "Anupur"): "Anuppur",
    ("Madhya Pradesh", "Badwani"): "Barwani",
    ("Madhya Pradesh", "Shehdol"): "Shahdol",
    ("Madhya Pradesh", "Singroli"): "Singrauli",
    ("Madhya Pradesh", "Niwadi"): "Niwari",
    ("Madhya Pradesh", "Umariya"): "Umaria",
    ("Maharashtra", "Amarawati"): "Amravati",
    ("Maharashtra", "Chattrapati Sambhajinagar"): "Chhatrapati Sambhajinagar",
    ("Meghalaya", "Nongpoh (R-Bhoi)"): "Ri-Bhoi",
    ("Mizoram", "Lungli"): "Lunglei",
    ("Mizoram", "Saiha"): "Siaha",
    ("Nagaland", "Tsemenyu"): "Tseminyu",
    ("Odisha", "Bolangir"): "Balangir",
    ("Odisha", "Khurda"): "Khordha",
    ("Odisha", "Mayurbhanja"): "Mayurbhanj",
    ("Odisha", "Nowarangpur"): "Nabarangpur",
    ("Odisha", "Sonepur"): "Subarnapur",
    ("Odisha", "Sundergarh"): "Sundargarh",
    ("Pondicherry", "Pondicherry"): "Puducherry",
    ("Punjab", "Bhatinda"): "Bathinda",
    ("Punjab", "Fatehgarh"): "Fatehgarh Sahib",
    ("Punjab", "Ferozpur"): "Firozpur",
    ("Punjab", "Muktsar"): "Sri Muktsar Sahib",
    ("Punjab", "Nawanshahr"): "Shaheed Bhagat Singh Nagar",
    ("Punjab", "Ropar (Rupnagar)"): "Rupnagar",
    ("Punjab", "Tarntaran"): "Tarn Taran",
    ("Rajasthan", "Deedwana Kuchaman"): "Didwana-Kuchaman",
    ("Rajasthan", "Ganganagar"): "Sri Ganganagar",
    ("Rajasthan", "Kotputli- Behror"): "Kotputli-Behror",
    ("Rajasthan", "Swai Madhopur"): "Sawai Madhopur",
    ("Sikkim", "East"): "Gangtok",  # Sikkim districts renamed in 2021
    ("Sikkim", "North Sikkim (Mangan)"): "Mangan",
    ("Sikkim", "South Sikkim (Namchi)"): "Namchi",
    ("Sikkim", "West Sikkim (Gyalsing)"): "Gyalshing",
    ("Tamil Nadu", "Kallakuruchi"): "Kallakurichi",
    ("Tamil Nadu", "Kancheepuram"): "Kanchipuram",
    ("Tamil Nadu", "Nagercoil (Kannyiakumari)"): "Kanyakumari",
    ("Tamil Nadu", "Thiruchirappalli"): "Tiruchirappalli",
    ("Tamil Nadu", "Thirunelveli"): "Tirunelveli",
    ("Tamil Nadu", "Thirupathur"): "Tirupathur",
    ("Tamil Nadu", "Thirupur"): "Tiruppur",
    ("Tamil Nadu", "Thiruvannamalai"): "Tiruvannamalai",
    ("Tamil Nadu", "Thiruvarur"): "Tiruvarur",
    ("Tamil Nadu", "Thiruvellore"): "Tiruvallur",
    ("Tamil Nadu", "Tuticorin"): "Thoothukudi",
    ("Telangana", "Asifabad"): "Kumuram Bheem Asifabad",
    ("Telangana", "Bhupalapally"): "Jayashankar Bhupalpally",
    ("Telangana", "Mahbubnagar"): "Mahabubnagar",
    ("Tripura", "Unokoti"): "Unakoti",
    ("Tripura", "West District"): "West Tripura",
    ("Uttar Pradesh", "Ambedkarnagar"): "Ambedkar Nagar",
    ("Uttar Pradesh", "Badaun"): "Budaun",
    ("Uttar Pradesh", "Bhadohi(Sant Ravi Nagar)"): "Bhadohi",
    ("Uttar Pradesh", "Bulandshahar"): "Bulandshahr",
    ("Uttar Pradesh", "Chitrakut"): "Chitrakoot",
    ("Uttar Pradesh", "Farukhabad"): "Farrukhabad",
    ("Uttar Pradesh", "Gautam Budh Nagar"): "Gautam Buddha Nagar",
    ("Uttar Pradesh", "Jalaun (Orai)"): "Jalaun",
    ("Uttar Pradesh", "Kannuj"): "Kannauj",
    ("Uttar Pradesh", "Kanpur"): "Kanpur Nagar",
    ("Uttar Pradesh", "Khiri (Lakhimpur)"): "Lakhimpur Kheri",
    ("Uttar Pradesh", "Mau(Maunathbhanjan)"): "Mau",
    ("Uttar Pradesh", "Pillibhit"): "Pilibhit",
    ("Uttar Pradesh", "Raebarelli"): "Rae Bareli",
    ("Uttarakhand", "Chamoli (Gopeshwar)"): "Chamoli",
    ("Uttarakhand", "Dehradoon"): "Dehradun",
    ("Uttarakhand", "Garhwal (Pauri)"): "Pauri Garhwal",
    ("Uttarakhand", "Nanital"): "Nainital",
    ("Uttarakhand", "Udhamsinghnagar"): "Udham Singh Nagar",
    ("West Bengal", "Coochbehar"): "Cooch Behar",
    ("West Bengal", "Medinipur(E)"): "Purba Medinipur",
    ("West Bengal", "Medinipur(W)"): "Paschim Medinipur",
    ("West Bengal", "Puruliya"): "Purulia",
    ("West Bengal", "Sounth 24 Parganas"): "South 24 Parganas",
}

# (Agmarknet state, Agmarknet district) -> (reason, kept official district it duplicates or None)
EXCLUDE = {
    ("Assam", "Mangaldoi"): ("town, HQ of Darrang", "Darrang"),
    ("Assam", "Sribhumi"): ("new name of Karimganj, no markets listed", "Karimganj"),
    ("Bihar", "Chhapra"): ("town, HQ of Saran", "Saran"),
    ("Chattisgarh", "Jagdalpur"): ("town, HQ of Bastar", "Bastar"),
    ("Chattisgarh", "Kawardha"): ("old name of Kabirdham", "Kabirdham"),
    ("Chattisgarh", "North Bastar"): ("old name of Kanker", "Kanker"),
    ("Dadra and Nagar Haveli", "Silvassa"): ("town, HQ of Dadra and Nagar Haveli",
                                             "Dadra and Nagar Haveli"),
    ("Gujarat", "The Dangs"): ("duplicate of Dang", "Dang"),
    ("Himachal Pradesh", "Kangra (At Dharmashala)"): ("duplicate of Kangra", "Kangra"),
    ("Keralam", "Alleppey"): ("old name of Alappuzha", "Alappuzha"),
    ("Keralam", "Calicut"): ("old name of Kozhikode", "Kozhikode"),
    ("Karnataka", "Ramanagar"): ("renamed Bengaluru South (2025)", "Bengaluru South"),
    ("Maharashtra", "Bandra(E)"): ("market locality in Mumbai", "Mumbai"),
    ("Maharashtra", "Murum"): ("town in Dharashiv", "Dharashiv"),
    ("Maharashtra", "Osmanabad"): ("old name of Dharashiv", "Dharashiv"),
    ("Odisha", "Berhampur"): ("city in Ganjam", "Ganjam"),
    ("Odisha", "Bhubaneswar"): ("city in Khordha", "Khordha"),
    ("Odisha", "Rourkela"): ("city in Sundargarh", "Sundargarh"),
    ("Rajasthan", "Anupgarh"): ("district abolished Dec 2024", None),
    ("Rajasthan", "Dudu"): ("district abolished Dec 2024", None),
    ("Rajasthan", "Gangapur City"): ("district abolished Dec 2024", None),
    ("Rajasthan", "Jaipur Rural"): ("district abolished Dec 2024", None),
    ("Rajasthan", "Jodhpur Rural"): ("district abolished Dec 2024", None),
    ("Rajasthan", "Kekri"): ("district abolished Dec 2024", None),
    ("Rajasthan", "Neem Ka Thana"): ("district abolished Dec 2024", None),
    ("Rajasthan", "Sanchore"): ("district abolished Dec 2024", None),
    ("Rajasthan", "Shahpura"): ("district abolished Dec 2024", None),
    ("Rajasthan", "Jhafarapatan"): ("town (Jhalrapatan) in Jhalawar", "Jhalawar"),
    ("Uttar Pradesh", "Lakhimpur"): ("duplicate of Lakhimpur Kheri", "Lakhimpur Kheri"),
    ("Uttar Pradesh", "Oraya"): ("duplicate of Auraiya", "Auraiya"),
    ("Uttarakhand", "Haldwani"): ("city in Nainital", "Nainital"),
    ("West Bengal", "Burdwan"): ("split into Purba and Paschim Bardhaman (2017)", None),
}

# Districts Agmarknet still lists under Jammu and Kashmir that belong to Ladakh (UT since 2019).
STATE_OVERRIDES = {
    ("Jammu and Kashmir", "Leh"): "Ladakh",
    ("Jammu and Kashmir", "Kargil"): "Ladakh",
}

# Centroids placed by hand from OpenStreetMap for pairs Nominatim could not resolve:
# (state, district) -> (lat, lon, note). Filled after the first run (see regions_unresolved.csv).
MANUAL: dict[tuple[str, str], tuple[float, float, str]] = {
    ("Delhi", "Delhi"): (28.6139, 77.2090, "NCT of Delhi, centre (OSM node New Delhi)"),
    ("Maharashtra", "Mumbai"): (19.0760, 72.8777, "Mumbai, centre (OSM node Mumbai)"),
}

# Other names OpenStreetMap uses for a district (tried after the regions.csv name).
OSM_NAMES: dict[tuple[str, str], list[str]] = {
    ("Andhra Pradesh", "Ananthapuramu"): ["Anantapur", "Anantapuramu"],
    ("Arunachal Pradesh", "Kurung Kummey"): ["Kurung Kumey"],
    ("Assam", "Morigaon"): ["Marigaon"],
    ("Chhattisgarh", "Gourela Pendra Marwahi"): ["Gaurela-Pendra-Marwahi",
                                                 "Gaurella Pendra Marwahi"],
    ("Chhattisgarh", "Janjgeer-Champa"): ["Janjgir-Champa", "Janjgir Champa"],
    ("Chhattisgarh", "Manendragarh Chirmiri Bhartpur"): ["Manendragarh-Chirmiri-Bharatpur",
                                                         "Manendragarh"],
    ("Chhattisgarh", "Mohla Manpur Ambagarh Chouki"): ["Mohla-Manpur-Ambagarh Chowki",
                                                       "Mohla-Manpur-Chowki"],
    ("Gujarat", "Kachchh"): ["Kutch"],
    ("Gujarat", "Mehsana"): ["Mahesana"],
    ("Haryana", "Gurugram"): ["Gurgaon"],
    ("Jammu and Kashmir", "Bandipora"): ["Bandipore"],
    ("Karnataka", "Bengaluru Rural"): ["Bengaluru North", "Bangalore Rural"],
    ("Karnataka", "Bengaluru South"): ["Ramanagara", "Ramanagar"],
    ("Karnataka", "Bengaluru Urban"): ["Bangalore Urban", "Bangalore"],
    ("Karnataka", "Davangere"): ["Davanagere"],

    ("Mizoram", "Siaha"): ["Saiha"],
    ("Odisha", "Balasore"): ["Baleshwar"],
    ("Odisha", "Deogarh"): ["Debagarh"],
    ("Odisha", "Jagatsinghpur"): ["Jagatsinghapur"],
    ("Odisha", "Nabarangpur"): ["Nabarangapur"],
    ("Punjab", "Mohali"): ["Sahibzada Ajit Singh Nagar", "SAS Nagar"],
    ("Rajasthan", "Dholpur"): ["Dhaulpur"],
    ("Tamil Nadu", "Sivaganga"): ["Sivagangai"],
    ("Tamil Nadu", "Tirupathur"): ["Tirupattur"],
    ("Tamil Nadu", "Tiruvallur"): ["Thiruvallur"],
    ("Tamil Nadu", "Tiruvarur"): ["Thiruvarur"],
    ("Tamil Nadu", "Villupuram"): ["Viluppuram"],
    ("Telangana", "Rajanna Siricilla"): ["Rajanna Sircilla"],
    ("Tripura", "Sepahijala"): ["Sipahijala"],
    ("Uttar Pradesh", "Bhadohi"): ["Sant Ravidas Nagar"],
    ("Uttar Pradesh", "Shravasti"): ["Sharavasti"],
    ("West Bengal", "Malda"): ["Maldah"],
}

# Rough bounding boxes (lat_min, lat_max, lon_min, lon_max) for a sanity check of small UTs
# whose Nominatim results often lack a state field.
INDIA_BBOX = (6.0, 37.6, 68.0, 97.5)


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("\xa0", " ").strip()).lower()


def load_filters(refresh: bool) -> dict:
    if refresh or not AGM_FILTERS.exists():
        AGM_FILTERS.parent.mkdir(parents=True, exist_ok=True)
        r = httpx.get(AGM_FILTERS_URL, headers={"User-Agent": BROWSER_UA}, timeout=60)
        r.raise_for_status()
        AGM_FILTERS.write_text(r.text)
    return json.loads(AGM_FILTERS.read_text())["data"]


def district_pairs(data: dict):
    """Yield (agm_state, agm_district, state, district, n_markets) for kept districts and
    collect excluded ones."""
    states = {s["state_id"]: s["state_name"] for s in data["state_data"] if s["state_id"] < 100000}
    markets: dict[int, int] = {}
    for m in data["market_data"]:
        if m.get("district_id"):
            markets[m["district_id"]] = markets.get(m["district_id"], 0) + 1
    kept, excluded = [], []
    for x in data["district_data"]:
        if x.get("state_id") not in states:
            continue
        agm_state = states[x["state_id"]]
        agm_dist = re.sub(r"\s+", " ", x["district_name"].replace("\xa0", " ")).strip()
        key = (agm_state, agm_dist)
        n = markets.get(x["id"], 0)
        if key in EXCLUDE:
            excluded.append((agm_state, agm_dist, *EXCLUDE[key], n))
            continue
        state = STATE_OVERRIDES.get(key) or STATE_NAMES.get(agm_state, agm_state)
        district = RENAMES.get(key, agm_dist)
        kept.append((agm_state, agm_dist, state, district, n))
    return kept, excluded


# ----------------------------------------------------------------------------- Nominatim

class Geocoder:
    def __init__(self, db_path: Path, gap_s: float = 1.1):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path)
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS api_cache (key TEXT PRIMARY KEY, value_json TEXT NOT NULL, "
            "fetched_at TEXT NOT NULL, expires_at TEXT NOT NULL)")
        self.gap_s = gap_s
        self.last = 0.0
        self.client = httpx.Client(headers={"User-Agent": NOMINATIM_UA,
                                            "Accept-Language": "en"}, timeout=30)
        self.requests = 0

    def search(self, params: dict, cache_key: str) -> list:
        """Nominatim search with `params` (free-text `q` or structured fields), cached forever."""
        row = self.conn.execute("SELECT value_json FROM api_cache WHERE key = ?",
                                (cache_key,)).fetchone()
        if row:
            return json.loads(row[0])
        for attempt in range(3):
            wait = self.gap_s - (time.monotonic() - self.last)
            if wait > 0:
                time.sleep(wait)
            self.last = time.monotonic()
            try:
                r = self.client.get(NOMINATIM_URL, params={
                    **params, "format": "jsonv2", "addressdetails": 1, "limit": 5,
                    "countrycodes": "in"})
                self.requests += 1
                if r.status_code == 429:
                    time.sleep(30)
                    continue
                r.raise_for_status()
                res = r.json()
                break
            except (httpx.HTTPError, ValueError) as exc:
                print(f"  nominatim error ({exc.__class__.__name__}) for {params}; retrying",
                      file=sys.stderr)
                time.sleep(5 * (attempt + 1))
        else:
            return []  # not cached, retried next run
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.conn.execute("INSERT OR REPLACE INTO api_cache VALUES (?, ?, ?, ?)",
                          (cache_key, json.dumps(res), now, "9999-12-31T23:59:59Z"))
        self.conn.commit()
        return res


STATE_MATCH_EXTRA = {
    "delhi": {"delhi", "national capital territory of delhi"},
    "dadra and nagar haveli and daman and diu": {"dadra and nagar haveli and daman and diu",
                                                 "dadra and nagar haveli", "daman and diu"},
    "andaman and nicobar islands": {"andaman and nicobar islands", "andaman and nicobar"},
    "puducherry": {"puducherry", "pondicherry"},
}
DISTRICT_TYPES = {"state_district", "county", "district"}


def simplify(s: str) -> str:
    s = re.sub(r"\bdistrict\b", "", norm(s))
    return re.sub(r"[^a-z0-9]", "", s)


def similar(a: str, b: str) -> bool:
    a, b = simplify(a), simplify(b)
    if not a or not b:
        return False
    return a == b or (min(len(a), len(b)) >= 4 and (a in b or b in a)) or \
        SequenceMatcher(None, a, b).ratio() >= 0.8


def in_state(r: dict, state: str) -> bool:
    want = STATE_MATCH_EXTRA.get(norm(state), {norm(state)})
    addr = r.get("address") or {}
    st = norm(addr.get("state") or addr.get("territory") or "")
    try:
        lat, lon = float(r["lat"]), float(r["lon"])
    except (KeyError, TypeError, ValueError):
        return False
    if not (INDIA_BBOX[0] <= lat <= INDIA_BBOX[1] and INDIA_BBOX[2] <= lon <= INDIA_BBOX[3]):
        return False
    return st in want or (not st and any(w in norm(r.get("display_name", "")) for w in want))


def is_district_hit(r: dict, names: list[str]) -> bool:
    """A district boundary whose name matches."""
    return r.get("addresstype") in DISTRICT_TYPES and any(
        similar(r.get("name") or "", n) for n in names)


def is_inside_hit(r: dict, names: list[str]) -> bool:
    """Any place whose address says it lies in the named district."""
    addr = r.get("address") or {}
    parent = addr.get("state_district") or addr.get("county") or ""
    return any(similar(parent, n) for n in names)


def queries(state: str, district: str, names: list[str]):
    """(cache key, params) in order; the first two are the TDD §9.3 free-text forms."""
    yield f"nominatim:{state}:{district}", {"q": f"{district} district, {state}, India"}
    yield f"nominatim:{state}:{district}:plain", {"q": f"{district}, {state}, India"}
    for n in names:
        yield f"nominatim:{state}:{district}:struct:{n}", {
            "county": n, "state": state, "country": "India"}
        yield f"nominatim:{state}:{district}:noindia:{n}", {"q": f"{n} district, {state}"}


def is_hq_town(r: dict, names: list[str]) -> bool:
    """A town or city with the district's name (the district headquarters in these cases)."""
    return r.get("addresstype") in HQ_TYPES and any(similar(r.get("name") or "", n)
                                                    for n in names)


HQ_TYPES = {"city", "town", "municipality", "city_district"}


def geocode(geo: Geocoder, state: str, district: str) -> tuple[dict | None, str]:
    """(hit, how), in order of preference: a district boundary with a matching name; a town or
    city of the same name (headquarters, where OSM has no district boundary); a place whose
    address names the district."""
    names = [district] + OSM_NAMES.get((state, district), [])
    hq = inside = None
    for key, params in queries(state, district, names):
        res = [r for r in geo.search(params, key) if in_state(r, state)]
        for r in res:
            if is_district_hit(r, names):
                return r, "district boundary"
        hq = hq or next((r for r in res if is_hq_town(r, names)), None)
        inside = inside or next((r for r in res if is_inside_hit(r, names)), None)
    if hq is not None:
        return hq, "headquarters town"
    if inside is not None:
        return inside, "place inside district"
    return None, ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--refresh-filters", action="store_true",
                    help="re-download the Agmarknet district master")
    ap.add_argument("--limit", type=int, default=0, help="geocode only the first N (testing)")
    args = ap.parse_args()

    data = load_filters(args.refresh_filters)
    kept, excluded = district_pairs(data)
    if args.limit:
        kept = kept[: args.limit]
    seen: dict[tuple[str, str], tuple] = {}
    for k in kept:
        seen.setdefault((norm(k[2]), norm(k[3])), k)
    print(f"{len(kept)} districts kept ({len(seen)} unique), {len(excluded)} excluded")

    geo = Geocoder(NOMINATIM_DB)
    regions, unresolved = [], []
    methods: dict[str, int] = {"manual": 0}
    for i, (agm_state, agm_dist, state, district, n) in enumerate(seen.values(), 1):
        if (state, district) in MANUAL:
            lat, lon, note = MANUAL[(state, district)]
            regions.append({"state": state, "district": district, "lat": lat, "lon": lon})
            methods["manual"] += 1
            continue
        hit, how = geocode(geo, state, district)
        methods[how or "unresolved"] = methods.get(how or "unresolved", 0) + 1
        if hit is None:
            unresolved.append({"state": state, "district": district,
                               "agmarknet_name": agm_dist, "markets": n,
                               "reason": "no matching Nominatim result in the state"})
            print(f"  [{i}] UNRESOLVED {state} / {district}")
            continue
        regions.append({"state": state, "district": district,
                        "lat": round(float(hit["lat"]), 4), "lon": round(float(hit["lon"]), 4)})
        if i % 50 == 0:
            print(f"  [{i}/{len(seen)}] {state} / {district} -> {hit.get('display_name')[:70]}"
                  f" ({geo.requests} requests)")

    regions.sort(key=lambda r: (norm(r["state"]), norm(r["district"])))
    SERVER_DATA.mkdir(parents=True, exist_ok=True)
    with open(SERVER_DATA / "regions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["state", "district", "lat", "lon"])
        w.writeheader()
        w.writerows(regions)
    with open(SERVER_DATA / "regions_unresolved.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["state", "district", "agmarknet_name", "markets",
                                          "reason"])
        w.writeheader()
        w.writerows(unresolved)
        for agm_state, agm_dist, reason, dup, n in sorted(excluded):
            w.writerow({"state": STATE_NAMES.get(agm_state, agm_state), "district": agm_dist,
                        "agmarknet_name": agm_dist, "markets": n,
                        "reason": f"excluded: {reason}"})

    # district_alias.csv: Agmarknet name -> regions.csv name, for every difference
    placed = {(norm(r["state"]), norm(r["district"])) for r in regions}
    aliases = []
    for agm_state, agm_dist, state, district, n in kept:
        if norm(agm_dist) != norm(district) and (norm(state), norm(district)) in placed:
            aliases.append({"source": "agmarknet", "state": state, "source_district": agm_dist,
                            "des_district": district})
    for agm_state, agm_dist, reason, dup, n in excluded:
        state = STATE_NAMES.get(agm_state, agm_state)
        if dup and (norm(state), norm(dup)) in placed:
            aliases.append({"source": "agmarknet", "state": state, "source_district": agm_dist,
                            "des_district": dup})
    aliases.sort(key=lambda a: (a["state"], a["source_district"]))
    with open(SERVER_DATA / "district_alias.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["source", "state", "source_district", "des_district"])
        w.writeheader()
        w.writerows(aliases)

    # join check: every Agmarknet district with markets must reach a region (TDD §9.4)
    unmatched = [(s, d) for s, d, st, dd, n in kept
                 if n > 0 and (norm(st), norm(dd)) not in placed]
    print(f"placement: {methods}")
    print(f"regions.csv: {len(regions)}; unresolved: {len(unresolved)}; "
          f"aliases: {len(aliases)}; Nominatim requests: {geo.requests}")
    if unmatched:
        print(f"Agmarknet districts with markets but no region: {unmatched}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
