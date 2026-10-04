"""Phase 3b step 5: partial fine-tuning fallback (TDD 12.5), taken because E4 = 33.3% < 60% for 2026.10.2.

Trains the last 4 transformer blocks + the final norm of the DINOv2 ViT-B backbone jointly with the 4 linear heads
(initialised from models/heads.pt; each image's loss is computed on its own head's logits). Compositing off.
AdamW (lr 1e-5 blocks, 1e-3 heads, weight decay 0.05), per-step cosine schedule, 8 epochs, batch 32, fp32,
label smoothing 0.1. Class-balanced sampler: classes uniform within a head, heads drawn in proportion to their
train size; one epoch = len(train) draws with replacement.
Augmentations on the pad-to-square image (TDD 5.3 geometry): random resized crop 224 (scale 0.6-1.0, bicubic),
horizontal and vertical flips, rotation +-20 deg (filled with the pad colour), colour jitter 0.2 (brightness,
contrast, saturation; no hue shift, disease colour is the signal), ImageNet normalisation.
Images: data/cache/256/<image_id>.jpg (what embed/dedup use). Train split only; val is monitored, never selected on:
the weights after the last epoch are the result.

Stages (run from ml/):
  python finetune.py                 train (resumes from data/finetune/last.pt), then export
  python finetune.py --bench 60      throughput check only (nothing saved)
  python finetune.py --stage export  models_ft/backbone_finetuned.pt (full backbone state dict) from last.pt
  python finetune.py --stage compare frozen (models/, data/emb) vs fine-tuned (models_ft/, data/emb_ft):
                                     Tomato-Village (field_dev) top-1/top-3, val/test accuracy per head, ECE, E8
                                     -> data/reports/finetune_compare.json. PlantDoc is never loaded.
Log: data/reports/finetune.log.
"""
import argparse
import json
import math
import time
from datetime import datetime, timezone

import numpy as np
import torch
from PIL import Image
from torchvision import transforms

from common import CACHE, CFG, DATA, DEVICE, MEAN, REPORTS, ROOT, STD, CacheDataset, features, load_backbone, \
    pad_to_square, read_manifest

FT_DIR = DATA / "finetune"
LOG = REPORTS / "finetune.log"
MODELS_FT = ROOT / "models_ft"
N_BLOCKS, EPOCHS, BATCH = 4, 8, 32
LR_BLOCKS, LR_HEADS, WD, SMOOTH = 1e-5, 1e-3, 0.05, 0.1


def log(msg):
    line = f"{datetime.now():%H:%M:%S} {msg}"
    print(line, flush=True)
    with LOG.open("a") as f:
        f.write(line + "\n")


# ---------------------------------------------------------------- data
def split_rows(split):
    """(files, head index, class index within head) for one split, heads in head_classes() order."""
    from embed import head_classes
    heads = head_classes()
    idx = {c: (hi, k) for hi, cls in enumerate(heads.values()) for k, c in enumerate(cls)}
    rows = [r for r in read_manifest() if r["split"] == split and r["class_id"] in idx]
    files = [CACHE / f'{r["image_id"]}.jpg' for r in rows]
    hd = np.array([idx[r["class_id"]][0] for r in rows], np.int64)
    y = np.array([idx[r["class_id"]][1] for r in rows], np.int64)
    return files, hd, y, list(heads)


def train_transform():
    return transforms.Compose([
        transforms.Lambda(pad_to_square),
        transforms.RandomResizedCrop(CFG["img_size"], scale=(0.6, 1.0), interpolation=transforms.InterpolationMode.BICUBIC),
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.RandomRotation(20, interpolation=transforms.InterpolationMode.BILINEAR, fill=tuple(CFG["pad_rgb"])),
        transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])


class TrainDataset(torch.utils.data.Dataset):
    def __init__(self, files, hd, y):
        self.files, self.hd, self.y, self.tf = files, hd, y, train_transform()

    def __len__(self):
        return len(self.files)

    def __getitem__(self, i):
        with Image.open(self.files[i]) as im:
            x = self.tf(im.convert("RGB"))
        return x, self.hd[i], self.y[i]


