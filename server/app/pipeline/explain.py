"""Grad-CAM heatmap (TDD 6.10) and its overlay ramp (Design System 8.3)."""
import numpy as np
import torch
from PIL import Image

from .transform import features, unpad

# (value, RGB, alpha); linear interpolation between stops, 0 is transparent
RAMP = [(0.0, (0xFF, 0xE1, 0xD0), 0.0), (0.4, (0xFF, 0xE1, 0xD0), 0.35),
        (0.7, (0xF6, 0xA0, 0x6B), 0.55), (1.0, (0xC6, 0x71, 0x39), 0.70)]


class HeadModel(torch.nn.Module):
    """224 input -> feature f (as ml/common.features) -> head logits x @ W.T + b."""

    def __init__(self, backbone: torch.nn.Module, W: torch.Tensor, b: torch.Tensor):
        super().__init__()
        self.backbone, self.W, self.b = backbone, W, b

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return features(self.backbone, x) @ self.W.T + self.b


def reshape_transform(n_prefix: int):
    """Drop CLS + register tokens, (B, N, D) -> (B, D, g, g)."""
    def f(t: torch.Tensor) -> torch.Tensor:
        t = t[:, n_prefix:]
        g = int(round(t.shape[1] ** 0.5))
        return t.reshape(t.shape[0], g, g, t.shape[2]).permute(0, 3, 1, 2)
    return f


def grad_cam(backbone: torch.nn.Module, W: torch.Tensor, b: torch.Tensor, x: torch.Tensor, target: int,
             size: tuple[int, int]) -> np.ndarray:
    """CAM in [0, 1] for class index `target`, un-padded to the working size. x: (1, 3, 224, 224) on device."""
    from pytorch_grad_cam import GradCAM
    from pytorch_grad_cam.utils.model_targets import ClassifierOutputTarget
    with torch.inference_mode(False), torch.enable_grad():
        with GradCAM(model=HeadModel(backbone, W, b), target_layers=[backbone.blocks[-1].norm1],
                     reshape_transform=reshape_transform(backbone.num_prefix_tokens)) as cam:
            m = cam(input_tensor=x.clone(), targets=[ClassifierOutputTarget(int(target))])[0]
    backbone.zero_grad(set_to_none=True)
    return np.clip(unpad(m, size), 0.0, 1.0)


def ramp(cam: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Map values in [0, 1] to (RGB float (H, W, 3), alpha (H, W)) by the ramp stops."""
    xs = [s[0] for s in RAMP]
    rgb = np.stack([np.interp(cam, xs, [s[1][c] for s in RAMP]) for c in range(3)], axis=-1)
    return rgb, np.interp(cam, xs, [s[2] for s in RAMP])


def render_cam_overlay(im: Image.Image, cam: np.ndarray) -> Image.Image:
    base = np.asarray(im.convert("RGB"), dtype=np.float32)
    rgb, a = ramp(np.clip(cam, 0.0, 1.0))
    out = base * (1 - a[..., None]) + rgb * a[..., None]
    return Image.fromarray(out.round().clip(0, 255).astype(np.uint8))
