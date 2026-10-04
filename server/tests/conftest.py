import os
import sys
from pathlib import Path

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# ---------------------------------------------------------------------------------------------------------------
# API test fixtures (agent A). Nothing here is autouse: pipeline and service tests are unaffected.
# The API runs on the fake pipeline, a fake KB, fake regions and a fake price service; weather and soil are
# patched so no test touches the network.
# ---------------------------------------------------------------------------------------------------------------
import importlib  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402
import types  # noqa: E402

import pytest  # noqa: E402

SERVER = Path(__file__).resolve().parents[1]
FIXTURES = SERVER / "tests" / "fixtures"

REGIONS = [
    ("Karnataka", "Kolar", 13.1360, 78.1290), ("Karnataka", "Hassan", 13.0072, 76.0960),
    ("Uttar Pradesh", "Agra", 27.1767, 78.0081), ("Uttar Pradesh", "Farrukhabad", 27.3826, 79.5940),
    ("Maharashtra", "Pune", 18.5204, 73.8567), ("Maharashtra", "Nashik", 19.9975, 73.7898),
    ("Punjab", "Jalandhar", 31.3260, 75.5762), ("Punjab", "Hoshiarpur", 31.5143, 75.9115),
]

# yield_baselines.csv rows for the impact tests (03 Data Model 6.2)
BASELINES = """crop,level,state,district,yield_kg_ha,years,source
potato,district,Karnataka,Hassan,18450,2018-19 to 2022-23,"DES APY, data.desagri.gov.in"
potato,state,Karnataka,,20000,2018-19 to 2022-23,"DES APY, data.desagri.gov.in"
potato,national,,,25500,2020-21,Horticultural Statistics at a Glance 2021
tomato,national,,,25100,2020-21,Horticultural Statistics at a Glance 2021
maize,national,,,3280,2023-24,ANGRAU Maize Outlook 2023-24
"""

# loss parameters (TDD Appendix A subset); everything else: no cap
LOSS = {
    "tomato_leaf_late_blight": {"type": "yield", "cap_pct": 79, "slope": None, "control_efficacy": 0.6,
                                "source_text": "Sandeep Kumar et al. 2022"},
    "tomato_leaf_bacterial_spot": {"type": "yield", "cap_pct": 50, "slope": None, "control_efficacy": 0.0,
                                   "source_text": "Somashetty et al. 2023"},
    "potato_leaf_late_blight": {"type": "yield", "cap_pct": 75, "slope": None, "control_efficacy": 0.6,
                                "source_text": "Lal et al. 2016"},
    "potato_leaf_early_blight": {"type": "yield", "cap_pct": 40, "slope": 0.26, "control_efficacy": 0.6,
                                 "source_text": "Bansode et al. 2020; Yellareddygari et al. 2018"},
}
SRC = {"key": "TN-EB", "title": "TNAU", "publisher": "TNAU", "url": "https://example.org", "region": "india",
       "list_date": None}


class FakeKB:
    def __init__(self, classes):
        self.classes = classes

    @classmethod
    def load(cls, data_dir, classes):
        return cls(classes)

    def advice(self, class_id, lang):
        return {"class_id": class_id, "summary": f"{class_id} summary ({lang})",
                "cultural": [{"text": "Remove debris", "source": SRC}], "chemical_policy": "none", "chemical": [],
                "machine_translated": lang != "en", "storage_loss_text": None}

    def loss(self, class_id):
        return dict(LOSS.get(class_id, {"type": "none", "cap_pct": None, "slope": None, "control_efficacy": 0.0,
                                        "source_text": None}))

    def officer(self, class_id, lang="en"):
        loss = self.loss(class_id)
        eff = loss.pop("control_efficacy")
        return {**self.advice(class_id, lang), "loss": loss, "control_efficacy": eff}

    def version(self):
        return "test"


class FakeRegions:
    def __init__(self, rows):
        self.rows = rows

    @classmethod
    def load(cls, path):
        return cls([{"state": s, "district": d, "lat": la, "lon": lo} for s, d, la, lo in REGIONS])

    def all(self):
        return list(self.rows)

    def nearest(self, lat, lon):
        return min(self.rows, key=lambda r: (r["lat"] - lat) ** 2 + (r["lon"] - lon) ** 2)


class FakePrice:
    value = {"price_per_quintal": 1824, "price_level": "national", "price_date": "2026-09-25",
             "price_is_seed": False, "price_source": "test"}           # services.price.get_price shape

    def __init__(self, *a, **kw):
        self.started = self.stopped = False

    def start(self):
        self.started = True

    def stop(self):
        self.stopped = True

    def get_price(self, crop, region):
        return dict(self.value) if self.value else None


WEATHER = {"rule": "humid_wet", "level": "high", "source": "Open-Meteo", "days": [
    {"date": "2026-10-04", "t_max": 29.0, "t_min": 21.0, "rh_mean": 85.0, "precip_mm": 4.0, "counts": True}]}
