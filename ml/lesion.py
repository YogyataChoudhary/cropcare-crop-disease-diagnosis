"""Phase 3 step 3: linear lesion head on DINOv2 patch tokens at 448 (TDD 6.8), trained on PlantSeg v7.

Stages (all by default):
  extract  448 patch tokens: train -> 128 sampled patches per image; val and in-scope test -> all 1,024
  train    linear 768 -> 1, BCE with soft targets, AdamW lr 1e-3, 5 epochs, batch 4,096
  eval     choose lesion_min on val (0.30..0.70 step 0.05, max lesion IoU); E9 on the 12 in-scope test classes
Usage: python ml/lesion.py [--stage extract|train|eval] [--pos-weight 3]
Writes models/lesion_head.pt, data/reports/lesion.json; lesion_min goes to thresholds.json via thresholds.py.
"""
import argparse
import csv
import json

import numpy as np
import torch
from PIL import Image, ImageOps

from common import CFG, DATA, DEVICE, EMB, REPORTS, ROOT, load_backbone, pad_to_square, to_tensor

PS = DATA / "raw" / "plantseg" / "plantseg"
OUT = EMB / "lesion"
SIZE, GRID, PATCH = CFG["lesion_img_size"], CFG["lesion_img_size"] // 14, 14
IN_SCOPE = {"tomato bacterial leaf spot", "tomato early blight", "tomato late blight", "tomato leaf mold",
            "tomato mosaic virus", "tomato septoria leaf spot", "tomato yellow leaf curl virus",
            "potato early blight", "potato late blight", "corn gray leaf spot", "corn northern leaf blight",
            "corn rust"}
SPLIT_DIR = {"Training": "train", "Validation": "val", "Test": "test"}


def items(split):
    rows = csv.DictReader(open(PS / "Metadata.csv", encoding="utf-8-sig"))
    out = [r for r in rows if SPLIT_DIR[r["Split"]] == split]
    if split == "test":
        out = [r for r in out if r["Disease"] in IN_SCOPE]
    return out


