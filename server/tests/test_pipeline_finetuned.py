"""Fine-tuned backbone support (TDD 6.2, 12.5): with backbone_finetuned.pt the 224 path uses the fine-tuned weights
and a second, original backbone serves the 448 lesion path; without it, one backbone serves both.
Uses a tiny randomly initialised ViT in place of the timm DINOv2 download (CPU, no network)."""
import io
import json

import numpy as np
import pytest
import timm
import torch
import yaml
from PIL import Image

import app.pipeline.model as M
from app.pipeline import ArtefactError, Pipeline

from test_pipeline_units import CLASSES

_create = timm.create_model


def _tiny(name, pretrained=True, **kw):
    """Same 'pretrained' weights on every call (seeded), like two loads of the timm cache."""
    torch.manual_seed(0)
    return _create("vit_tiny_patch16_224", pretrained=False, depth=2, reg_tokens=4, no_embed_class=True, **kw)


@pytest.fixture
def tiny(monkeypatch):
    monkeypatch.setattr(timm, "create_model", _tiny)
    return _tiny("x", num_classes=0, dynamic_img_size=True)


def _artefacts(d, dim, finetuned_flag=False, **th_extra):
    tax = yaml.safe_load(CLASSES.read_text())
    heads = {}
    for crop, organs in tax["organs"].items():
        for organ, v in organs.items():
            if v.get("enabled"):
                cls = [c["id"] for c in tax["classes"] if c["crop"] == crop and c["organ"] == organ]
                b = torch.zeros(len(cls))
                b[0] = 20.0                                   # class 0 wins (tomato bacterial spot: severity true)
                heads[f"{crop}_{organ}"] = {"W": torch.zeros(len(cls), 2 * dim), "b": b, "T": 1.0, "classes": cls}
    torch.save(heads, d / "heads.pt")
    torch.save({"W": torch.zeros(1, 2 * dim), "b": torch.tensor([10.0])}, d / "plant_gate.pt")
    torch.save({"W": torch.zeros(dim, 1), "b": torch.zeros(1)}, d / "lesion_head.pt")
    (d / "thresholds.json").write_text(json.dumps({
        "blur_min": 0.0, "confidence_min": 0.6, "plant_min": 0.5, "lesion_min": 0.55, "ood_method": "energy",
        "ood_threshold": {h: 1e9 for h in heads}, **th_extra}))
    (d / "version.json").write_text(json.dumps({"model_version": "test", "backbone": "tiny",
                                                "finetuned": finetuned_flag}))


def _finetuned_state(model):
    sd = {k: v.clone() for k, v in model.state_dict().items()}
    sd["blocks.1.mlp.fc2.weight"] += 1.0                  # a last-block change, as fine-tuning would make
    sd["norm.weight"] += 0.5
    return sd


def test_without_finetuned_file_one_backbone(tmp_path, tiny):
    _artefacts(tmp_path, tiny.num_features)
    p = Pipeline.load(tmp_path, CLASSES, device="cpu")
    assert p.lesion_backbone is p.backbone and not p.finetuned


def test_finetuned_file_loads_second_original_backbone(tmp_path, tiny):
    _artefacts(tmp_path, tiny.num_features, finetuned_flag=True)
    torch.save(_finetuned_state(tiny), tmp_path / "backbone_finetuned.pt")
    p = Pipeline.load(tmp_path, CLASSES, device="cpu")
    assert p.finetuned and p.lesion_backbone is not p.backbone
    w = "blocks.1.mlp.fc2.weight"
    assert torch.equal(p.backbone.state_dict()[w], tiny.state_dict()[w] + 1.0)
    assert torch.equal(p.lesion_backbone.state_dict()[w], tiny.state_dict()[w])
    assert not p.backbone.training and not p.lesion_backbone.training


def test_finetuned_flag_without_file_is_missing(tmp_path, tiny):
    _artefacts(tmp_path, tiny.num_features, finetuned_flag=True)
    with pytest.raises(ArtefactError) as e:
        Pipeline.load(tmp_path, CLASSES, device="cpu")
    assert len(e.value.problems) == 1 and "backbone_finetuned.pt: missing" in e.value.problems[0]


def test_invalid_finetuned_file(tmp_path, tiny):
    _artefacts(tmp_path, tiny.num_features)
    torch.save({"not": torch.zeros(1)}, tmp_path / "backbone_finetuned.pt")
    with pytest.raises(ArtefactError) as e:
        Pipeline.load(tmp_path, CLASSES, device="cpu")
    assert "backbone_finetuned.pt: invalid" in e.value.problems[0]


class _Fg:
    def mask(self, im):
        m = np.zeros((im.height, im.width), bool)
        m[im.height // 4: 3 * im.height // 4, im.width // 4: 3 * im.width // 4] = True
        return m


@pytest.mark.parametrize("with_ft", [False, True])
def test_lesion_path_uses_original_backbone(tmp_path, tiny, monkeypatch, with_ft):
    _artefacts(tmp_path, tiny.num_features, finetuned_flag=with_ft)
    if with_ft:
        torch.save(_finetuned_state(tiny), tmp_path / "backbone_finetuned.pt")
    p = Pipeline.load(tmp_path, CLASSES, device="cpu")
    p.foreground = _Fg()
    seen = {"features": [], "lesion": [], "cam": []}
    feats, lmap = M.features, M.lesion_map
    monkeypatch.setattr(M, "features", lambda m, x: seen["features"].append(m) or feats(m, x))
    monkeypatch.setattr(M, "lesion_map", lambda m, *a: seen["lesion"].append(m) or lmap(m, *a))
    monkeypatch.setattr(M, "grad_cam", lambda m, *a: seen["cam"].append(m) or np.zeros((a[-1][1], a[-1][0]), np.float32))
    buf = io.BytesIO()
    Image.fromarray(np.random.default_rng(0).integers(40, 216, (300, 400, 3), dtype=np.uint8)).save(buf, "PNG")
    r = p.run(buf.getvalue(), "tomato", "leaf")
    assert (r.status, r.top[0]["class_id"]) == ("ok", "tomato_leaf_bacterial_spot") and r.severity_pct is not None
    assert seen["features"] == [p.backbone] and seen["cam"] == [p.backbone]
    assert seen["lesion"] == [p.lesion_backbone]
    assert (seen["lesion"][0] is p.backbone) == (not with_ft)


# ---------- fg_min (no_subject gate, TDD 6.3) in thresholds.json ----------

def test_fg_min_defaults_when_missing(tmp_path, tiny):
    _artefacts(tmp_path, tiny.num_features)                       # artefacts written before fg_gate.py
    assert Pipeline.load(tmp_path, CLASSES, device="cpu").thresholds["fg_min"] == M.FG_MIN == 0.10


def test_fg_min_read_from_thresholds(tmp_path, tiny):
    _artefacts(tmp_path, tiny.num_features, fg_min=0.03)
    assert Pipeline.load(tmp_path, CLASSES, device="cpu").thresholds["fg_min"] == 0.03


@pytest.mark.parametrize("bad", [1.0, -0.01, "0.05", None, True])
def test_fg_min_invalid(tmp_path, tiny, bad):
    _artefacts(tmp_path, tiny.num_features, fg_min=bad)
    with pytest.raises(ArtefactError) as e:
        Pipeline.load(tmp_path, CLASSES, device="cpu")
    assert len(e.value.problems) == 1 and "fg_min" in e.value.problems[0]
