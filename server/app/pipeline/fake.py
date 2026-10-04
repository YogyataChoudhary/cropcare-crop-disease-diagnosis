"""Fake pipeline for API tests and `seed.py --sample --fake` (doc 06 phase 4): no models, same interface.

Status comes from the regression fixtures: an upload of `server/tests/fixtures/<name>.jpg` returns that
fixture's expected result (expected.json), which covers ok, uncertain, unknown, not_plant and bad_quality.
Uploads match byte-identically first, then by a 16 x 16 grayscale thumbnail (same aspect ratio within 3%,
mean absolute difference <= THUMB_MAX_DIFF), so the fixtures still match after the app's resize and JPEG
re-encode (TDD 10.2) when they are picked from a phone gallery. Bytes that do not decode give `error / internal`, as the real pipeline does. Any other image gives
`ok` for the first diseased class of the requested head. Quality scores are measured for real; the other
scores are canned. Overlays use the real renderers on synthetic masks.
"""
import hashlib
import json
import logging
import time
from pathlib import Path

import numpy as np
import yaml
from PIL import Image

from .model import MODEL_LOCK, PipelineResult
from .quality import assess, decode
from .severity import band_for, render_lesion_overlay
from .explain import render_cam_overlay

log = logging.getLogger(__name__)
FAKE_VERSION = "fake"
OOD_THRESHOLD = -6.0
DEFAULT_PCT = 18                                         # moderate band for unmatched images
THUMB_SIDE = 16
THUMB_MAX_DIFF = 8.0                                     # gray levels (0-255); re-encodes differ by ~1 to 3
ASPECT_TOL = 0.03


def _thumb(im) -> tuple[float, np.ndarray]:
    """(aspect ratio, 16 x 16 grayscale thumbnail as float32) of an EXIF-transposed RGB image."""
    w, h = im.size
    g = im.convert("L").resize((THUMB_SIDE, THUMB_SIDE), Image.BILINEAR)
    return w / h, np.asarray(g, dtype=np.float32)