def balanced_weights(hd, y):
    """w_i = (n_head / N) / (n_classes_in_head * n_class): heads in proportion to size, classes uniform within."""
    w = np.zeros(len(y))
    for h in np.unique(hd):
        m = hd == h
        cls, cnt = np.unique(y[m], return_counts=True)
        per = dict(zip(cls, cnt))
        w[m] = (m.sum() / len(y)) / (len(cls) * np.array([per[c] for c in y[m]]))
    return torch.from_numpy(w / w.sum())


# ---------------------------------------------------------------- model
def split_forward(model, x, n_train=N_BLOCKS):
    """Same as features(model, x) (common.py), with the frozen first blocks run without autograd."""
    with torch.no_grad():
        t = model.norm_pre(model.patch_drop(model._pos_embed(model.patch_embed(x))))
        for blk in model.blocks[:-n_train]:
            t = blk(t)
    for blk in model.blocks[-n_train:]:
        t = blk(t)
    t = model.norm(t)
    n = model.num_prefix_tokens
    return torch.nn.functional.normalize(torch.cat([t[:, 0], t[:, n:].mean(1)], dim=1), dim=1)


def trainable_params(model):
    return [p for blk in model.blocks[-N_BLOCKS:] for p in blk.parameters()] + list(model.norm.parameters())


def trainable_state(model):
    keys = {f"blocks.{len(model.blocks) - N_BLOCKS + i}." for i in range(N_BLOCKS)}
    return {k: v.detach().cpu().clone() for k, v in model.state_dict().items()
            if k.startswith("norm.") or any(k.startswith(p) for p in keys)}


def make_heads(names):
    h = torch.load(ROOT / "models/heads.pt")
    W = torch.nn.ParameterList([torch.nn.Parameter(h[n]["W"].float().clone()) for n in names])
    b = torch.nn.ParameterList([torch.nn.Parameter(h[n]["b"].float().clone()) for n in names])
    return W, b, [h[n]["classes"] for n in names]


def head_loss(f, hd, y, W, b):
    loss = f.new_zeros(())
    for h in torch.unique(hd).tolist():
        m = hd == h
        z = f[m] @ W[h].T + b[h]
        loss = loss + torch.nn.functional.cross_entropy(z, y[m], label_smoothing=SMOOTH, reduction="sum")
    return loss / len(y)


@torch.inference_mode()
def evaluate_val(model, W, b, files, hd, y, names):
    model.eval()
    dl = torch.utils.data.DataLoader(CacheDataset(files, CFG["img_size"]), batch_size=CFG["batch_224"],
                                     num_workers=CFG["num_workers"])
    F = torch.cat([features(model, x.to(DEVICE)) for x in dl])
    hd_t, y_t = torch.from_numpy(hd).to(DEVICE), torch.from_numpy(y).to(DEVICE)
    out, loss = {}, float(head_loss(F, hd_t, y_t, W, b))
    for k, n in enumerate(names):
        m = hd_t == k
        if m.any():
            out[n] = round(float(((F[m] @ W[k].T + b[k]).argmax(1) == y_t[m]).float().mean()), 4)
    return out, round(loss, 4)


