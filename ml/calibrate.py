"""Phase 2 step 3: temperature scaling per head on val (TDD 6.5); writes T into <model-dir>/heads.pt.

Options --emb-dir / --model-dir (defaults data/emb, models/); calibration.json goes to the model dir."""
import argparse

from common import add_dir_args
from heads_lib import ece, fit_temperature, load_heads, load_split, logits, save_heads, softmax, write_json


def main():
    ap = argparse.ArgumentParser()
    add_dir_args(ap)
    a = ap.parse_args()
    heads = load_heads(a.model_dir / "heads.pt")
    report = {}
    for head, h in heads.items():
        va, te = load_split("val", head, emb_dir=a.emb_dir), load_split("test", head, emb_dir=a.emb_dir)
        T = fit_temperature(logits(va["X"], h["W"], h["b"]), va["y"])
        zt = logits(te["X"], h["W"], h["b"])
        e0, _ = ece(softmax(zt), te["y"])
        e1, bins = ece(softmax(zt, T), te["y"])
        h["T"] = T
        report[head] = {"T": round(T, 4), "ece_before": round(e0, 4), "ece_after": round(e1, 4), "bins": bins}
        print(f"{head}: T={T:.3f} test ECE {e0:.4f} -> {e1:.4f}")
    save_heads(heads, a.model_dir / "heads.pt")
    write_json(a.model_dir / "calibration.json", report)


if __name__ == "__main__":
    main()
