"""Phase 2 step 3: temperature scaling per head on val (TDD 6.5); writes T into models/heads.pt."""
import numpy as np

from heads_lib import MODELS, ece, fit_temperature, load_heads, load_split, logits, save_heads, softmax, write_json


def main():
    heads = load_heads()
    report = {}
    for head, h in heads.items():
        va, te = load_split("val", head), load_split("test", head)
        T = fit_temperature(logits(va["X"], h["W"], h["b"]), va["y"])
        zt = logits(te["X"], h["W"], h["b"])
        e0, _ = ece(softmax(zt), te["y"])
        e1, bins = ece(softmax(zt, T), te["y"])
        h["T"] = T
        report[head] = {"T": round(T, 4), "ece_before": round(e0, 4), "ece_after": round(e1, 4), "bins": bins}
        print(f"{head}: T={T:.3f} test ECE {e0:.4f} -> {e1:.4f}")
    save_heads(heads)
    write_json(MODELS / "calibration.json", report)


if __name__ == "__main__":
    main()
