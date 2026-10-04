"""Phase 3b unit tests: shortcut-probe border extraction (TDD 12.4 item 3) and the ablation decision helpers."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from probe import border_features, border_mask, thumbnail  # noqa: E402


def test_border_mask_counts_and_shape():
    m = border_mask(32, 8)
    assert m.shape == (32, 32)
    assert m.sum() == 32 * 32 - 16 * 16                    # 768 border pixels
    assert m[0, 0] and m[31, 31] and m[7, 16] and m[16, 24]  # corners and edges included
    assert not m[8, 8] and not m[23, 23] and not m[16, 16]   # inner 16 x 16 excluded


def test_border_features_ignore_centre():
    a = np.zeros((2, 32, 32, 3), np.uint8)
    b = a.copy()
    b[:, 8:24, 8:24] = 255                                 # change only the centre
    fa, fb = border_features(a), border_features(b)
    assert fa.shape == (2, 768 * 3) and fa.dtype == np.float32
    assert np.array_equal(fa, fb)
    c = a.copy()
    c[:, 0, 0] = 255                                       # change one border pixel
    assert border_features(c).max() == 1.0


def test_border_features_order_matches_mask():
    t = np.arange(32 * 32 * 3, dtype=np.int64).reshape(1, 32, 32, 3) % 256
    f = border_features(t.astype(np.uint8))
    expect = t[0][border_mask()].reshape(-1) / 255.0
    assert np.allclose(f[0], expect)


def test_thumbnail_views():
    im = Image.new("RGB", (200, 100), (255, 0, 0))
    sq = thumbnail(im, "squash")
    pad = thumbnail(im, "pad")
    assert sq.shape == pad.shape == (32, 32, 3)
    assert (sq[..., 0] > 250).all()                        # squash: all red
    assert (pad[0, 16] != (255, 0, 0)).any()               # pad: top rows are the padding colour
    assert (pad[16, 16] == (255, 0, 0)).all()


def test_ablation_decision_rules():
    from ablations import keep_compositing, vit_s_within
    assert keep_compositing(0.20, 0.20) and keep_compositing(0.21, 0.20) and not keep_compositing(0.19, 0.20)
    b = {"tomato_leaf": 0.96, "potato_leaf": 0.95}
    assert vit_s_within(b, {"tomato_leaf": 0.95, "potato_leaf": 0.955}, 0.20, 0.19)[0]      # exactly 1 point
    assert not vit_s_within(b, {"tomato_leaf": 0.94, "potato_leaf": 0.95}, 0.20, 0.20)[0]   # val gap 2 points
    assert not vit_s_within(b, b, 0.20, 0.18)[0]                                            # field gap 2 points
    ok, gaps, tv = vit_s_within(b, {"tomato_leaf": 0.97, "potato_leaf": 0.96}, 0.20, 0.25)  # ViT-S better
    assert ok and gaps["tomato_leaf"] == -0.01 and tv == -0.05
