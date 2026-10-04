"""Phase 2 step 2: one multinomial logistic regression per head (TDD 6.5), C chosen on val macro F1.

Usage: python ml/train_heads.py [--no-comp] [--wide-grid] [--out models/heads.pt] [--emb-dir D] [--model-dir M]
Writes <model-dir>/heads.pt (T = 1.0 until calibrate.py) and <model-dir>/train_meta.json (default models/).
"""
import argparse
from datetime import datetime, timezone

import numpy as np
from joblib import Parallel, delayed

from common import add_dir_args
from heads_lib import C_GRID, fit, head_classes, load_split, macro_f1, save_heads, write_json


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-comp", action="store_true")
    ap.add_argument("--wide-grid", action="store_true", help="add C = 30, 100 (06 phase 2 fallback)")
    ap.add_argument("--out", default=None, help="default <model-dir>/heads.pt")
    add_dir_args(ap)
    args = ap.parse_args()
    grid = C_GRID + ([30, 100] if args.wide_grid else [])
    args.model_dir.mkdir(exist_ok=True)

    heads, meta = {}, {"compositing": not args.no_comp, "grid": grid,
                       "created": datetime.now(timezone.utc).isoformat(timespec="seconds"), "heads": {}}
    for head, classes in head_classes().items():
        tr = load_split("train", head, comp=not args.no_comp, emb_dir=args.emb_dir)
        va = load_split("val", head, emb_dir=args.emb_dir)
        if tr is None:
            continue
        n = len(classes)
        fits = Parallel(n_jobs=len(grid))(delayed(fit)(tr["X"], tr["y"], C, n) for C in grid)
        scores = [macro_f1(va["y"], (va["X"] @ W.T + b).argmax(1), n) for _, W, b in fits]
        k = int(np.argmax(scores))
        _, W, b = fits[k]
        heads[head] = {"W": W, "b": b, "T": 1.0, "classes": classes}
        meta["heads"][head] = {"C": grid[k], "val_macro_f1": {str(c): round(s, 4) for c, s in zip(grid, scores)},
                               "n_train": int(len(tr["y"]))}
        print(f"{head}: C={grid[k]} val macro F1 {scores[k]:.4f} (n_train {len(tr['y'])})")
    meta["emb_dir"] = str(args.emb_dir)
    save_heads(heads, args.out or args.model_dir / "heads.pt")
    write_json(args.model_dir / "train_meta.json", meta)


if __name__ == "__main__":
    main()
