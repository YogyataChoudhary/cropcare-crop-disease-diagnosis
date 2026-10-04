"""Shared helpers for the linear heads (TDD 6.5): data loading, fitting, torch export, calibration metrics."""
import json

import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score

from common import CFG, EMB, ROOT
from embed import head_classes

MODELS = ROOT / "models"
C_GRID = [0.1, 0.3, 1, 3, 10]


def load_split(split, head, comp=False, emb_dir=None):
    emb_dir = emb_dir or EMB
    p = emb_dir / f"{split}_{head}.npz"
    if not p.exists():
        return None
    z = np.load(p)
    X, y, ids, src = z["f"].astype(np.float32), z["y"].astype(int), z["ids"], z["source"]
    if comp and (emb_dir / f"{split}_{head}_comp.npz").exists():
        c = np.load(emb_dir / f"{split}_{head}_comp.npz")
        X = np.concatenate([X, c["f"].astype(np.float32)])
        y = np.concatenate([y, c["y"].astype(int)])
        ids = np.concatenate([ids, c["ids"]])
        src = np.concatenate([src, c["source"]])
    return {"X": X, "y": y, "ids": ids, "source": src}


def fit(X, y, C, n_classes):
    m = LogisticRegression(C=C, class_weight="balanced", max_iter=3000, random_state=CFG["seed"])
    m.fit(X, y)
    # Classes absent from training (LOSO can remove one) keep a -inf-like bias so they are never predicted.
    W = np.zeros((n_classes, X.shape[1]), np.float32)
    b = np.full(n_classes, -1e4, np.float32)
    if len(m.classes_) > 2:
        W[m.classes_], b[m.classes_] = m.coef_, m.intercept_
    else:                                                 # binary: softmax([0, z]) == sigmoid(z)
        W[m.classes_] = np.vstack([np.zeros_like(m.coef_), m.coef_])
        b[m.classes_] = np.array([0.0, m.intercept_[0]])
    return m, W, b


def logits(X, W, b):
    return X @ W.T + b


def softmax(z, T=1.0):
    z = z / T
    z = z - z.max(1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(1, keepdims=True)


def macro_f1(y, p, n):
    return f1_score(y, p, average="macro", labels=list(range(n)), zero_division=0)


def ece(probs, y, bins=15):
    conf, pred = probs.max(1), probs.argmax(1)
    edges = np.linspace(0, 1, bins + 1)
    total, out = 0.0, []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            acc = (pred[m] == y[m]).mean()
            total += m.mean() * abs(acc - conf[m].mean())
            out.append({"conf": round(float(conf[m].mean()), 4), "acc": round(float(acc), 4), "n": int(m.sum())})
    return float(total), out


def fit_temperature(z, y):
    zt, yt = torch.tensor(z, dtype=torch.float64), torch.tensor(y)
    logT = torch.zeros(1, dtype=torch.float64, requires_grad=True)
    opt = torch.optim.LBFGS([logT], lr=0.1, max_iter=200)

    def closure():
        opt.zero_grad()
        loss = torch.nn.functional.cross_entropy(zt / logT.exp(), yt)
        loss.backward()
        return loss

    opt.step(closure)
    return float(logT.exp())


def save_heads(heads, path=None):
    torch.save({h: {"W": torch.tensor(v["W"]), "b": torch.tensor(v["b"]), "T": float(v["T"]),
                    "classes": v["classes"]} for h, v in heads.items()}, path or MODELS / "heads.pt")


def load_heads(path=None):
    d = torch.load(path or MODELS / "heads.pt")
    return {h: {"W": v["W"].numpy(), "b": v["b"].numpy(), "T": v["T"], "classes": v["classes"]} for h, v in d.items()}


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1))


__all__ = ["head_classes", "load_split", "fit", "logits", "softmax", "macro_f1", "ece", "fit_temperature",
           "save_heads", "load_heads", "write_json", "MODELS", "C_GRID"]
