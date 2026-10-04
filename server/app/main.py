"""FastAPI app (TDD 7): lifespan loads DB, taxonomy, KB, regions, prices and the pipeline; routers; portal mount.

Run: `cd server && uvicorn app.main:app --host 0.0.0.0 --port 8000` (`make serve`).
CROPCARE_FAKE_PIPELINE=1 serves the fixture-driven fake pipeline instead of the models.
"""
import logging
import sys
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import yaml
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import db
from .config import Settings, load_settings
from .routes import auth as auth_routes
from .routes import diagnoses, files, me, meta, plots, portal
from .routes.common import AppContext, ApiError, norm
from .services.impact import YieldBaselines

log = logging.getLogger("cropcare")


class StartupError(RuntimeError):
    """The server refuses to start (FR-S05): every problem is printed."""

    def __init__(self, what: str, problems: list[str]):
        self.problems = problems
        super().__init__(f"{what}:\n  - " + "\n  - ".join(problems))


# ---------- default loaders (agents B and C own these modules; imported lazily) ----------

def default_kb_loader(data_dir: Path, taxonomy: dict):
    from .services.kb import KB
    return KB.load(data_dir, taxonomy)


def default_regions_loader(path: Path):
    from .services.regions import Regions
    return Regions.load(path)


def default_price_factory(settings: Settings, conn_factory: Callable):
    from .services.price import PriceService
    return PriceService(settings.static_data_dir, conn_factory)


def default_pipeline_loader(settings: Settings):
    if settings.fake_pipeline:
        from .pipeline.fake import FakePipeline
        return FakePipeline.load(settings.classes_yaml, settings.fake_fixtures_dir)
    from .pipeline import Pipeline
    p = Pipeline.load(settings.model_dir, settings.classes_yaml, rembg_model=settings.rembg_model,
                      skip_cam_for_uncertain=settings.skip_cam_for_uncertain)
    t0 = time.perf_counter()
    p.warmup()
    log.info("pipeline %s warm-up %.1f s (rembg %s, skip_cam_for_uncertain=%s)", p.model_version,
             time.perf_counter() - t0, settings.rembg_model, settings.skip_cam_for_uncertain)
    return p


@dataclass
class Hooks:
    kb_loader: Callable = default_kb_loader
    regions_loader: Callable = default_regions_loader
    price_factory: Callable | None = default_price_factory
    pipeline_loader: Callable = default_pipeline_loader


# ---------- logging ----------

