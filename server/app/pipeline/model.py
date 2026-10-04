"""Artefact loading and the request pipeline (TDD 6.1, 6.11, 7.5)."""
import json
import logging
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import torch
import yaml
from PIL import Image

from .explain import grad_cam, render_cam_overlay
from .quality import assess, decode
from .severity import Foreground, decide_severity, lesion_map, render_lesion_overlay
from .transform import features, to_tensor

log = logging.getLogger(__name__)

# Serialises every model call (MPS is used from one thread at a time, TDD 6.1). Reentrant, so a route
# handler may also hold it around run() as in TDD 7.5 without deadlocking.
MODEL_LOCK = threading.RLock()

DEFAULT_BACKBONE = "vit_base_patch14_reg4_dinov2.lvd142m"
IMG_SIZE = 224
LESION_SIZE = 448
FG_MIN = 0.10                                   # default no_subject gate if thresholds.json has no fg_min (TDD 6.3)
FINETUNED = "backbone_finetuned.pt"            # only if the fine-tuning fallback was taken (TDD 12.5)
THRESHOLD_KEYS = ("blur_min", "confidence_min", "plant_min", "lesion_min", "ood_method", "ood_threshold")
OOD_METHODS = ("energy",)


class ArtefactError(RuntimeError):
    """Raised by Pipeline.load with every missing or invalid artefact (FR-S05, TDD 6.11)."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("model artefacts missing or invalid:\n  - " + "\n  - ".join(problems))


@dataclass
class PipelineResult:
    status: str                                   # ok | uncertain | unknown | not_plant | bad_quality | error
    reason: str | None = None                     # Data Model 4.4
    head: str | None = None
    blur_score: float | None = None
    brightness: float | None = None
    foreground_frac: float | None = None
    plant_prob: float | None = None
    ood_score: float | None = None                # energy E = -logsumexp(uncalibrated logits); higher = more unknown
    ood_threshold: float | None = None
    top: list[dict] = field(default_factory=list)  # [{"class_id", "prob"}] up to 3
    severity_pct: int | None = None
    severity_band: str | None = None
    severity_note: str | None = None              # not_applicable | not_measured_for_class
    working_image: Image.Image | None = None      # None only if decoding failed
    lesion_overlay: Image.Image | None = None
    cam_overlay: Image.Image | None = None
    latency_ms: int = 0
    model_version: str = ""


def _enabled_heads(taxonomy: dict) -> list[str]:
    return [f"{c}_{o}" for c, organs in taxonomy["organs"].items() for o, v in organs.items() if v.get("enabled")]


def energy_score(z: torch.Tensor) -> torch.Tensor:
    """Energy unknown score per row, E = -logsumexp(z), on the head's uncalibrated logits (T = 1)."""
    return -torch.logsumexp(z.float(), dim=-1)


def decide_status(ood_score: float, ood_threshold: float, top1_prob: float, confidence_min: float) -> tuple[str, str | None]:
    """Status after the quality, foreground and plant gates: unknown before uncertain before ok (TDD 6.1)."""
    if ood_score > ood_threshold:
        return "unknown", "out_of_distribution"
    if top1_prob < confidence_min:
        return "uncertain", "low_confidence"
    return "ok", None


def _device() -> str:
    return "mps" if torch.backends.mps.is_available() else "cpu"


