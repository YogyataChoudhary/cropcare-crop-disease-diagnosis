"""Phase 3b step 2: shortcut probe (TDD 12.4 item 3).

Logistic regression on the 8-pixel-wide border of 32 x 32 thumbnails (made from data/cache/256), predicting the
class within each head. Trained on the train split (real images, no composited copies), C chosen on val, accuracy
reported on test against chance (majority train class on test, and 1 / n_classes). High accuracy from the border
alone means background/source carries the label (dataset bias), not a model target.

Two thumbnail views: `pad` (the model's input view: pad to square with the mean colour, then resize, TDD 5.3) is
the headline number; `squash` (plain resize of the whole image) shows the border pixels without padding.
Writes data/reports/probe.json. PlantDoc is not used.
"""
import json

import numpy as np
import torch
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from common import CACHE, CFG, REPORTS, pad_to_square, read_manifest
from heads_lib import head_classes, macro_f1

THUMB, BORDER = 32, 8
C_GRID = [0.001, 0.003, 0.01, 0.1, 1.0]
VIEWS = ("pad", "squash")


def border_mask(size=THUMB, width=BORDER):
    """Boolean (size, size) mask, True within `width` pixels of any edge."""
    m = np.ones((size, size), bool)
    m[width:size - width, width:size - width] = False
    return m


def border_features(thumbs, width=BORDER):
    """(N, S, S, 3) uint8 thumbnails -> (N, n_border_pixels * 3) float32 in [0, 1]."""
    m = border_mask(thumbs.shape[1], width)
    return thumbs[:, m].reshape(len(thumbs), -1).astype(np.float32) / 255.0


def thumbnail(im, view, size=THUMB):
    im = im.convert("RGB")
    if view == "pad":
        im = pad_to_square(im)
    return np.asarray(im.resize((size, size), Image.BICUBIC), dtype=np.uint8)


class Thumbs(torch.utils.data.Dataset):
    def __init__(self, files):
        self.files = files

    def __len__(self):
        return len(self.files)

    def __getitem__(self, i):
        with Image.open(self.files[i]) as im:
            return np.stack([thumbnail(im, v) for v in VIEWS])


def stack(batch):
    return np.stack(batch)


def load_thumbs(files):
    dl = torch.utils.data.DataLoader(Thumbs(files), batch_size=256, num_workers=CFG["num_workers"],
                                     collate_fn=stack)
    return np.concatenate(list(dl))                       # (N, n_views, S, S, 3)


def probe_head(Xtr, ytr, Xva, yva, Xte, yte, n):
    sc = StandardScaler().fit(Xtr)
    Xtr, Xva, Xte = sc.transform(Xtr), sc.transform(Xva), sc.transform(Xte)
    best = None
    for C in C_GRID:
        m = LogisticRegression(C=C, max_iter=2000, random_state=CFG["seed"]).fit(Xtr, ytr)
        acc = float((m.predict(Xva) == yva).mean())
        if best is None or acc > best[0]:
            best = (acc, C, m)
    acc_va, C, m = best
    pred = m.predict(Xte)
    majority = np.bincount(ytr, minlength=n).argmax()
    return {"C": C, "val_acc": round(acc_va, 4), "test_acc": round(float((pred == yte).mean()), 4),
            "test_macro_f1": round(float(macro_f1(yte, pred, n)), 4)}, float((yte == majority).mean())


def main():
    rows = read_manifest()
    heads = head_classes()
    out = {"thumb": THUMB, "border": BORDER, "n_features": int(border_mask().sum() * 3), "headline_view": "pad",
           "split_train": "train", "split_test": "test", "heads": {}}
    for head, cls in heads.items():
        index = {c: k for k, c in enumerate(cls)}
        data = {}
        for split in ("train", "val", "test"):
            sr = [r for r in rows if r["split"] == split and r["class_id"] in index]
            t = load_thumbs([CACHE / r["cache_path"] for r in sr])
            data[split] = (t, np.array([index[r["class_id"]] for r in sr]))
        n = len(cls)
        res = {"n_classes": n, "n_train": int(len(data["train"][1])), "n_test": int(len(data["test"][1])),
               "chance_uniform": round(1 / n, 4)}
        for vi, view in enumerate(VIEWS):
            (ttr, ytr), (tva, yva), (tte, yte) = data["train"], data["val"], data["test"]
            r, maj = probe_head(border_features(ttr[:, vi]), ytr, border_features(tva[:, vi]), yva,
                                border_features(tte[:, vi]), yte, n)
            res[view] = r
            res["chance_majority"] = round(maj, 4)
        out["heads"][head] = res
        print(head, res, flush=True)
    out["shortcut_border_acc"] = {h: v["pad"]["test_acc"] for h, v in out["heads"].items()}
    out["chance"] = {h: max(v["chance_majority"], v["chance_uniform"]) for h, v in out["heads"].items()}
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "probe.json").write_text(json.dumps(out, indent=1))
    print({h: (out["shortcut_border_acc"][h], out["chance"][h]) for h in heads})


if __name__ == "__main__":
    main()