class _StripQuery(logging.Filter):
    """uvicorn access log: drop query strings so ?t=<token> is never written (TDD 7.3)."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) >= 3 and isinstance(record.args[2], str):
            args = list(record.args)
            args[2] = args[2].split("?", 1)[0]
            record.args = tuple(args)
        return True


def setup_logging(settings: Settings) -> None:
    settings.logs_dir.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    log_file = str(settings.logs_dir / "server.log")
    for name in ("cropcare", "app"):
        lg = logging.getLogger(name)
        lg.setLevel(logging.INFO)
        lg.propagate = False
        for h in [h for h in lg.handlers if getattr(h, "_cropcare", log_file) != log_file]:
            lg.removeHandler(h)                                  # another data dir (tests): replace
            h.close()
        if not any(getattr(h, "_cropcare", None) == log_file for h in lg.handlers):
            for h in (logging.StreamHandler(sys.stdout), logging.FileHandler(log_file)):
                h.setFormatter(fmt)
                h._cropcare = log_file
                lg.addHandler(h)
    acc = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, _StripQuery) for f in acc.filters):
        acc.addFilter(_StripQuery())


# ---------- context ----------

def sync_regions(settings: Settings, regions_svc) -> tuple[dict, dict]:
    """Upsert regions.csv rows into the regions table (03 Data Model 6.1); return id and name indexes."""
    conn = db.connect(settings.db_path)
    try:
        with conn:
            for r in regions_svc.all():
                conn.execute("INSERT INTO regions (state, district, lat, lon) VALUES (?, ?, ?, ?) "
                             "ON CONFLICT(state, district) DO UPDATE SET lat = excluded.lat, lon = excluded.lon",
                             (str(r["state"]).strip(), str(r["district"]).strip(), float(r["lat"]), float(r["lon"])))
        rows = conn.execute("SELECT * FROM regions").fetchall()
    finally:
        conn.close()
    by_id = {r["id"]: {"id": r["id"], "state": r["state"], "district": r["district"], "lat": r["lat"],
                       "lon": r["lon"]} for r in rows}
    keys = {(norm(r["state"]), norm(r["district"])): r["id"] for r in rows}
    return by_id, keys


def build_context(settings: Settings, hooks: Hooks | None = None, *, start_price: bool | None = None) -> AppContext:
    hooks = hooks or Hooks()
    for d in (settings.data_dir, settings.uploads_dir, settings.derived_dir, settings.logs_dir):
        d.mkdir(parents=True, exist_ok=True)
    db.init_db(settings.db_path)

    try:
        taxonomy = yaml.safe_load(settings.classes_yaml.read_text())
        classes = {c["id"]: c for c in taxonomy["classes"]}
    except Exception as e:
        raise StartupError("classes.yaml", [f"{settings.classes_yaml}: {e}"]) from e

    try:
        kb = hooks.kb_loader(settings.static_data_dir, taxonomy)          # parsed classes.yaml
    except Exception as e:
        problems = getattr(e, "problems", None) or getattr(e, "errors", None) or [str(e)]
        if not isinstance(problems, (list, tuple)):
            problems = [str(problems)]
        raise StartupError(f"knowledge base validation failed ({type(e).__name__})", list(map(str, problems))) from e

    try:
        regions_svc = hooks.regions_loader(settings.static_data_dir / "regions.csv")
        regions, region_keys = sync_regions(settings, regions_svc)
    except Exception as e:
        raise StartupError("regions", [f"{settings.static_data_dir / 'regions.csv'}: {type(e).__name__}: {e}"]) from e

    baselines = YieldBaselines.load(settings.static_data_dir / "yield_baselines.csv")

    try:
        pipeline = hooks.pipeline_loader(settings)
    except Exception as e:
        raise StartupError("model artefacts", list(getattr(e, "problems", None) or [f"{type(e).__name__}: {e}"])) from e

    price = None
    if hooks.price_factory is not None:
        try:
            price = hooks.price_factory(settings, lambda: db.connect(settings.db_path))
            if settings.start_price_thread if start_price is None else start_price:
                price.start()
        except Exception:                                    # prices degrade to null, never block startup
            log.exception("price service failed to start; impact will show no price")
    return AppContext(settings=settings, taxonomy=taxonomy, classes=classes, kb=kb, regions_svc=regions_svc,
                      pipeline=pipeline, price=price, baselines=baselines, regions=regions, region_keys=region_keys)


def close_context(ctx: AppContext) -> None:
    if ctx.price is not None:
        try:
            ctx.price.stop()
        except Exception:                                    # noqa: BLE001
            log.exception("price service stop failed")


# ---------- app ----------

def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


HTTP_CODES = {401: "unauthorised", 403: "forbidden", 404: "not_found", 405: "method_not_allowed",
              413: "image_too_large"}


def create_app(settings: Settings | None = None, hooks: Hooks | None = None) -> FastAPI:
    settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        setup_logging(settings)
        try:
            ctx = build_context(settings, hooks)
        except StartupError as e:
            print(f"CropCare refuses to start: {e}", file=sys.stderr, flush=True)
            log.error("refusing to start: %s", e)
            raise
        app.state.ctx = ctx
        log.info("CropCare ready: model %s, %d classes, %d regions, tuber %s, data %s", ctx.model_version,
                 len(ctx.classes), len(ctx.regions), ctx.tuber_enabled, settings.data_dir)
        try:
            yield
        finally:
            close_context(ctx)

    app = FastAPI(title="CropCare API", lifespan=lifespan, docs_url="/docs", redoc_url=None)

    @app.exception_handler(ApiError)
    async def api_error(request: Request, e: ApiError):
        return _error(e.status, e.code, e.message)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, e: RequestValidationError):
        errs = e.errors()
        if errs:
            loc = [str(x) for x in errs[0].get("loc", ()) if x not in ("body", "query", "path", "form")]
            field = ".".join(loc) or "request"
            msg = f"{field}: {errs[0].get('msg', 'invalid value')}"
        else:
            msg = "request: invalid"
        return _error(400, "invalid_input", msg)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, e: StarletteHTTPException):
        return _error(e.status_code, HTTP_CODES.get(e.status_code, "http_error"), str(e.detail))

    @app.exception_handler(Exception)
    async def unhandled(request: Request, e: Exception):
        log.exception("unhandled error on %s %s", request.method, request.url.path)
        return _error(500, "internal", "Something went wrong on the server")

    @app.middleware("http")
    async def access_log(request: Request, call_next):
        t0 = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            log.info("%s %s %d %.0fms", request.method, request.url.path, status, (time.perf_counter() - t0) * 1000)

    for r in (auth_routes.router, me.router, meta.router, plots.router, diagnoses.router, portal.router, files.router):
        app.include_router(r)

    # Built portal (make portal) at /portal with index.html fallback for client-side routes (TDD 7.1).
    portal_dir = settings.portal_dir.resolve()

    @app.get("/", include_in_schema=False)
    def root():
        return RedirectResponse("/portal/")

    @app.get("/portal", include_in_schema=False)
    @app.get("/portal/{path:path}", include_in_schema=False)
    def portal_static(path: str = ""):
        if path:
            f = (portal_dir / path).resolve()
            if f.is_file() and portal_dir in f.parents:
                return FileResponse(f)
            if "." in Path(path).name and not path.endswith(".html"):
                raise ApiError(404, "not_found", "No such portal asset")
        index = portal_dir / "index.html"
        if not index.exists():
            raise ApiError(404, "not_found", "Portal not built (run make portal)")
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
