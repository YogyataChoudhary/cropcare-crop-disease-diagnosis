"""Unit tests for the inference pipeline that need no model artefacts (TDD 13)."""
import io
import sys
from pathlib import Path

import numpy as np
import pytest
import torch
from PIL import Image

from app.pipeline import ArtefactError, Pipeline
from app.pipeline.explain import ramp, render_cam_overlay
from app.pipeline.quality import assess, decode
from app.pipeline.severity import band_for, clean_mask, compute_severity, decide_severity, render_lesion_overlay
from app.pipeline.transform import to_tensor

ROOT = Path(__file__).resolve().parents[2]
CLASSES = ROOT / "server" / "data" / "classes.yaml"


@pytest.mark.parametrize("pct,band", [(0, "healthy"), (1, "mild"), (10, "mild"), (11, "moderate"), (25, "moderate"),
                                      (26, "severe"), (50, "severe"), (51, "critical"), (100, "critical")])
def test_band_boundaries(pct, band):
    assert band_for(pct) == band


def _disc(size=400, r=150):
    yy, xx = np.mgrid[:size, :size]
    c = size // 2
    disc = (xx - c) ** 2 + (yy - c) ** 2 <= r * r
    quarter = disc & (xx >= c) & (yy < c)
    return disc, quarter


class Stub:
    def __init__(self, prob):
        self.prob, self.calls = prob, 0

    def __call__(self):
        self.calls += 1
        return self.prob


@pytest.mark.parametrize("organ,cls,pct,band,note,called", [
    ("tuber", {"healthy": False, "severity": True}, None, None, "not_applicable", 0),
    ("leaf", {"healthy": True, "severity": False}, 0, "healthy", None, 0),
    ("leaf", {"healthy": False, "severity": False}, None, None, "not_measured_for_class", 0),
    ("leaf", {"healthy": False, "severity": True}, 25, "moderate", None, 1),
])
def test_severity_precedence(organ, cls, pct, band, note, called):
    disc, quarter = _disc()
    stub = Stub(quarter.astype(np.float32))
    s = decide_severity(organ, cls, disc, stub, 0.5)
    assert (s.pct, s.band, s.note, stub.calls) == (pct, band, note, called)
    assert (s.lesion_mask is not None) == (called == 1)


def test_compute_severity_quarter_and_floor():
    disc, quarter = _disc()
    assert abs(compute_severity(quarter.astype(np.float32), disc, 0.5) - 25) <= 2
    assert compute_severity(np.zeros(disc.shape, np.float32), disc, 0.5) == 1


def test_clean_mask_fills_holes_and_keeps_largest():
    disc, quarter = _disc()
    alpha = (disc & ~quarter).astype(np.uint8) * 255
    alpha[180:220, 60:100] = 0                        # interior hole
    alpha[:5, :5] = 255                               # small separate blob
    m = clean_mask(alpha)
    assert m[200, 80] and not m[2, 2]


def _png(arr):
    buf = io.BytesIO()
    Image.fromarray(arr.astype(np.uint8)).save(buf, "PNG")
    return buf.getvalue()


@pytest.mark.parametrize("value,reason", [(128, "blurry"), (0, "too_dark"), (255, "too_bright")])
def test_quality_reasons(value, reason):
    im = decode(_png(np.full((300, 400, 3), value)))
    assert assess(im, 80.0).reason == reason


def test_quality_pass_and_working_size():
    rng = np.random.default_rng(0)
    im = decode(_png(rng.integers(40, 216, (1500, 2000, 3))))
    assert im.size == (1024, 768)
    q = assess(im, 80.0)
    assert q.reason is None and q.blur_score > 80
    assert decode(_png(np.zeros((100, 50, 3)))).size == (50, 100)   # never upscale


@pytest.mark.parametrize("size", [224, 448])
def test_transform_matches_training(size):
    sys.path.insert(0, str(ROOT / "ml"))
    from common import to_tensor as ml_to_tensor
    rng = np.random.default_rng(1)
    im = Image.fromarray(rng.integers(0, 256, (317, 533, 3), dtype=np.uint8))
    assert torch.allclose(to_tensor(im, size), ml_to_tensor(im, size), atol=1e-6, rtol=0)


def test_load_empty_dir_lists_every_missing_file(tmp_path):
    with pytest.raises(ArtefactError) as e:
        Pipeline.load(tmp_path, CLASSES)
    msg = str(e.value)
    for f in ["version.json", "heads.pt", "plant_gate.pt", "lesion_head.pt", "thresholds.json",
              "bank_tomato_leaf.npy", "bank_potato_leaf.npy", "bank_maize_leaf.npy"]:
        assert f in msg
    assert len(e.value.problems) == 8


def test_overlays_have_working_size():
    im = Image.new("RGB", (400, 300), (60, 140, 60))
    fg = np.zeros((300, 400), bool); fg[50:250, 50:350] = True
    lesion = np.zeros_like(fg); lesion[100:150, 100:150] = True
    assert render_lesion_overlay(im, lesion, fg).size == im.size
    cam = np.tile(np.linspace(0, 1, 400, dtype=np.float32), (300, 1))
    out = render_cam_overlay(im, cam)
    assert out.size == im.size
    assert np.asarray(out)[0, 0].tolist() == [60, 140, 60]          # 0 is transparent


def test_cam_ramp_stops():
    rgb, a = ramp(np.array([0.0, 0.4, 0.7, 1.0]))
    assert a.tolist() == pytest.approx([0.0, 0.35, 0.55, 0.70])
    assert rgb[3].tolist() == [0xC6, 0x71, 0x39] and rgb[1].tolist() == [0xFF, 0xE1, 0xD0]
