"""E8 fallback (06 phase 3): choose k in {5, 10, 20, 50} and features (CLS+mean vs CLS only) on the
val folds (held-out classes' val images vs remaining val images). Writes data/reports/knn_select.json."""
import json

import numpy as np

from common import REPORTS
from heads_lib import head_classes, load_split
from knn import FOLDS, LEAF, knn_d


def feat(X, kind):
    if kind == "full":
        return X
    D = X.shape[1] // 2
    c = X[:, :D]
    return c / np.linalg.norm(c, axis=1, keepdims=True)


def main():
    classes = head_classes()
    data = {h: (load_split("train", h), load_split("val", h)) for h in LEAF}
    res = {}
    for kind in ("full", "cls"):
        for k in (5, 10, 20, 50):
            aucs = []
            for removed in FOLDS:
                S, Y = [], []
                for h in LEAF:
                    tr, va = data[h]
                    rm = [classes[h].index(c) for c in removed if c in classes[h]]
                    bank = feat(tr["X"][~np.isin(tr["y"], rm)], kind)
                    S.append(knn_d(feat(va["X"], kind), bank, k)); Y.append(np.isin(va["y"], rm).astype(int))
                from sklearn.metrics import roc_auc_score
                aucs.append(roc_auc_score(np.concatenate(Y), np.concatenate(S)))
            res[f"{kind}_k{k}"] = round(float(np.mean(aucs)), 4)
            print(kind, k, [round(a, 4) for a in aucs], res[f"{kind}_k{k}"])
    best = max(res, key=res.get)
    (REPORTS / "knn_select.json").write_text(json.dumps({"val_auroc": res, "best": best}, indent=1))
    print("best", best, res[best])


if __name__ == "__main__":
    main()