class FakePipeline:
    model_version = FAKE_VERSION

    def __init__(self, classes: dict, enabled_heads: list[str], fixtures: dict[str, dict],
                 thumbs: list[tuple[float, np.ndarray, dict]] | None = None):
        self.classes, self.enabled_heads, self.fixtures = classes, enabled_heads, fixtures
        self.thumbs = thumbs or []
        self.calls = 0

    @classmethod
    def load(cls, classes_yaml: Path, fixtures_dir: Path) -> "FakePipeline":
        tax = yaml.safe_load(Path(classes_yaml).read_text())
        classes = {c["id"]: c for c in tax["classes"]}
        enabled = [f"{c}_{o}" for c, organs in tax["organs"].items() for o, v in organs.items() if v.get("enabled")]
        fixtures: dict[str, dict] = {}
        thumbs: list[tuple[float, np.ndarray, dict]] = []
        exp_path = Path(fixtures_dir) / "expected.json"
        if exp_path.exists():
            for name, exp in json.loads(exp_path.read_text()).items():
                f = Path(fixtures_dir) / f"{name}.jpg"
                if "skipped" not in exp and f.exists():
                    data = f.read_bytes()
                    entry = {"name": name, **exp}
                    fixtures[hashlib.sha1(data).hexdigest()] = entry
                    thumbs.append((*_thumb(decode(data)), entry))
        return cls(classes, enabled, fixtures, thumbs)

    def match(self, image_bytes: bytes, im) -> dict | None:
        """The fixture this upload is (exact bytes, else a near-identical thumbnail), or None."""
        exp = self.fixtures.get(hashlib.sha1(image_bytes).hexdigest())
        if exp is not None or not self.thumbs:
            return exp
        aspect, t = _thumb(im)
        best, best_d = None, THUMB_MAX_DIFF
        for a, ft, entry in self.thumbs:
            if abs(a - aspect) > ASPECT_TOL * max(a, aspect):
                continue
            d = float(np.abs(ft - t).mean())
            if d <= best_d:
                best, best_d = entry, d
        return best

    def warmup(self) -> None:
        pass

    # ---------- request ----------

    def _head_classes(self, head: str) -> list[str]:
        return [cid for cid, c in self.classes.items() if f"{c['crop']}_{c['organ']}" == head]

    def _default_class(self, head: str) -> str:
        ids = self._head_classes(head)
        for pick in (lambda c: c["severity"], lambda c: not c["healthy"], lambda c: True):
            hit = [i for i in ids if pick(self.classes[i])]
            if hit:
                return hit[0]
        raise ValueError(f"no classes for head {head}")

    def _top3(self, head: str, top1: str, p1: float) -> list[dict]:
        rest = [c for c in self._head_classes(head) if c != top1][:2]
        left = 1.0 - p1
        probs = [left * 0.7, left * 0.3][:len(rest)]
        return [{"class_id": top1, "prob": p1}] + [{"class_id": c, "prob": p} for c, p in zip(rest, probs)]

    def run(self, image_bytes: bytes, crop: str, organ: str) -> PipelineResult:
        t0 = time.perf_counter()
        head = f"{crop}_{organ}"
        r = PipelineResult(status="error", reason="internal", head=head, model_version=self.model_version)
        try:
            with MODEL_LOCK:
                self.calls += 1
                self._run(image_bytes, crop, organ, r)
        except Exception:
            log.exception("fake pipeline failed (head %s)", head)
            r.status, r.reason, r.top = "error", "internal", []
            r.severity_pct = r.severity_band = r.severity_note = r.lesion_overlay = r.cam_overlay = None
        r.latency_ms = round((time.perf_counter() - t0) * 1000)
        return r

    def _run(self, image_bytes: bytes, crop: str, organ: str, r: PipelineResult) -> None:
        im = r.working_image = decode(image_bytes)                      # raises on garbage -> error/internal
        q = assess(im, 33.1)
        r.blur_score, r.brightness = q.blur_score, q.brightness
        exp = self.match(image_bytes, im)
        if exp is None:
            exp = {"status": "ok", "reason": None, "top1": self._default_class(r.head)}
        status, top1 = exp["status"], exp.get("top1")
        if top1 is not None and (top1 not in self.classes or
                                 f"{self.classes[top1]['crop']}_{self.classes[top1]['organ']}" != r.head):
            top1 = self._default_class(r.head)                          # fixture sent with another crop
        r.status, r.reason = status, exp.get("reason")
        if status == "bad_quality":
            r.foreground_frac = 0.04 if r.reason == "no_subject" else None
            return
        r.foreground_frac = 0.42
        r.plant_prob = 0.03 if status == "not_plant" else 0.99
        if status == "not_plant":
            return
        r.ood_threshold = OOD_THRESHOLD
        r.ood_score = OOD_THRESHOLD + (1.5 if status == "unknown" else -2.0)
        p1 = {"ok": 0.91, "uncertain": 0.48, "unknown": 0.55}[status]
        r.top = self._top3(r.head, top1, p1)
        if status == "ok":
            cls = self.classes[top1]
            if organ == "tuber":
                r.severity_note = "not_applicable"
            elif cls["healthy"]:
                r.severity_pct, r.severity_band = 0, "healthy"
            elif cls["severity"]:
                pct = exp.get("severity_pct") if exp.get("severity_pct") is not None else DEFAULT_PCT
                r.severity_pct, r.severity_band = int(pct), band_for(int(pct))
                fg, lesion = self._masks(im.size, pct)
                r.lesion_overlay = render_lesion_overlay(im, lesion, fg)
            else:
                r.severity_note = "not_measured_for_class"
        r.cam_overlay = render_cam_overlay(im, self._cam(im.size))

    @staticmethod
    def _masks(size, pct):
        w, h = size
        yy, xx = np.mgrid[:h, :w]
        fg = ((xx - w / 2) / (w * 0.45)) ** 2 + ((yy - h / 2) / (h * 0.45)) ** 2 <= 1
        lesion = fg & (((xx - w * 0.4) / (w * 0.45)) ** 2 + ((yy - h * 0.4) / (h * 0.45)) ** 2
                       <= max(pct, 1) / 100.0)
        return fg, lesion

    @staticmethod
    def _cam(size):
        w, h = size
        yy, xx = np.mgrid[:h, :w]
        return np.clip(1 - np.hypot((xx - w * 0.5) / w, (yy - h * 0.45) / h) * 2.2, 0, 1)
