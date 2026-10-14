"""Phase 2 unit tests: exported heads agree with scikit-learn; training is reproducible."""
import json
from pathlib import Path

import numpy as np
import pytest
import torch

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(not (ROOT / "models/heads.pt").exists() or not (ROOT / "data/emb").exists(),
                                reason="no heads or embeddings (run make train; absent on the laptop)")


@pytest.fixture(scope="module")
def maize():
    import sys
    sys.path.insert(0, str(ROOT / "ml"))
    from heads_lib import fit, load_heads, load_split
    meta = json.loads((ROOT / "models/train_meta.json").read_text())
    tr = load_split("train", "maize_leaf", comp=meta["compositing"])
    va = load_split("val", "maize_leaf")
    return fit, load_heads()["maize_leaf"], tr, va, meta["heads"]["maize_leaf"]["C"]


def test_export_matches_sklearn_and_is_reproducible(maize):
    fit, h, tr, va, C = maize
    n = len(h["classes"])
    m1, W1, b1 = fit(tr["X"], tr["y"], C, n)
    m2, W2, b2 = fit(tr["X"], tr["y"], C, n)
    X = va["X"][:1000]
    sk = m1.predict(X)
    for dev in ["cpu"] + (["mps"] if torch.backends.mps.is_available() else []):
        t = (torch.tensor(X, device=dev) @ torch.tensor(W1, device=dev).T + torch.tensor(b1, device=dev)).argmax(1)
        assert (t.cpu().numpy() == sk).all(), dev
    assert (m2.predict(X) == sk).all()
    assert np.array_equal((X @ h["W"].T + h["b"]).argmax(1), sk)      # stored heads.pt == this training run