# ---------------------------------------------------------------- train
def train(args):
    torch.manual_seed(CFG["seed"])
    FT_DIR.mkdir(parents=True, exist_ok=True)
    files, hd, y, names = split_rows("train")
    vfiles, vhd, vy, _ = split_rows("val")
    model = load_backbone()
    W, b, _ = make_heads(names)
    W, b = W.to(DEVICE), b.to(DEVICE)
    params_bb = trainable_params(model)
    opt = torch.optim.AdamW([{"params": params_bb, "lr": LR_BLOCKS},
                             {"params": list(W) + list(b), "lr": LR_HEADS}], weight_decay=WD)
    steps_per_epoch = len(files) // BATCH                           # drop_last
    total = EPOCHS * steps_per_epoch
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: 0.5 * (1 + math.cos(math.pi * min(s, total) / total)))
    weights = balanced_weights(hd, y)
    ds = TrainDataset(files, hd, y)

    start, history = 0, []
    ck = FT_DIR / "last.pt"
    if ck.exists() and not args.bench:
        c = torch.load(ck, map_location="cpu")
        model.load_state_dict(c["trainable"], strict=False)
        for p, v in zip(list(W) + list(b), c["heads_W"] + c["heads_b"]):
            p.data.copy_(v.to(DEVICE))
        opt.load_state_dict(c["opt"])
        sched.load_state_dict(c["sched"])
        start, history = c["epoch"], c["history"]
        log(f"resumed from {ck} after epoch {start}")
    if start == 0 and not args.bench:
        tv = time.time()
        acc, vl = evaluate_val(model, W, b, vfiles, vhd, vy, names)
        log(f"epoch 0 (initial heads.pt, frozen backbone): val acc {acc} val loss {vl} ({time.time() - tv:.0f}s)")
    log(f"train {len(files)} images, {steps_per_epoch} steps/epoch, {total} steps, device {DEVICE}, "
        f"trainable backbone params {sum(p.numel() for p in params_bb) / 1e6:.1f} M")

    for epoch in range(start, EPOCHS):
        g = torch.Generator().manual_seed(CFG["seed"] + epoch)
        sampler = torch.utils.data.WeightedRandomSampler(weights, len(files), replacement=True, generator=g)
        dl = torch.utils.data.DataLoader(ds, batch_size=BATCH, sampler=sampler, drop_last=True,
                                         num_workers=CFG["num_workers"], persistent_workers=False)
        model.eval()                                              # no dropout / drop-path in this model
        for blk in model.blocks[-N_BLOCKS:]:
            blk.train()
        t0, tl, run_loss, n_seen = time.time(), time.time(), 0.0, 0
        for step, (x, h, t) in enumerate(dl):
            x, h, t = x.to(DEVICE), h.to(DEVICE), t.to(DEVICE)
            loss = head_loss(split_forward(model, x), h, t, W, b)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            sched.step()
            run_loss += loss.item()
            n_seen += len(t)
            if (step + 1) % 50 == 0:
                ips = n_seen / (time.time() - t0)
                left = (total - (epoch * steps_per_epoch + step + 1)) * BATCH / ips
                log(f"epoch {epoch + 1} step {step + 1}/{steps_per_epoch} loss {run_loss / 50:.4f} "
                    f"lr {sched.get_last_lr()[0]:.2e} {ips:.1f} img/s, ETA train {left / 3600:.2f} h")
                run_loss = 0.0
            if args.bench and step + 1 >= args.bench:
                log(f"bench: {n_seen / (time.time() - t0):.1f} img/s over {step + 1} steps "
                    f"(full run ~{total * BATCH / (n_seen / (time.time() - t0)) / 3600:.2f} h + val passes)")
                return
        train_s, tv = time.time() - t0, time.time()
        acc, vl = evaluate_val(model, W, b, vfiles, vhd, vy, names)
        history.append({"epoch": epoch + 1, "val_acc": acc, "val_loss": vl, "train_s": round(train_s),
                        "img_per_s": round(steps_per_epoch * BATCH / train_s, 1)})
        log(f"epoch {epoch + 1} done in {train_s / 60:.1f} min (val pass {time.time() - tv:.0f}s): val acc {acc} val loss {vl}")
        tmp = FT_DIR / "last.tmp"
        torch.save({"epoch": epoch + 1, "trainable": trainable_state(model), "heads_names": names,
                    "heads_W": [p.detach().cpu() for p in W], "heads_b": [p.detach().cpu() for p in b],
                    "opt": opt.state_dict(), "sched": sched.state_dict(), "history": history}, tmp)
        tmp.replace(ck)
    (REPORTS / "finetune_history.json").write_text(json.dumps(history, indent=1))
    export()


