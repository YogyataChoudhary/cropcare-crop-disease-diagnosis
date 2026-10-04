"""Settings from the environment and the repository-root .env file (TDD 7.2).

Relative paths in CROPCARE_DATA_DIR / CROPCARE_MODEL_DIR are resolved against server/ (the directory
`make serve` runs uvicorn from), so `../data` means <repo>/data wherever the process starts.
"""
import os
from dataclasses import dataclass, field
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parents[1]
ROOT = SERVER_DIR.parent
ENV_FILE = ROOT / ".env"


def read_env_file(path: Path) -> dict[str, str]:
    """Minimal KEY=VALUE parser (comments, blank lines, optional quotes). No dependency needed."""
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
            v = v[1:-1]
        out[k.strip()] = v
    return out


def _flag(v: str | None) -> bool:
    return str(v or "").strip().lower() in ("1", "true", "yes", "on")


def _path(v: str | None, default: str) -> Path:
    p = Path(v or default).expanduser()
    return p if p.is_absolute() else (SERVER_DIR / p).resolve()


@dataclass
class Settings:
    data_dir: Path
    model_dir: Path
    static_data_dir: Path = SERVER_DIR / "data"               # classes.yaml, kb/, regions.csv, ...
    portal_dir: Path = SERVER_DIR / "static" / "portal"
    datagov_api_key: str = ""
    token_ttl_days: int = 30
    seed_officer_password: str = ""
    seed_farmer_password: str = ""
    fake_pipeline: bool = False                               # CROPCARE_FAKE_PIPELINE=1: fixtures, no models
    fake_fixtures_dir: Path = SERVER_DIR / "tests" / "fixtures"
    rembg_model: str = "u2net"                                # latency fallback 1: u2netp (doc 06 phase 4)
    skip_cam_for_uncertain: bool = False                      # latency fallback 2
    start_price_thread: bool = True
    weather_budget_s: float = 3.0                             # TDD 9: one 3 s budget per external call
    soil_budget_s: float = 10.0                               # SoilGrids takes 2.5-3.1 s; plot creation only, not the diagnosis path
    extra: dict = field(default_factory=dict)

    @property
    def db_path(self) -> Path:
        return self.data_dir / "app.db"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def derived_dir(self) -> Path:
        return self.data_dir / "derived"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def classes_yaml(self) -> Path:
        return self.static_data_dir / "classes.yaml"


def load_settings(env: dict | None = None, env_file: Path | None = ENV_FILE) -> Settings:
    """Process environment wins over .env, which wins over defaults."""
    e = {**(read_env_file(env_file) if env_file else {}), **(os.environ if env is None else env)}
    os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", e.get("PYTORCH_ENABLE_MPS_FALLBACK", "1"))
    return Settings(
        data_dir=_path(e.get("CROPCARE_DATA_DIR"), "../data"),
        model_dir=_path(e.get("CROPCARE_MODEL_DIR"), "../models"),
        datagov_api_key=e.get("DATAGOV_API_KEY", ""),
        token_ttl_days=int(e.get("TOKEN_TTL_DAYS") or 30),
        seed_officer_password=e.get("SEED_OFFICER_PASSWORD", ""),
        seed_farmer_password=e.get("SEED_FARMER_PASSWORD", ""),
        fake_pipeline=_flag(e.get("CROPCARE_FAKE_PIPELINE")),
        rembg_model=e.get("CROPCARE_REMBG_MODEL") or "u2net",
        skip_cam_for_uncertain=_flag(e.get("CROPCARE_SKIP_CAM_UNCERTAIN")),
        start_price_thread=not _flag(e.get("CROPCARE_NO_PRICE_THREAD")),
    )
