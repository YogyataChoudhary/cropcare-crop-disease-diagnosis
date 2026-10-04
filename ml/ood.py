"""Phase 3b: energy-score unknown detection (replaces the kNN of TDD 6.6; decision in docs/decisions.md).

Score: E = -logsumexp(z), z = f @ W.T + b the head's uncalibrated logits (T = 1). Higher E = more unknown.
Threshold per head: ood_threshold = 95th percentile of E on the val split (95% of known val images pass).
E8: 3 folds with held-out classes (head rebuilt without them, fold_scores); AUROC with the removed classes' test
images as unknown vs the remaining test images, pooled over the leaf heads per fold; val reported for reference.
Baselines on the same folds: kNN (k = 5, CLS+mean, bank = real train images) and MSP (rebuilt head, T = 1).
Also the wrong-organ flag rate and the Taiwan powdery-mildew (sample unknown) flag rate, both with energy, and the
PlantDoc unknown rate (coverage, reported only, never used for a choice).
Writes models/ood.json and data/reports/ood.json (--model-dir / --emb-dir / --report-dir for the fine-tuned model).
"""
import argparse
import json

import numpy as np
import torch
from sklearn.metrics import roc_auc_score

from common import MODELS, add_dir_args, read_manifest
from heads_lib import fit, head_classes, load_heads, load_split, logits, softmax

K = 5                      # kNN baseline: k chosen on val folds (knn_select.py)
PCT = 95                   # ood_threshold = this percentile of E on val
FOLDS = [
    ["tomato_leaf_target_spot", "potato_leaf_viral", "maize_leaf_grasshopper"],
    ["tomato_leaf_leaf_mold", "potato_leaf_bacterial", "maize_leaf_gray_leaf_spot"],
    ["tomato_leaf_mosaic_virus", "potato_leaf_insect_pest", "maize_leaf_fall_armyworm"],
]
LEAF = ("tomato_leaf", "potato_leaf", "maize_leaf")
METHODS = ("energy", "msp", "knn")


def energy(z):
    """E = -logsumexp(z) over classes, numerically stable; z are uncalibrated logits (N, C)."""
    z = np.asarray(z, np.float64)
    m = z.max(1, keepdims=True)
    return -(np.log(np.exp(z - m).sum(1)) + m[:, 0])


def ood_threshold(e_val, pct=PCT):
    """Per-head threshold: `pct`-th percentile of E on known val images (E > threshold -> unknown)."""
    return float(np.percentile(e_val, pct))


def knn_d(Q, bank, k=K, block=2048):
    """kNN baseline: 1 - (k-th largest cosine to the bank)."""
    B = torch.from_numpy(bank.astype(np.float32))
    out = []
    for s in range(0, len(Q), block):
        sims = torch.from_numpy(Q[s:s + block].astype(np.float32)) @ B.T
        out.append(1 - sims.topk(k, dim=1).values[:, -1])
    return torch.cat(out).numpy()


def fold_scores(removed, meta, classes, splits=("test",), emb_dir=None):
    """E8 protocol for one fold: per leaf head, rebuild head and bank without the removed classes, then score
    each split's images. Returns {split: {"y": {head: unknown 0/1}, "knn"|"msp"|"energy": {head: score}}};
    higher score = more unknown. MSP and energy use the rebuilt head at T = 1."""
    out = {s: {k: {} for k in ("y",) + METHODS} for s in splits}
    for head in LEAF:
        rm = [classes[head].index(c) for c in removed if c in classes[head]]
        tr = load_split("train", head, comp=meta["compositing"], emb_dir=emb_dir)
        keep_tr = ~np.isin(tr["y"], rm)
        real = np.array(["#comp" not in i for i in tr["ids"]])
        bank = tr["X"][keep_tr & real]
        _, W, b = fit(tr["X"][keep_tr], tr["y"][keep_tr], meta["heads"][head]["C"], len(classes[head]))
        b[rm] = -1e4
        for s in splits:
            ev = load_split(s, head, emb_dir=emb_dir)
            z = logits(ev["X"], W, b)
            o = out[s]
            o["y"][head] = np.isin(ev["y"], rm).astype(int)
            o["knn"][head] = knn_d(ev["X"], bank)
            o["msp"][head] = -softmax(z).max(1)
            o["energy"][head] = energy(np.delete(z, rm, axis=1))
    return out


def plant_prob(X, model_dir=MODELS):
    g = torch.load(model_dir / "plant_gate.pt")
    return torch.sigmoid(torch.from_numpy(X) @ g["W"].T + g["b"]).numpy()[:, 0]