def export():
    """Full backbone state dict (frozen blocks from timm + fine-tuned last blocks and norm)."""
    c = torch.load(FT_DIR / "last.pt", map_location="cpu")
    assert c["epoch"] == EPOCHS, f"training not finished (epoch {c['epoch']})"
    model = load_backbone()
    missing, unexpected = model.load_state_dict(c["trainable"], strict=False)
    assert not unexpected
    MODELS_FT.mkdir(exist_ok=True)
    sd = {k: v.detach().cpu() for k, v in model.state_dict().items()}
    torch.save(sd, MODELS_FT / "backbone_finetuned.pt")
    torch.save({n: {"W": W, "b": b} for n, W, b in zip(c["heads_names"], c["heads_W"], c["heads_b"])},
               FT_DIR / "heads_joint.pt")                         # jointly trained heads, reference only
    log(f"exported {len(sd)} tensors to {MODELS_FT / 'backbone_finetuned.pt'} "
        f"({len(c['trainable'])} fine-tuned); history {c['history']}")


# ---------------------------------------------------------------- compare
def compare():
    from heads_lib import ece, head_classes, load_heads, load_split, logits, softmax
    out = {"rule": "TDD 12.5: fine-tuned replaces frozen only if its Tomato-Village (field_dev) top-1 is higher",
           "plantdoc": "not loaded (field_test is never used for the choice)", "models": {}}
    variants = {"frozen": (ROOT / "models", DATA / "emb"), "finetuned": (MODELS_FT, DATA / "emb_ft")}
    for name, (mdir, edir) in variants.items():
        heads = load_heads(mdir / "heads.pt")
        res = {"heads": {}}
        for head in head_classes():
            h, r = heads[head], {}
            for split in ("val", "test", "field_dev"):
                d = load_split(split, head, emb_dir=edir)
                if d is None:
                    continue
                z = logits(d["X"], h["W"], h["b"])
                r[f"{split}_acc"] = round(float((z.argmax(1) == d["y"]).mean()), 4)
                if split == "test":
                    r["test_ece"] = round(ece(softmax(z, h["T"]), d["y"])[0], 4)
                if split == "field_dev":
                    r["field_dev_top3"] = round(float((np.argsort(-z, 1)[:, :3] == d["y"][:, None]).any(1).mean()), 4)
                    r["field_dev_n"] = int(len(d["y"]))
            res["heads"][head] = r
        rep = json.loads((REPORTS / ("ood.json" if name == "frozen" else "ft/ood.json")).read_text())
        res["E8_unknown_auroc_mean"] = rep["unknown_auroc_mean"]
        res["E8_folds"] = rep["unknown_auroc_folds"]
        res["sample_unknown_flag_rate"] = rep.get("sample_unknown_flag_rate")
        res["wrong_organ_flag_rate"] = rep.get("wrong_organ_flag_rate")
        pg = json.loads((REPORTS / ("plant_gate.json" if name == "frozen" else "ft/plant_gate.json")).read_text())
        res["E7_plant_gate_auroc"] = pg["auroc"]
        res["thresholds"] = json.loads((mdir / "thresholds.json").read_text())
        res["version"] = json.loads((mdir / "version.json").read_text())
        out["models"][name] = res
    fz, ft = (out["models"][k]["heads"]["tomato_leaf"] for k in ("frozen", "finetuned"))
    out["tomato_village_top1"] = {"frozen": fz["field_dev_acc"], "finetuned": ft["field_dev_acc"]}
    out["tomato_village_top3"] = {"frozen": fz["field_dev_top3"], "finetuned": ft["field_dev_top3"]}
    out["verdict"] = "keep fine-tuned" if ft["field_dev_acc"] > fz["field_dev_acc"] else "keep frozen"
    if (REPORTS / "finetune_history.json").exists():
        out["training_history"] = json.loads((REPORTS / "finetune_history.json").read_text())
    (REPORTS / "finetune_compare.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in ("tomato_village_top1", "tomato_village_top3", "verdict")}, indent=1))
    for k in variants:
        print(k, {h: v for h, v in out["models"][k]["heads"].items()}, "E8", out["models"][k]["E8_unknown_auroc_mean"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["train", "export", "compare"], default="train")
    ap.add_argument("--bench", type=int, default=0, help="run this many steps, report img/s, save nothing")
    a = ap.parse_args()
    REPORTS.mkdir(parents=True, exist_ok=True)
    {"train": lambda: train(a), "export": export, "compare": compare}[a.stage]()
