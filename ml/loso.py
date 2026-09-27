"""Phase 2 step 5: leave-one-source-out (TDD 5.5). For every class with >= 2 pool sources, retrain its head
without that (class, source) and report recall on all of that source's images of the class (train, val, test).
Uses each head's chosen C. Writes data/reports/loso.json. No target.
"""
import json

import numpy as np
from joblib import Parallel, delayed

from common import REPORTS
from heads_lib import MODELS, fit, head_classes, load_split, logits, write_json


def run(head, classes, C, ci, src, tr, allsets):
    keep = ~((tr["y"] == ci) & (np.char.replace(tr["source"].astype(str), "_comp", "") == src))
    _, W, b = fit(tr["X"][keep], tr["y"][keep], C, len(classes))
    X = np.concatenate([d["X"][(d["y"] == ci) & (d["source"] == src)] for d in allsets])
    pred = logits(X, W, b).argmax(1)
    return {"class_id": classes[ci], "held_out_source": src, "n": int(len(X)),
            "recall": round(float((pred == ci).mean()), 4)}


def main():
    meta = json.loads((MODELS / "train_meta.json").read_text())
    comp = meta["compositing"]
    out = {}
    for head, classes in head_classes().items():
        if head not in meta["heads"]:
            continue
        tr = load_split("train", head, comp=comp)
        allsets = [load_split(s, head) for s in ("train", "val", "test")]
        jobs = []
        for ci in range(len(classes)):
            srcs = sorted({s for d in allsets for s in d["source"][d["y"] == ci]})
            if len(srcs) >= 2:
                jobs += [(ci, s) for s in srcs]
        res = Parallel(n_jobs=6)(delayed(run)(head, classes, meta["heads"][head]["C"], ci, s, tr, allsets)
                                 for ci, s in jobs)
        out[head] = res
        for r in res:
            print(f"{head:13} {r['class_id']:36} without {r['held_out_source']:14} n={r['n']:5} recall={r['recall']}")
    write_json(REPORTS / "loso.json", out)


if __name__ == "__main__":
    main()
