"""Model input transform (TDD 5.3) and feature vector (TDD 6.2). Must match ml/common.py numerically."""
import numpy as np
import torch
from PIL import Image

MEAN = (0.485, 0.456, 0.406)
STD = (0.229, 0.224, 0.225)
PAD_RGB = (124, 116, 104)


def pad_to_square(im: Image.Image) -> Image.Image:
    w, h = im.size
    s = max(w, h)
    out = Image.new("RGB", (s, s), PAD_RGB)
    out.paste(im, ((s - w) // 2, (s - h) // 2))
    return out


def to_tensor(im: Image.Image, size: int) -> torch.Tensor:
    """Pad to square with the ImageNet mean colour, bicubic resize, normalise -> (3, size, size)."""
    im = pad_to_square(im.convert("RGB")).resize((size, size), Image.BICUBIC)
    x = torch.from_numpy(np.asarray(im, dtype=np.float32) / 255.0).permute(2, 0, 1)
    return (x - torch.tensor(MEAN)[:, None, None]) / torch.tensor(STD)[:, None, None]


def unpad(m: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """Crop a map in the padded square frame back to the image region and resize it to size=(w, h)."""
    import cv2
    w, h = size
    s, n = max(w, h), m.shape[0]
    x0, y0 = round((s - w) // 2 * n / s), round((s - h) // 2 * n / s)
    x1, y1 = x0 + max(1, round(w * n / s)), y0 + max(1, round(h * n / s))
    return cv2.resize(np.ascontiguousarray(m[y0:y1, x0:x1], dtype=np.float32), (w, h), interpolation=cv2.INTER_LINEAR)


def features(model: torch.nn.Module, x: torch.Tensor) -> torch.Tensor:
    """f = L2norm(concat(CLS, mean patch tokens)), skipping CLS + register tokens (TDD 6.2)."""
    tokens = model.forward_features(x)
    n = model.num_prefix_tokens
    return torch.nn.functional.normalize(torch.cat([tokens[:, 0], tokens[:, n:].mean(1)], dim=1), dim=1)
