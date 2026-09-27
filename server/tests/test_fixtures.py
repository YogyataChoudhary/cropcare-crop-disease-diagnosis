"""Model regression (TDD 13): the fixture images give their expected status and top-1 on the real models."""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "server/tests/fixtures"
NEEDED = ["version.json", "heads.pt", "plant_gate.pt", "lesion_head.pt", "thresholds.json"]
pytestmark = pytest.mark.skipif(not all((ROOT / "models" / f).exists() for f in NEEDED)
                                or not (FIX / "expected.json").exists(), reason="model artefacts or fixtures missing")
CASES = {k: v for k, v in json.loads((FIX / "expected.json").read_text()).items() if "skipped" not in v} \
    if (FIX / "expected.json").exists() else {}


@pytest.fixture(scope="module")
def pipe():
    from app.pipeline import Pipeline
    p = Pipeline.load(ROOT / "models", ROOT / "server/data/classes.yaml")
    p.warmup()
    return p


@pytest.mark.parametrize("name", sorted(CASES))
def test_fixture(pipe, name):
    exp = CASES[name]
    res = pipe.run((FIX / f"{name}.jpg").read_bytes(), exp["crop"], exp["organ"])
    assert res.status == exp["status"]
    assert res.reason == exp["reason"]
    assert (res.top[0]["class_id"] if res.top else None) == exp["top1"]
    assert res.severity_note == exp["severity_note"]
    if exp["severity_pct"] is not None:
        assert abs(res.severity_pct - exp["severity_pct"]) <= 1
