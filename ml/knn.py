"""Phase 3 step 2: kNN unknown detection (TDD 6.6, 12.3).

Banks: L2-normalised train-split features per head (float16) -> models/bank_<head>.npy.
d = 1 - (k-th largest cosine to the bank), k = 10; tau = 95th percentile of d on val.
E8: 3 folds with held-out classes (head and bank rebuilt without them, tau recomputed); AUROC of d with the
removed classes' test images as unknown vs the remaining test images, pooled over the leaf heads per fold.
Baselines: MSP and energy from the rebuilt head. Also the wrong-organ flag rate and the Taiwan
powdery-mildew (sample unknown) flag rate. Writes models/knn.json and data/reports/knn.json.
"""
import json

import numpy as np
import torch
from sklearn.metrics import roc_auc_score

from common import EMB, REPORTS, ROOT, read_manifest
from heads_lib import fit, head_classes, load_heads, load_split, logits, softmax

K = 5                      # chosen on val folds (knn_select.py, E8 fallback); TDD default 10
FOLDS = [
    ["tomato_leaf_target_spot", "potato_leaf_viral", "maize_leaf_grasshopper"],
    ["tomato_leaf_leaf_mold", "potato_leaf_bacterial", "maize_leaf_gray_leaf_spot"],
    ["tomato_leaf_mosaic_virus", "potato_leaf_insect_pest", "maize_leaf_fall_armyworm"],
]
LEAF = ("tomato_leaf", "potato_leaf", "maize_leaf")


def knn_d(Q, bank, k=K, block=2048):
    B = torch.from_numpy(bank.astype(np.float32))
    out = []
    for s in range(0, len(Q), block):
        sims = torch.from_numpy(Q[s:s + block].astype(np.float32)) @ B.T
        out.append(1 - sims.topk(k, dim=1).values[:, -1])
    return torch.cat(out).numpy()


def plant_prob(X):
    g = torch.load(ROOT / "models/plant_gate.pt")
    return torch.sigmoid(torch.from_numpy(X) @ g["W"].T + g["b"]).numpy()[:, 0]


def main():
    heads, classes = load_heads(), head_classes()
    meta = json.loads((ROOT / "models/train_meta.json").read_text())
    tau, rep = {}, {"k": K, "heads": {}, "folds": []}
    for head in heads:
        tr, va, te = load_split("train", head), load_split("val", head), load_split("test", head)
        np.save(ROOT / f"models/bank_{head}.npy", tr["X"].astype(np.float16))
        dv = knn_d(va["X"], tr["X"])
        tau[head] = float(np.percentile(dv, 95))
        dt = knn_d(te["X"], tr["X"])
        rep["heads"][head] = {"tau": round(tau[head], 5), "bank": int(len(tr["X"])),
                              "test_known_pass": round(float((dt <= tau[head]).mean()), 4)}
        fd = load_split("field_test", head)
        if fd is not None:           # share of field photos held back as unknown (coverage, reported only)
            rep["heads"][head]["field_test_unknown_rate"] = round(float((knn_d(fd["X"], tr["X"]) > tau[head]).mean()), 4)

    for f, removed in enumerate(FOLDS, 1):
        S = {"knn": [], "msp": [], "energy": []}
        Y, per_head = [], {}
        for head in LEAF:
            rm = [classes[head].index(c) for c in removed if c in classes[head]]
            tr, va, te = load_split("train", head, comp=meta["compositing"]), load_split("val", head), load_split("test", head)
            keep_tr = ~np.isin(tr["y"], rm)
            real = np.array(["#comp" not in i for i in tr["ids"]])
            bank = tr["X"][keep_tr & real]
            _, W, b = fit(tr["X"][keep_tr], tr["y"][keep_tr], meta["heads"][head]["C"], len(classes[head]))
            b[rm] = -1e4
            unk = np.isin(te["y"], rm).astype(int)
            d = knn_d(te["X"], bank)
            z = logits(te["X"], W, b)
            msp = -softmax(z).max(1)
            zz = np.delete(z, rm, axis=1)
            energy = -np.log(np.exp(zz - zz.max(1, keepdims=True)).sum(1)) - zz.max(1)
            per_head[head] = round(float(roc_auc_score(unk, d)), 4)
            S["knn"].append(d); S["msp"].append(msp); S["energy"].append(energy); Y.append(unk)
        Y = np.concatenate(Y)
        rep["folds"].append({"removed": removed, "per_head_knn": per_head,
                             **{k: round(float(roc_auc_score(Y, np.concatenate(v))), 4) for k, v in S.items()}})
        print(rep["folds"][-1])
    rep["unknown_auroc_folds"] = [x["knn"] for x in rep["folds"]]
    rep["unknown_auroc_mean"] = round(float(np.mean(rep["unknown_auroc_folds"])), 4)
    rep["baselines"] = {k: round(float(np.mean([x[k] for x in rep["folds"]])), 4) for k in ("msp", "energy")}

    # Wrong organ: tuber test images sent to leaf heads and leaf test images sent to the tuber head.
    flags, n = 0, 0
    tub = load_split("test", "potato_tuber")
    pairs = [(tub["X"], h) for h in LEAF] + [(load_split("test", h)["X"], "potato_tuber") for h in LEAF]
    for X, h in pairs:
        d = knn_d(X, np.load(ROOT / f"models/bank_{h}.npy"))
        flags += int(((d > tau[h]) | (plant_prob(X) < 0.5)).sum()); n += len(X)
    rep["wrong_organ_flag_rate"] = round(flags / n, 4)

    # Sample unknown: Taiwan tomato powdery mildew through the tomato head.
    rows = [r for r in read_manifest() if r["class_id"] == "sample_unknown"]
    z = np.load(EMB / "all.npz")
    F = dict(zip(z["ids"].tolist(), z["f"]))
    Xd = np.stack([F[r["image_id"]] for r in rows]).astype(np.float32)
    rep["sample_unknown_flag_rate"] = round(float((knn_d(Xd, np.load(ROOT / "models/bank_tomato_leaf.npy")) > tau["tomato_leaf"]).mean()), 4)

    (ROOT / "models/knn.json").write_text(json.dumps({"knn_k": K, "tau": tau}, indent=1))
    (REPORTS / "knn.json").write_text(json.dumps(rep, indent=1))
    print({k: rep[k] for k in ("unknown_auroc_folds", "unknown_auroc_mean", "baselines", "wrong_organ_flag_rate",
                               "sample_unknown_flag_rate")})
    print(rep["heads"])


if __name__ == "__main__":
    main()