def auroc(y, s):
    return round(float(roc_auc_score(y, s)), 4)


def main():
    ap = argparse.ArgumentParser()
    add_dir_args(ap)
    ap.add_argument("--skip-field-test", action="store_true", help="do not load PlantDoc (field_test) at all")
    a = ap.parse_args()
    emb, mdir = a.emb_dir, a.model_dir
    heads, classes = load_heads(mdir / "heads.pt"), head_classes()
    meta = json.loads((mdir / "train_meta.json").read_text())
    thr, rep = {}, {"method": "energy", "rule": f"E = -logsumexp(uncalibrated logits); threshold = p{PCT} of E on val",
                    "compositing": meta["compositing"], "heads": {}, "folds": []}
    E = lambda X, h: energy(logits(X, heads[h]["W"], heads[h]["b"]))   # noqa: E731
    for head in heads:
        va, te = load_split("val", head, emb_dir=emb), load_split("test", head, emb_dir=emb)
        ev = E(va["X"], head)
        thr[head] = ood_threshold(ev)
        rep["heads"][head] = {"ood_threshold": round(thr[head], 4),
                              "val_known_pass": round(float((ev <= thr[head]).mean()), 4),
                              "test_known_pass": round(float((E(te["X"], head) <= thr[head]).mean()), 4)}
        fd = None if a.skip_field_test else load_split("field_test", head, emb_dir=emb)
        if fd is not None:           # share of field photos held back as unknown (coverage, reported only)
            rep["heads"][head]["field_test_unknown_rate"] = round(float((E(fd["X"], head) > thr[head]).mean()), 4)

    for removed in FOLDS:
        sc = fold_scores(removed, meta, classes, splits=("val", "test"), emb_dir=emb)
        f = {"removed": removed}
        for s in ("test", "val"):
            Y = np.concatenate([sc[s]["y"][h] for h in LEAF])
            f[s] = {m: auroc(Y, np.concatenate([sc[s][m][h] for h in LEAF])) for m in METHODS}
        f["per_head_energy_test"] = {h: auroc(sc["test"]["y"][h], sc["test"]["energy"][h]) for h in LEAF}
        rep["folds"].append(f)
        print(f, flush=True)
    rep["unknown_auroc_folds"] = [x["test"]["energy"] for x in rep["folds"]]
    rep["unknown_auroc_mean"] = round(float(np.mean(rep["unknown_auroc_folds"])), 4)
    rep["val_auroc_mean"] = {m: round(float(np.mean([x["val"][m] for x in rep["folds"]])), 4) for m in METHODS}
    rep["baselines"] = {m: round(float(np.mean([x["test"][m] for x in rep["folds"]])), 4) for m in ("knn", "msp")}
    rep["baselines_note"] = f"kNN k = {K}, CLS+mean, bank = real train images of the rebuilt head; MSP at T = 1"

    # Wrong organ: tuber test images sent to leaf heads and leaf test images sent to the tuber head.
    flags, n = 0, 0
    tub = load_split("test", "potato_tuber", emb_dir=emb)
    pairs = [(tub["X"], h) for h in LEAF] + [(load_split("test", h, emb_dir=emb)["X"], "potato_tuber") for h in LEAF]
    for X, h in pairs:
        flags += int(((E(X, h) > thr[h]) | (plant_prob(X, mdir) < 0.5)).sum()); n += len(X)
    rep["wrong_organ_flag_rate"] = round(flags / n, 4)

    # Sample unknown: Taiwan tomato powdery mildew through the tomato head.
    rows = [r for r in read_manifest() if r["class_id"] == "sample_unknown"]
    z = np.load(emb / "all.npz")
    F = dict(zip(z["ids"].tolist(), z["f"]))
    Xd = np.stack([F[r["image_id"]] for r in rows]).astype(np.float32)
    rep["sample_unknown_flag_rate"] = round(float((E(Xd, "tomato_leaf") > thr["tomato_leaf"]).mean()), 4)

    (mdir / "ood.json").write_text(json.dumps({"ood_method": "energy", "ood_threshold": thr}, indent=1))
    a.report_dir.mkdir(parents=True, exist_ok=True)
    (a.report_dir / "ood.json").write_text(json.dumps(rep, indent=1))
    print({k: rep[k] for k in ("unknown_auroc_folds", "unknown_auroc_mean", "baselines", "val_auroc_mean",
                               "wrong_organ_flag_rate", "sample_unknown_flag_rate")})
    print(rep["heads"])


if __name__ == "__main__":
    main()
