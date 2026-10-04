"""Shared ML helpers: config, manifest IO, the model input transform (TDD 5.3) and DINOv2 features (TDD 6.2)."""
import csv
import os
from pathlib import Path

import numpy as np
import torch
import yaml
from PIL import Image

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CACHE = DATA / "cache" / "256"
EMB = DATA / "emb"
REPORTS = DATA / "reports"
MANIFEST = DATA / "manifest.csv"
MODELS = ROOT / "models"
CFG = yaml.safe_load((ROOT / "ml" / "config.yaml").read_text())
MEAN = (0.485, 0.456, 0.406)
STD = (0.229, 0.224, 0.225)
DEVICE = "mps" if torch.backends.mps.is_available() else "cpu"


def read_manifest():
    with MANIFEST.open() as f:
        return list(csv.DictReader(f))


def write_manifest(rows):
    tmp = MANIFEST.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    tmp.replace(MANIFEST)


def pad_to_square(im: Image.Image) -> Image.Image:
    w, h = im.size
    s = max(w, h)
    out = Image.new("RGB", (s, s), tuple(CFG["pad_rgb"]))
    out.paste(im, ((s - w) // 2, (s - h) // 2))
    return out


def to_tensor(im: Image.Image, size: int) -> torch.Tensor:
    """Pad to square with the ImageNet mean colour, bicubic resize, normalise (identical everywhere)."""
    im = pad_to_square(im.convert("RGB")).resize((size, size), Image.BICUBIC)
    x = torch.from_numpy(np.asarray(im, dtype=np.float32) / 255.0).permute(2, 0, 1)
    return (x - torch.tensor(MEAN)[:, None, None]) / torch.tensor(STD)[:, None, None]


def load_backbone(name: str | None = None, weights=None):
    """timm backbone in eval mode; `weights` = a full state dict file (backbone_finetuned.pt, TDD 12.5)."""
    import timm
    m = timm.create_model(name or CFG["backbone"], pretrained=True, num_classes=0, dynamic_img_size=True)
    if weights:
        m.load_state_dict(torch.load(weights, map_location="cpu"))
    return m.eval().to(DEVICE)


def add_dir_args(ap):
    """--emb-dir / --model-dir / --report-dir; the defaults are the frozen model's (make train unchanged)."""
    ap.add_argument("--emb-dir", type=Path, default=EMB)
    ap.add_argument("--model-dir", type=Path, default=MODELS)
    ap.add_argument("--report-dir", type=Path, default=REPORTS)


def features(model, x: torch.Tensor) -> torch.Tensor:
    """f = L2norm(concat(CLS, mean of patch tokens)); skips the 4 register tokens."""
    tokens = model.forward_features(x)
    n_prefix = getattr(model, "num_prefix_tokens", 5)
    f = torch.cat([tokens[:, 0], tokens[:, n_prefix:].mean(1)], dim=1)
    return torch.nn.functional.normalize(f, dim=1)


class CacheDataset(torch.utils.data.Dataset):
    def __init__(self, files, size):
        self.files, self.size = files, size

    def __len__(self):
        return len(self.files)

    def __getitem__(self, i):
        with Image.open(self.files[i]) as im:
            return to_tensor(im, self.size)


def embed_files(files, size=224, batch=None, model=None):
    """Return float16 features (N, 2D) for image files, in order."""
    model = model or load_backbone()
    dl = torch.utils.data.DataLoader(CacheDataset(files, size), batch_size=batch or CFG["batch_224"],
                                     num_workers=CFG["num_workers"], persistent_workers=False)
    out = []
    with torch.inference_mode():
        for i, x in enumerate(dl):
            out.append(features(model, x.to(DEVICE)).cpu().to(torch.float16).numpy())
            if i % 100 == 0:
                print(f"  embedded {min((i + 1) * dl.batch_size, len(files))}/{len(files)}", flush=True)
    return np.concatenate(out) if out else np.zeros((0, 2 * model.num_features), np.float16)