def load_pair(r, split):
    d = SPLIT_DIR[r["Split"]]
    with Image.open(PS / "images" / d / r["Name"]) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
    with Image.open(PS / "annotations" / d / r["Label file"]) as m:
        m = (np.asarray(m) > 0).astype(np.uint8) * 255
    mask = Image.fromarray(m)
    if mask.size != im.size:
        mask = mask.resize(im.size, Image.NEAREST)
    # same pad-to-square as the image (pad value 0 = background), then 448
    w, h = im.size
    s = max(w, h)
    mp = Image.new("L", (s, s), 0)
    mp.paste(mask, ((s - w) // 2, (s - h) // 2))
    valid = Image.new("L", (s, s), 0)
    valid.paste(Image.new("L", (w, h), 255), ((s - w) // 2, (s - h) // 2))
    x = to_tensor(im, SIZE)
    m448 = np.asarray(mp.resize((SIZE, SIZE), Image.NEAREST)) > 127
    v448 = np.asarray(valid.resize((SIZE, SIZE), Image.NEAREST)) > 127
    return x, m448, v448


def patch_targets(m448):
    return m448.reshape(GRID, PATCH, GRID, PATCH).mean(axis=(1, 3)).reshape(-1).astype(np.float32)


def tokens(model, x):
    t = model.forward_features(x)
    return t[:, model.num_prefix_tokens:]            # (B, 1024, D)


class PlantSegSet(torch.utils.data.Dataset):
    def __init__(self, its, split):
        self.its, self.split = its, split

    def __len__(self):
        return len(self.its)

    def __getitem__(self, i):
        x, m, v = load_pair(self.its[i], self.split)
        return x, torch.from_numpy(np.packbits(m)), torch.from_numpy(np.packbits(v))


def extract():
    OUT.mkdir(parents=True, exist_ok=True)
    model = load_backbone()
    rng = np.random.default_rng(CFG["seed"])
    for split in ("train", "val", "test"):
        its = items(split)
        dl = torch.utils.data.DataLoader(PlantSegSet(its, split), batch_size=CFG["batch_448"],
                                         num_workers=CFG["num_workers"])
        Xs, Ys, masks, valids = [], [], [], []
        with torch.inference_mode():
            for bi, (x, mp, vp) in enumerate(dl):
                T = tokens(model, x.to(DEVICE)).cpu().to(torch.float16).numpy()
                for t, mk, vk in zip(T, mp.numpy(), vp.numpy()):
                    m = np.unpackbits(mk)[:SIZE * SIZE].reshape(SIZE, SIZE).astype(bool)
                    y = patch_targets(m)
                    if split == "train":
                        pos = np.nonzero(y > 0.5)[0]
                        pos = rng.choice(pos, min(64, len(pos)), replace=False) if len(pos) else pos
                        rest = np.setdiff1d(np.arange(len(y)), pos)
                        pick = np.concatenate([pos, rng.choice(rest, 128 - len(pos), replace=False)])
                        Xs.append(t[pick]); Ys.append(y[pick])
                    else:
                        Xs.append(t); Ys.append(y); masks.append(mk); valids.append(vk)
                if bi % 25 == 0:
                    print(f"  {split} {min((bi + 1) * dl.batch_size, len(its))}/{len(its)}", flush=True)
        np.save(OUT / f"{split}_X.npy", np.concatenate(Xs) if split == "train" else np.stack(Xs))
        np.save(OUT / f"{split}_y.npy", np.concatenate(Ys) if split == "train" else np.stack(Ys))
        if split != "train":
            np.save(OUT / f"{split}_mask.npy", np.stack(masks)); np.save(OUT / f"{split}_valid.npy", np.stack(valids))
            (OUT / f"{split}_names.json").write_text(json.dumps([r["Name"] + "|" + r["Disease"] for r in its]))
        print(f"{split}: {len(its)} images")


def train(pos_weight=None):
    X = torch.from_numpy(np.load(OUT / "train_X.npy")).float()
    y = torch.from_numpy(np.load(OUT / "train_y.npy")).float()
    torch.manual_seed(CFG["seed"])
    head = torch.nn.Linear(X.shape[1], 1)
    opt = torch.optim.AdamW(head.parameters(), lr=1e-3)
    pw = torch.tensor([pos_weight]) if pos_weight else None
    for epoch in range(5):
        perm = torch.randperm(len(X))
        tot = 0.0
        for s in range(0, len(X), 4096):
            i = perm[s:s + 4096]
            loss = torch.nn.functional.binary_cross_entropy_with_logits(head(X[i]).squeeze(1), y[i], pos_weight=pw)
            opt.zero_grad(); loss.backward(); opt.step()
            tot += float(loss) * len(i)
        print(f"epoch {epoch}: loss {tot / len(X):.4f}")
    (ROOT / "models").mkdir(exist_ok=True)
    torch.save({"W": head.weight.detach().T.contiguous(), "b": head.bias.detach()}, ROOT / "models/lesion_head.pt")


def prob_maps(split):
    h = torch.load(ROOT / "models/lesion_head.pt")
    X = torch.from_numpy(np.load(OUT / f"{split}_X.npy")).float()          # (N, 1024, D)
    p = torch.sigmoid(X @ h["W"] + h["b"]).reshape(-1, 1, GRID, GRID)
    return torch.nn.functional.interpolate(p, size=(SIZE, SIZE), mode="bilinear", align_corners=False)[:, 0].numpy()


def iou_at(P, M, V, t):
    inter = union = 0
    for p, m, v in zip(P, M, V):
        pr = (p > t) & v
        gt = m & v
        inter += (pr & gt).sum(); union += (pr | gt).sum()
    return inter / max(union, 1)


def unpack(split, key):
    a = np.load(OUT / f"{split}_{key}.npy")
    return np.unpackbits(a, axis=1)[:, :SIZE * SIZE].reshape(-1, SIZE, SIZE).astype(bool)


def evaluate():
    Pv, Mv, Vv = prob_maps("val"), unpack("val", "mask"), unpack("val", "valid")
    grid = [round(0.30 + 0.05 * k, 2) for k in range(9)]
    ious = {t: float(iou_at(Pv, Mv, Vv, t)) for t in grid}
    t = max(ious, key=ious.get)
    Pt, Mt, Vt = prob_maps("test"), unpack("test", "mask"), unpack("test", "valid")
    names = json.loads((OUT / "test_names.json").read_text())
    per = {}
    for d in sorted({n.split("|")[1] for n in names}):
        k = [i for i, n in enumerate(names) if n.endswith("|" + d)]
        per[d] = {"n": len(k), "iou": round(float(iou_at(Pt[k], Mt[k], Vt[k], t)), 4)}
    rep = {"lesion_min": t, "val_iou_by_threshold": {str(k): round(v, 4) for k, v in ious.items()},
           "test_iou": round(float(iou_at(Pt, Mt, Vt, t)), 4), "n_test": len(names), "per_disease": per,
           "metric": "cumulative lesion IoU over the 12 in-scope PlantSeg test classes, un-padded 448 frame"}
    (REPORTS / "lesion.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: rep[k] for k in ("lesion_min", "test_iou", "n_test")}), per)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["extract", "train", "eval"])
    ap.add_argument("--pos-weight", type=float)
    a = ap.parse_args()
    if a.stage in (None, "extract"):
        extract()
    if a.stage in (None, "train"):
        train(a.pos_weight)
    if a.stage in (None, "eval"):
        evaluate()