class Pipeline:
    def __init__(self, **kw):
        # One backbone serves 224 and 448 unless a fine-tuned backbone is loaded: then `backbone` is the
        # fine-tuned one (features, heads, plant gate, energy, Grad-CAM) and `lesion_backbone` the original
        # timm weights for the 448 lesion path, which the lesion head was trained on (TDD 6.2, 12.5).
        kw.setdefault("lesion_backbone", kw.get("backbone"))
        kw.setdefault("finetuned", False)
        self.__dict__.update(kw)

    # ---------- loading ----------

    @classmethod
    def load(cls, model_dir: Path, classes_yaml: Path, *, rembg_model: str = "u2net",
             skip_cam_for_uncertain: bool = False, device: str | None = None) -> "Pipeline":
        """Validate and load every artefact; raise one ArtefactError listing all problems, then build the backbone."""
        model_dir, problems = Path(model_dir), []

        def attempt(name, fn):
            p = model_dir / name if name != "classes.yaml" else Path(classes_yaml)
            if not p.exists():
                problems.append(f"{p}: missing")
                return None
            try:
                return fn(p)
            except Exception as e:
                problems.append(f"{p}: invalid ({e})")
                return None

        def load_pt(p):
            d = torch.load(p, map_location="cpu")
            if not isinstance(d, dict):
                raise ValueError("not a dict")
            return d

        taxonomy = attempt("classes.yaml", lambda p: yaml.safe_load(p.read_text()))
        classes = {c["id"]: c for c in taxonomy["classes"]} if taxonomy else {}
        enabled = _enabled_heads(taxonomy) if taxonomy else []
        version = attempt("version.json", lambda p: json.loads(p.read_text()))
        if version is not None and "model_version" not in version:
            problems.append(f"{model_dir / 'version.json'}: invalid (no model_version)")
        heads = attempt("heads.pt", load_pt)
        plant = attempt("plant_gate.pt", load_pt)
        lesion = attempt("lesion_head.pt", load_pt)
        th = attempt("thresholds.json", lambda p: json.loads(p.read_text()))
        ft_path = model_dir / FINETUNED
        if version is not None and version.get("finetuned") and not ft_path.exists():
            problems.append(f"{ft_path}: missing (version.json says finetuned)")

        dim = None
        if heads is not None:
            for h, v in heads.items():
                try:
                    W, b, C = v["W"], v["b"], len(v["classes"])
                    assert W.ndim == 2 and W.shape[0] == C and b.shape == (C,), "W/b/classes shapes disagree"
                    assert float(v["T"]) > 0, "T must be > 0"
                    dim = dim or W.shape[1]
                    assert W.shape[1] == dim, "feature dims differ between heads"
                    bad = [c for c in v["classes"] if c not in classes or f"{classes[c]['crop']}_{classes[c]['organ']}" != h]
                    assert not bad or not classes, f"classes not in classes.yaml for this head: {bad}"
                except Exception as e:
                    problems.append(f"{model_dir / 'heads.pt'}: invalid head {h} ({e!r})")
            problems += [f"{model_dir / 'heads.pt'}: no head for enabled {h}" for h in enabled if h not in heads]
        if plant is not None and dim and (plant["W"].numel() != dim or plant["b"].numel() != 1):
            problems.append(f"{model_dir / 'plant_gate.pt'}: invalid (expected W 1x{dim}, b 1)")
        if lesion is not None and dim and (tuple(lesion["W"].shape) != (dim // 2, 1) or lesion["b"].numel() != 1):
            problems.append(f"{model_dir / 'lesion_head.pt'}: invalid (expected W {dim // 2}x1, b 1)")
        if th is not None:
            miss = [k for k in THRESHOLD_KEYS if k not in th]
            miss += [f"ood_threshold.{h}" for h in enabled if h not in (th.get("ood_threshold") or {})]
            if miss:
                problems.append(f"{model_dir / 'thresholds.json'}: invalid (missing {', '.join(miss)})")
            elif th["ood_method"] not in OOD_METHODS:
                problems.append(f"{model_dir / 'thresholds.json'}: invalid (ood_method {th['ood_method']!r}, "
                                f"expected one of {OOD_METHODS})")
            fg_min = th.setdefault("fg_min", FG_MIN)               # optional: older artefacts predate fg_gate.py
            if isinstance(fg_min, bool) or not isinstance(fg_min, (int, float)) or not 0.0 <= fg_min < 1.0:
                problems.append(f"{model_dir / 'thresholds.json'}: invalid (fg_min {fg_min!r}, expected 0 <= fg_min < 1)")
        if problems:
            raise ArtefactError(problems)

        import timm
        device = device or _device()
        name = version.get("backbone", DEFAULT_BACKBONE)
        create = lambda: timm.create_model(name, pretrained=True, num_classes=0, dynamic_img_size=True)  # noqa: E731
        backbone = create()
        lesion_backbone, finetuned = None, ft_path.exists()
        if finetuned:
            try:
                backbone.load_state_dict(torch.load(ft_path, map_location="cpu"))
            except Exception as e:
                raise ArtefactError([f"{ft_path}: invalid ({e})"]) from e
            lesion_backbone = create().eval().to(device)               # original weights for the 448 lesion path
        backbone = backbone.eval().to(device)
        dev = lambda t: t.detach().float().to(device)
        return cls(
            model_version=str(version["model_version"]), backbone_name=name, backbone=backbone, device=device,
            lesion_backbone=lesion_backbone or backbone, finetuned=finetuned,
            classes=classes, enabled_heads=enabled, thresholds=th, skip_cam_for_uncertain=skip_cam_for_uncertain,
            heads={h: {"W": dev(v["W"]), "b": dev(v["b"]), "T": float(v["T"]), "classes": list(v["classes"])}
                   for h, v in heads.items()},
            plant_W=dev(plant["W"]).reshape(1, -1), plant_b=dev(plant["b"]).reshape(1),
            lesion_W=dev(lesion["W"]), lesion_b=dev(lesion["b"]).reshape(1),
            foreground=Foreground(rembg_model),
        )

    def warmup(self) -> None:
        """One 224 pass, one 448 pass, one Grad-CAM pass (and the rembg session) on a blank image (TDD 6.2)."""
        im = Image.new("RGB", (IMG_SIZE, IMG_SIZE), (128, 128, 128))
        h = next(iter(self.heads.values()))
        with MODEL_LOCK:
            self.foreground.mask(im)
            x = to_tensor(im, IMG_SIZE)[None].to(self.device)
            with torch.inference_mode():
                features(self.backbone, x)
            lesion_map(self.lesion_backbone, self.lesion_W, self.lesion_b, im, self.device)
            grad_cam(self.backbone, h["W"], h["b"], x, 0, im.size)

    # ---------- request ----------

    def run(self, image_bytes: bytes, crop: str, organ: str) -> PipelineResult:
        """TDD 6.1. Never raises: any exception becomes status error / reason internal."""
        t0 = time.perf_counter()
        r = PipelineResult(status="error", reason="internal", head=f"{crop}_{organ}", model_version=self.model_version)
        try:
            with MODEL_LOCK:
                self._run(image_bytes, organ, r)
        except Exception:
            log.exception("pipeline failed (head %s)", r.head)
            r.status, r.reason, r.top = "error", "internal", []
            r.severity_pct = r.severity_band = r.severity_note = r.lesion_overlay = r.cam_overlay = None
        r.latency_ms = round((time.perf_counter() - t0) * 1000)
        return r

    def _run(self, image_bytes: bytes, organ: str, r: PipelineResult) -> None:
        th = self.thresholds
        im = r.working_image = decode(image_bytes)
        q = assess(im, th["blur_min"])
        r.blur_score, r.brightness = q.blur_score, q.brightness
        if q.reason:
            r.status, r.reason = "bad_quality", q.reason
            return
        fg = self.foreground.mask(im)
        r.foreground_frac = float(fg.mean())
        if r.foreground_frac < th.get("fg_min", FG_MIN):
            r.status, r.reason = "bad_quality", "no_subject"
            return

        head = self.heads[r.head]
        x = to_tensor(im, IMG_SIZE)[None].to(self.device)
        with torch.inference_mode():
            f = features(self.backbone, x)                                           # (1, 2D), full image
            r.plant_prob = float(torch.sigmoid(f @ self.plant_W.T + self.plant_b))
            if r.plant_prob < th["plant_min"]:
                r.status, r.reason = "not_plant", "not_plant"
                return
            z = f @ head["W"].T + head["b"]                                          # uncalibrated logits
            probs = torch.softmax(z / head["T"], dim=1)[0].float().cpu()
            r.ood_score = float(energy_score(z)[0])                                  # T = 1, not calibrated
        r.ood_threshold = float(th["ood_threshold"][r.head])
        p, idx = torch.topk(probs, min(3, probs.numel()))
        r.top = [{"class_id": head["classes"][i], "prob": float(v)} for v, i in zip(p.tolist(), idx.tolist())]
        top1 = int(idx[0])

        r.status, r.reason = decide_status(r.ood_score, r.ood_threshold, r.top[0]["prob"], th["confidence_min"])
        if r.status == "ok":
            sev = decide_severity(organ, self.classes[r.top[0]["class_id"]], fg,
                                  lambda: lesion_map(self.lesion_backbone, self.lesion_W, self.lesion_b, im, self.device),
                                  th["lesion_min"])
            r.severity_pct, r.severity_band, r.severity_note = sev.pct, sev.band, sev.note
            if sev.lesion_mask is not None:
                r.lesion_overlay = render_lesion_overlay(im, sev.lesion_mask, fg)
        if r.status != "uncertain" or not self.skip_cam_for_uncertain:
            r.cam_overlay = render_cam_overlay(im, grad_cam(self.backbone, head["W"], head["b"], x, top1, im.size))
