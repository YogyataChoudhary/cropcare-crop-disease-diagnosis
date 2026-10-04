"""Foreground mask, lesion map, severity % and band, lesion overlay (TDD 6.8, Data Model 4.3, Design System 8.3)."""
import logging
from dataclasses import dataclass
from typing import Callable

import cv2
import numpy as np
import torch
from PIL import Image

from .transform import to_tensor, unpad

log = logging.getLogger(__name__)
LESION_SIZE = 448
ACCENT_MID = (0xF6, 0xA0, 0x6B)
ACCENT_DEEPEST = (0x40, 0x23, 0x10)
SAGE_PALE = (0xE1, 0xEE, 0xCC)
LESION_ALPHA = 0.45


# ---------- foreground (step 1) ----------

def clean_mask(alpha: np.ndarray) -> np.ndarray:
    """alpha > 0.5 -> largest connected component -> holes filled (floodFill from the border)."""
    a = alpha.astype(np.float32)
    if a.max() > 1.0:
        a = a / 255.0
    m = (a > 0.5).astype(np.uint8)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    if n <= 1:
        return np.zeros(m.shape, bool)
    m = (labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8) * 255
    h, w = m.shape
    ff = np.zeros((h + 2, w + 2), np.uint8)
    ff[1:-1, 1:-1] = m
    cv2.floodFill(ff, np.zeros((h + 4, w + 4), np.uint8), (0, 0), 255)
    return (m > 0) | (ff[1:-1, 1:-1] == 0)          # pixels the border fill never reached are holes


class Foreground:
    """rembg session created once (TDD 6.8 step 1); falls back to u2netp if the named model fails to load."""

    def __init__(self, model_name: str = "u2net"):
        self.model_name = model_name
        self._session = None

    @property
    def session(self):
        if self._session is None:
            import onnxruntime
            from rembg import new_session
            # onnxruntime's telemetry thread aborts the process at exit (recursive_mutex crash) and uploads usage data
            onnxruntime.disable_telemetry_events()
            try:
                self._session = new_session(self.model_name)
            except Exception:
                if self.model_name == "u2netp":
                    raise
                log.exception("rembg %s failed to load; falling back to u2netp", self.model_name)
                self.model_name, self._session = "u2netp", new_session("u2netp")
        return self._session

    def mask(self, im: Image.Image) -> np.ndarray:
        from rembg import remove
        alpha = np.asarray(remove(im, session=self.session, only_mask=True).convert("L"))
        if alpha.shape != (im.height, im.width):
            alpha = cv2.resize(alpha, im.size, interpolation=cv2.INTER_LINEAR)
        return clean_mask(alpha)


# ---------- lesion map (step 2) ----------

def lesion_map(model: torch.nn.Module, W: torch.Tensor, b: torch.Tensor, im: Image.Image, device) -> np.ndarray:
    """P(lesion) per pixel at the working size: DINOv2 at 448 -> 32x32 patch logits -> bilinear 448 -> un-pad."""
    x = to_tensor(im, LESION_SIZE)[None].to(device)
    with torch.inference_mode():
        t = model.forward_features(x)[:, model.num_prefix_tokens:]              # (1, 1024, D)
        g = int(round(t.shape[1] ** 0.5))
        p = torch.sigmoid(t @ W + b).reshape(1, 1, g, g)
        p = torch.nn.functional.interpolate(p, size=(LESION_SIZE, LESION_SIZE), mode="bilinear", align_corners=False)
    return unpad(p[0, 0].float().cpu().numpy(), im.size)


# ---------- severity (steps 3-4) ----------

def compute_severity(lesion_prob: np.ndarray, fg_mask: np.ndarray, lesion_min: float) -> int:
    """% of foreground pixels with P(lesion) > lesion_min, rounded; floor 1 (only called for diseased classes)."""
    fg = int(fg_mask.sum())
    lesion = int(((lesion_prob > lesion_min) & fg_mask).sum())
    return max(1, round(100.0 * lesion / max(fg, 1)))


def band_for(pct: int) -> str:
    """Data Model 4.3."""
    if pct <= 0:
        return "healthy"
    return "mild" if pct <= 10 else "moderate" if pct <= 25 else "severe" if pct <= 50 else "critical"


@dataclass
class Severity:
    pct: int | None
    band: str | None
    note: str | None                 # not_applicable | not_measured_for_class | None
    lesion_mask: np.ndarray | None   # bool, lesion pixels inside the foreground; set only when measured


def decide_severity(organ: str, cls: dict, fg_mask: np.ndarray, lesion_fn: Callable[[], np.ndarray],
                    lesion_min: float) -> Severity:
    """TDD 6.8 precedence: tuber -> healthy -> severity:true -> not measured. lesion_fn is called only when measured."""
    if organ == "tuber":
        return Severity(None, None, "not_applicable", None)
    if cls.get("healthy"):
        return Severity(0, "healthy", None, None)
    if cls.get("severity"):
        prob = lesion_fn()
        pct = compute_severity(prob, fg_mask, lesion_min)
        return Severity(pct, band_for(pct), None, (prob > lesion_min) & fg_mask)
    return Severity(None, None, "not_measured_for_class", None)


# ---------- overlay (Design System 8.3) ----------

def _contours(mask: np.ndarray):
    return cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]


def render_lesion_overlay(im: Image.Image, lesion_mask: np.ndarray, fg_mask: np.ndarray) -> Image.Image:
    """Lesions accentMid at 45%, lesion contours 2 px accentDeepest, leaf outline 2 px sagePale."""
    out = np.asarray(im.convert("RGB"), dtype=np.float32).copy()
    out[lesion_mask] = out[lesion_mask] * (1 - LESION_ALPHA) + np.array(ACCENT_MID, np.float32) * LESION_ALPHA
    out = np.ascontiguousarray(out.round().clip(0, 255).astype(np.uint8))
    cv2.drawContours(out, _contours(fg_mask), -1, SAGE_PALE, 2)
    cv2.drawContours(out, _contours(lesion_mask), -1, ACCENT_DEEPEST, 2)
    return Image.fromarray(out)
