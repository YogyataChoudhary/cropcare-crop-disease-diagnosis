"""Phase 3 step 1: plant gate (TDD 6.4). Logistic regression on f: 2,000 plant vectors sampled evenly across
training classes vs 2,000 COCO val2017 images without plant-like categories. Test: 1,000 other COCO +
1,000 held-out (test split) plant images. E7 = AUROC. Writes models/plant_gate.pt, data/reports/plant_gate.json.
Options --emb-dir / --model-dir / --report-dir (defaults data/emb, models/, data/reports) for the fine-tuned model.
"""
import argparse
import json

import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from common import CFG, add_dir_args, read_manifest


def even_sample(rows, n, rng):
    by = {}
    for r in rows:
        by.setdefault(r["class_id"], []).append(r)
    per = int(np.ceil(n / len(by)))
    out = []
    for c in sorted(by):
        out += list(rng.choice(by[c], min(per, len(by[c])), replace=False))
    return list(rng.permutation(out))[:n]


def main():
    ap = argparse.ArgumentParser()
    add_dir_args(ap)
    ap.add_argument("--skip-field-test", action="store_true", help="field rejection on field_dev only (no PlantDoc)")
    a = ap.parse_args()
    rng = np.random.default_rng(CFG["seed"])
    rows = read_manifest()
    z = np.load(a.emb_dir / "all.npz")
    F = dict(zip(z["ids"].tolist(), z["f"]))
    coco = [r for r in rows if r["class_id"] == "coco_negative"]
    coco = list(rng.permutation(coco))
    neg_tr, neg_te = coco[:2000], coco[2000:3000]
    pos_tr = even_sample([r for r in rows if r["split"] == "train"], 2000, rng)
    pos_te = even_sample([r for r in rows if r["split"] == "test"], 1000, rng)

    def X(rs):
        return np.stack([F[r["image_id"]] for r in rs]).astype(np.float32)

    Xtr = np.concatenate([X(pos_tr), X(neg_tr)])
    ytr = np.r_[np.ones(len(pos_tr)), np.zeros(len(neg_tr))]
    m = LogisticRegression(max_iter=3000, random_state=CFG["seed"]).fit(Xtr, ytr)
    Xte = np.concatenate([X(pos_te), X(neg_te)])
    yte = np.r_[np.ones(len(pos_te)), np.zeros(len(neg_te))]
    p = m.predict_proba(Xte)[:, 1]
    auroc = roc_auc_score(yte, p)
    torch.save({"W": torch.tensor(m.coef_, dtype=torch.float32), "b": torch.tensor(m.intercept_, dtype=torch.float32)},
               a.model_dir / "plant_gate.pt")
    # How often real field plant photos would be rejected as "not a plant" at 0.5 (reported, no target).
    field = [r for r in rows if r["split"] in (("field_dev",) if a.skip_field_test else ("field_dev", "field_test"))]
    pf = m.predict_proba(X(field))[:, 1]
    rep = {"auroc": round(float(auroc), 4), "n_test": int(len(yte)),
           "plant_rejected_at_0.5": round(float((p[yte == 1] < 0.5).mean()), 4),
           "coco_accepted_at_0.5": round(float((p[yte == 0] >= 0.5).mean()), 4),
           "field_rejected_at_0.5": round(float((pf < 0.5).mean()), 4), "n_field": len(field),
           "field_splits": "field_dev" if a.skip_field_test else "field_dev+field_test",
           "coco_unused": len(coco) - 3000}
    a.report_dir.mkdir(parents=True, exist_ok=True)
    (a.report_dir / "plant_gate.json").write_text(json.dumps(rep, indent=1))
    print(rep)


if __name__ == "__main__":
    main()