SOIL = {"ph": 6.5, "soc_g_kg": 8.1, "n_g_kg": 0.9, "clay_pct": 30.0, "sand_pct": 40.0, "depth": "0-5cm",
        "source": "ISRIC SoilGrids v2.0"}


def patch_service(monkeypatch, name: str, func: str, fn):
    """Patch app.services.<name>.<func>, creating a stand-in module if agent B's module does not exist yet."""
    try:
        mod = importlib.import_module(f"app.services.{name}")
    except ImportError:
        mod = types.ModuleType(f"app.services.{name}")
        monkeypatch.setitem(sys.modules, f"app.services.{name}", mod)
        import app.services as pkg
        monkeypatch.setattr(pkg, name, mod, raising=False)
    monkeypatch.setattr(mod, func, fn, raising=False)


@pytest.fixture
def external(monkeypatch):
    """Weather and soil fakes; tests replace them to simulate failures. Records calls."""
    calls = {"weather": [], "soil": []}

    def weather(lat, lon, rule, *, conn=None, timeout=3.0):
        calls["weather"].append((lat, lon, rule))
        return {**WEATHER, "rule": rule}

    def soil(lat, lon, *, conn=None, timeout=3.0):
        calls["soil"].append((lat, lon))
        return dict(SOIL)

    patch_service(monkeypatch, "weather", "get_weather_risk", weather)
    patch_service(monkeypatch, "soil", "get_soil", soil)
    calls["patch"] = lambda name, func, fn: patch_service(monkeypatch, name, func, fn)
    return calls


@pytest.fixture
def settings(tmp_path):
    from app.config import Settings
    static = tmp_path / "static_data"
    static.mkdir()
    shutil.copy(SERVER / "data" / "classes.yaml", static / "classes.yaml")
    (static / "yield_baselines.csv").write_text(BASELINES)
    models = tmp_path / "models"
    models.mkdir()
    (models / "eval_report.json").write_text(json.dumps({"model_version": "fake", "status": {"E1": "pass"}}))
    (models / "accepted_fallbacks.json").write_text(json.dumps({"E4": {"measured": 0.33, "action": "x",
                                                                       "date": "2026-10-04"}}))
    portal = tmp_path / "portal"
    portal.mkdir()
    (portal / "index.html").write_text("<!doctype html><title>portal</title>")
    (portal / "app.js").write_text("console.log(1)")
    return Settings(data_dir=tmp_path / "data", model_dir=models, static_data_dir=static, portal_dir=portal,
                    fake_pipeline=True, fake_fixtures_dir=FIXTURES, weather_budget_s=1.0,
                    soil_budget_s=1.0)


@pytest.fixture
def hooks():
    from app.main import Hooks
    return Hooks(kb_loader=FakeKB.load, regions_loader=FakeRegions.load,
                 price_factory=lambda settings, conn_factory: FakePrice())


@pytest.fixture
def client(settings, hooks, external):
    from fastapi.testclient import TestClient
    from app.main import create_app
    with TestClient(create_app(settings, hooks)) as c:
        yield c


class Api:
    """Small helper over TestClient: users, tokens, uploads."""

    def __init__(self, client):
        self.c = client
        self.n = 0

    def farmer(self, username=None, state="Karnataka", district="Hassan", language="en"):
        self.n += 1
        username = username or f"farmer{self.n}"
        r = self.c.post("/auth/register", json={"username": username, "password": "secret1", "display_name":
                                                f"Farmer {self.n}", "language": language, "state": state,
                                                "district": district})
        assert r.status_code == 201, r.text
        return {"Authorization": f"Bearer {r.json()['token']}"}

    def officer(self, username="officer1"):
        from app import auth, db
        from app.db import now_iso
        conn = db.connect(self.c.app.state.ctx.settings.db_path)
        with conn:
            conn.execute("INSERT OR IGNORE INTO users (username, password_hash, role, display_name, language, "
                         "created_at) VALUES (?, ?, 'officer', ?, 'en', ?)",
                         (username, auth.hash_password("officerpw"), username.title(), now_iso()))
        conn.close()
        r = self.c.post("/auth/login", json={"username": username, "password": "officerpw"})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['token']}"}

    def diagnose(self, headers, fixture="tomato_leaf_ok", content=None, ctype="image/jpeg", **form):
        """Form fields default to the fixture's crop, leaf, en; pass field=None to omit a field."""
        exp = json.loads((FIXTURES / "expected.json").read_text()).get(fixture, {})
        body = content if content is not None else (FIXTURES / f"{fixture}.jpg").read_bytes()
        fields = {"crop": exp.get("crop", "tomato"), "organ": "leaf", "lang": "en", **form}
        fields = {k: str(v) for k, v in fields.items() if v is not None}
        return self.c.post("/diagnoses", headers=headers, data=fields, files={"image": ("photo.jpg", body, ctype)})


@pytest.fixture
def api(client):
    return Api(client)
