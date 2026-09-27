"""Decode and quality gate (TDD 6.3)."""
import io
from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image, ImageOps

WORK_LONG_SIDE = 1024
DARK_MAX, BRIGHT_MIN = 40.0, 220.0


@dataclass
class Quality:
    blur_score: float
    brightness: float
    reason: str | None          # blurry | too_dark | too_bright | None (pass)


def decode(image_bytes: bytes) -> Image.Image:
    """Decode, EXIF-transpose, RGB; resize so the long side is 1,024 px (never upscale)."""
    with Image.open(io.BytesIO(image_bytes)) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
    return working_image(im)


def working_image(im: Image.Image) -> Image.Image:
    w, h = im.size
    if max(w, h) <= WORK_LONG_SIDE:
        return im
    k = WORK_LONG_SIDE / max(w, h)
    return im.resize((max(1, round(w * k)), max(1, round(h * k))), Image.BICUBIC)


def assess(im: Image.Image, blur_min: float) -> Quality:
    """Laplacian variance and mean gray on the working image. Exposure is checked first, since a
    black or white frame also has no texture and would otherwise always read as blurry."""
    gray = cv2.cvtColor(np.asarray(im.convert("RGB")), cv2.COLOR_RGB2GRAY)
    blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    bright = float(gray.mean())
    reason = ("too_dark" if bright < DARK_MAX else "too_bright" if bright > BRIGHT_MIN
              else "blurry" if blur < blur_min else None)
    return Quality(blur, bright, reason)
