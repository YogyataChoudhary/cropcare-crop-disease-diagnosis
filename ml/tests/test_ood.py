"""Phase 3b unit tests: energy unknown score and its per-head threshold rule (ood.py), and agreement with the
server pipeline's energy_score."""
import sys
from pathlib import Path

import numpy as np
import torch
from scipy.special import logsumexp

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml"))
sys.path.insert(0, str(ROOT / "server"))
from ood import energy, ood_threshold  # noqa: E402


def test_energy_is_negative_logsumexp_and_stable():
    rng = np.random.default_rng(0)
    z = rng.normal(0, 5, (50, 7))
    assert np.allclose(energy(z), -logsumexp(z, axis=1))
    big = np.array([[1000.0, 999.0, -1e4]])                # -1e4 bias of an absent class must not matter
    assert np.isfinite(energy(big)).all()
    assert np.isclose(energy(big)[0], -(1000 + np.log1p(np.exp(-1.0))))
    # Confident (one large logit) is less unknown than flat small logits.
    assert energy(np.array([[10.0, 0, 0]]))[0] < energy(np.array([[0.0, 0, 0]]))[0]


def test_energy_ignores_temperature_contract():
    """The score is defined on uncalibrated logits: E(z) != E(z / T) in general, ood.py and the server use z."""
    z = np.array([[4.0, 1.0, 0.5]])
    assert not np.isclose(energy(z)[0], energy(z / 2.0)[0])


def test_threshold_keeps_95pct_of_val():
    e_val = np.random.default_rng(1).normal(-6, 1, 10_000)
    t = ood_threshold(e_val)
    assert np.isclose(t, np.percentile(e_val, 95))
    assert abs((e_val <= t).mean() - 0.95) < 1e-3
    assert (e_val > t).mean() <= 0.05 + 1e-3               # at most 5% of known val images flagged unknown


def test_server_energy_matches_ml():
    from app.pipeline import energy_score
    z = np.random.default_rng(2).normal(0, 3, (20, 9)).astype(np.float32)
    assert np.allclose(energy_score(torch.from_numpy(z)).numpy(), energy(z), atol=1e-5)
