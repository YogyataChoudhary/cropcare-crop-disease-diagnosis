"""Unit tests for the inference pipeline that need no model artefacts (TDD 13)."""
import io
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import torch
from PIL import Image

from app.pipeline import ArtefactError, Pipeline, decide_status, energy_score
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
    for f in ["version.json", "heads.pt", "plant_gate.pt", "lesion_head.pt", "thresholds.json"]:
        assert f in msg
    assert "bank_" not in msg                                     # kNN banks are gone (energy score)
    assert len(e.value.problems) == 5


def _old_thresholds(tmp_path, **override):
    th = {"blur_min": 33.1, "confidence_min": 0.6, "plant_min": 0.5, "lesion_min": 0.55,
          "knn_k": 5, "tau": {"tomato_leaf": 0.2, "potato_leaf": 0.2, "maize_leaf": 0.2}}
    th.update(override)
    (tmp_path / "thresholds.json").write_text(json.dumps(th))


def test_load_rejects_thresholds_without_ood_threshold(tmp_path):
    _old_thresholds(tmp_path)                                     # pre-energy thresholds.json (knn_k, tau)
    with pytest.raises(ArtefactError) as e:
        Pipeline.load(tmp_path, CLASSES)
    bad = [p for p in e.value.problems if "thresholds.json" in p]
    assert len(bad) == 1 and "ood_threshold" in bad[0] and "ood_method" in bad[0]
    for h in ("tomato_leaf", "potato_leaf", "maize_leaf"):
        assert f"ood_threshold.{h}" in bad[0]


def test_load_rejects_missing_head_threshold_and_unknown_method(tmp_path):
    _old_thresholds(tmp_path, ood_method="energy", ood_threshold={"tomato_leaf": -6.9, "potato_leaf": -6.3})
    with pytest.raises(ArtefactError) as e:
        Pipeline.load(tmp_path, CLASSES)
    bad = [p for p in e.value.problems if "thresholds.json" in p]
    assert len(bad) == 1 and "ood_threshold.maize_leaf" in bad[0] and "tomato_leaf" not in bad[0]
    _old_thresholds(tmp_path, ood_method="knn",
                    ood_threshold={"tomato_leaf": -6.9, "potato_leaf": -6.3, "maize_leaf": -5.7})
    with pytest.raises(ArtefactError) as e:
        Pipeline.load(tmp_path, CLASSES)
    bad = [p for p in e.value.problems if "thresholds.json" in p]
    assert len(bad) == 1 and "ood_method 'knn'" in bad[0]


def test_energy_score_uses_logsumexp():
    z = torch.tensor([[10.0, 0.0, 0.0], [0.0, 0.0, 0.0], [5.0, 5.0, 5.0]])
    assert torch.allclose(energy_score(z), -torch.logsumexp(z, 1))
    assert energy_score(z)[1] == pytest.approx(-np.log(3))


@pytest.mark.parametrize("score,thr,prob,status,reason", [
    (-1.0, -3.0, 0.99, "unknown", "out_of_distribution"),   # unknown wins over a confident top-1
    (-1.0, -3.0, 0.30, "unknown", "out_of_distribution"),   # ... and over low confidence
    (-3.0, -3.0, 0.30, "uncertain", "low_confidence"),      # E == threshold passes the energy gate
    (-5.0, -3.0, 0.59, "uncertain", "low_confidence"),
    (-5.0, -3.0, 0.60, "ok", None),                         # top-1 == confidence_min is ok
])
def test_decide_status(score, thr, prob, status, reason):
    assert decide_status(score, thr, prob, 0.60) == (status, reason)


# ---------- full _run ordering on a stub pipeline (no artefacts, no backbone) ----------

class _Fg:
    def __init__(self, frac):
        self.frac = frac

    def mask(self, im):
        m = np.zeros((im.height, im.width), bool)
        m[: max(1, round(im.height * self.frac))] = True
        return m


