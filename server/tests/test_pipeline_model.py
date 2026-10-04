"""End-to-end pipeline tests on the real artefacts; skipped until all of models/ exists (TDD 13)."""
import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
MODELS, CLASSES = ROOT / "models", ROOT / "server" / "data" / "classes.yaml"
REQUIRED = ["version.json", "heads.pt", "plant_gate.pt", "lesion_head.pt", "thresholds.json"]
pytestmark = pytest.mark.skipif(not all((MODELS / f).exists() for f in REQUIRED), reason="model artefacts not built")

STATUSES = {"ok", "uncertain", "unknown", "not_plant", "bad_quality", "error"}


@pytest.fixture(scope="module")
def pipeline():
    from app.pipeline import Pipeline
    return Pipeline.load(MODELS, CLASSES)


def _jpeg(im):
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=92)
    return buf.getvalue()


def _leaf():
    rng = np.random.default_rng(0)
    bg = rng.integers(170, 230, (600, 800, 3)).astype(np.uint8)
    im = Image.fromarray(bg)
    d = ImageDraw.Draw(im)
    d.ellipse((150, 100, 650, 500), fill=(60, 130, 50))
    for _ in range(25):
        x, y = rng.integers(250, 550), rng.integers(180, 420)
        d.ellipse((x, y, x + 25, y + 20), fill=(110, 70, 30))
    return im


def test_run_returns_valid_result(pipeline):
    r = pipeline.run(_jpeg(_leaf()), "tomato", "leaf")
    assert r.status in STATUSES and r.status != "error"
    assert r.working_image is not None and r.latency_ms > 0 and r.model_version
    if r.status in {"ok", "uncertain", "unknown"}:
        assert 1 <= len(r.top) <= 3 and r.top[0]["class_id"].startswith("tomato_leaf_")
        assert r.ood_score is not None and r.ood_threshold is not None
        assert (r.status == "unknown") == (r.ood_score > r.ood_threshold)
        assert r.cam_overlay.size == r.working_image.size
    if r.lesion_overlay is not None:
        assert r.lesion_overlay.size == r.working_image.size and 1 <= r.severity_pct <= 100


def test_noise_is_not_ok(pipeline):
    noise = np.random.default_rng(1).integers(0, 256, (600, 800, 3), dtype=np.uint8)
    r = pipeline.run(_jpeg(Image.fromarray(noise)), "tomato", "leaf")
    assert r.status not in {"ok", "error"}