def _stub_pipeline(monkeypatch, *, logits_, plant_b=5.0, fg=0.6, blur_min=0.0, thr=-3.0, T=2.0, fg_min=None):
    import app.pipeline.model as M
    D = 4
    monkeypatch.setattr(M, "features", lambda backbone, x: torch.tensor([[1.0, 0, 0, 0]]))
    monkeypatch.setattr(M, "grad_cam", lambda *a: np.zeros((a[-1][1], a[-1][0]), np.float32))
    W = torch.zeros(3, D)
    classes = {"tomato_leaf_a": {"healthy": True, "severity": False},
               "tomato_leaf_b": {"healthy": False, "severity": False},
               "tomato_leaf_c": {"healthy": False, "severity": False}}
    return Pipeline(model_version="test", backbone=None, device="cpu", classes=classes, enabled_heads=["tomato_leaf"],
                    thresholds={"blur_min": blur_min, "confidence_min": 0.6, "plant_min": 0.5, "lesion_min": 0.55,
                                "ood_method": "energy", "ood_threshold": {"tomato_leaf": thr},
                                **({} if fg_min is None else {"fg_min": fg_min})},
                    skip_cam_for_uncertain=False,
                    heads={"tomato_leaf": {"W": W, "b": torch.tensor(logits_), "T": T, "classes": list(classes)}},
                    plant_W=torch.zeros(1, D), plant_b=torch.tensor([plant_b]),
                    lesion_W=torch.zeros(D // 2, 1), lesion_b=torch.zeros(1), foreground=_Fg(fg))


def _noise_jpeg():
    return _png(np.random.default_rng(0).integers(40, 216, (300, 400, 3)))


@pytest.mark.parametrize("kw,status,reason,scored", [
    (dict(logits_=[10.0, 0, 0], blur_min=1e9), "bad_quality", "blurry", False),
    (dict(logits_=[10.0, 0, 0], fg=0.05), "bad_quality", "no_subject", False),
    (dict(logits_=[0.0, 0, 0], plant_b=-5.0), "not_plant", "not_plant", False),   # plant gate before energy
    (dict(logits_=[0.0, 0, 0]), "unknown", "out_of_distribution", True),           # E = -ln 3 > -3
    (dict(logits_=[5.0, 5, 5]), "uncertain", "low_confidence", True),              # E = -6.1 passes, top-1 1/3
    (dict(logits_=[10.0, 0, 0]), "ok", None, True),
])
def test_run_status_order(monkeypatch, kw, status, reason, scored):
    p = _stub_pipeline(monkeypatch, **kw)
    r = p.run(_noise_jpeg(), "tomato", "leaf")
    assert (r.status, r.reason) == (status, reason)
    assert (r.ood_score is not None) == scored and (r.ood_threshold is not None) == scored
    if scored:
        z = torch.tensor(kw["logits_"])
        assert r.ood_score == pytest.approx(float(-torch.logsumexp(z, 0)), abs=1e-5)   # T = 2 not applied
        assert r.ood_threshold == -3.0
        assert r.top[0]["prob"] == pytest.approx(float(torch.softmax(z / 2.0, 0).max()), abs=1e-5)
        assert r.cam_overlay is not None
    if status == "ok":
        assert r.top[0]["class_id"] == "tomato_leaf_a" and r.severity_pct == 0 and r.severity_band == "healthy"


@pytest.mark.parametrize("fg_min,fg,rejected", [
    (None, 0.0967, True), (None, 0.10, False),          # no fg_min in thresholds.json -> FG_MIN 0.10
    (0.05, 0.0467, True), (0.05, 0.05, False),          # foreground == fg_min passes (300 rows: 14 vs 15)
    (0.01, 0.0067, True), (0.01, 0.01, False),
])
def test_fg_min_boundary(monkeypatch, fg_min, fg, rejected):
    r = _stub_pipeline(monkeypatch, logits_=[10.0, 0, 0], fg=fg, fg_min=fg_min).run(_noise_jpeg(), "tomato", "leaf")
    assert ((r.status, r.reason) == ("bad_quality", "no_subject")) == rejected
    assert r.foreground_frac == pytest.approx(fg, abs=1e-3)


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
