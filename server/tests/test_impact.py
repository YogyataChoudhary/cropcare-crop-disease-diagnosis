"""Impact maths (TDD 9.6) with hand-computed cases, and the yield-baseline lookup (TDD 9.2)."""
import pytest

from app.services import impact
from conftest import BASELINES

PRICE_POTATO = {"price_per_quintal": 1224, "price_level": "district", "price_date": "2026-10-03",
                "price_is_seed": False, "price_source": "Agmarknet"}
PRICE_TOMATO = {"price_per_quintal": 1824, "price_level": "state", "price_date": "2026-10-03",
                "price_is_seed": False, "price_source": "Agmarknet"}


@pytest.fixture
def baselines(tmp_path):
    p = tmp_path / "yield_baselines.csv"
    p.write_text(BASELINES)
    return impact.YieldBaselines.load(p)


def test_slope_case(baselines):
    # potato early blight: slope 0.26, cap 40, S = 20 -> 5.2 %; Hassan district 18,450 kg/ha; 2 ha; ₹1,224/q
    loss = {"cap_pct": 40, "slope": 0.26, "control_efficacy": 0.6, "source_text": "Yellareddygari et al. 2018"}
    base = baselines.lookup("potato", "Karnataka", "Hassan")
    out = impact.estimate(20, loss, base, 2.0, PRICE_POTATO)
    assert out["loss_pct"] == 5.2
    assert out["baseline_kg_ha"] == 18450 and out["baseline_level"] == "district"
    assert out["kg_lost_untreated"] == 1919            # 18450 * 2 * 0.052 = 1918.8
    assert out["rupees_untreated"] == 23486            # 1918.8 * 12.24 = 23486.1
    assert out["kg_lost_treated"] == 768               # 1918.8 * 0.4 = 767.52
    assert out["rupees_treated"] == 9394               # 767.52 * 12.24 = 9394.4
    assert out["treatment_delta_rupees"] == 14092
    assert out["per_hectare"] is False and out["area_ha"] == 2.0
    assert out["price_level"] == "district" and out["price_is_seed"] is False and out["price_date"] == "2026-10-03"
    assert out["loss_source"] == "Yellareddygari et al. 2018" and out["loss_type"] == "yield"


def test_default_slope_case(baselines):
    # tomato late blight: cap 79, no slope -> 79 / 50 = 1.58; S = 30 -> 47.4 %; national 25,100; per hectare
    loss = {"cap_pct": 79, "slope": None, "control_efficacy": 0.6, "source_text": "x"}
    base = baselines.lookup("tomato", "Karnataka", "Kolar")
    out = impact.estimate(30, loss, base, None, PRICE_TOMATO)
    assert base["level"] == "national"
    assert out["loss_pct"] == 47.4
    assert out["kg_lost_untreated"] == 11897           # 25100 * 0.474 = 11897.4
    assert out["rupees_untreated"] == 217009           # 11897.4 * 18.24 = 217008.6
    assert out["kg_lost_treated"] == 4759              # 4758.96
    assert out["rupees_treated"] == 86803              # 4758.96 * 18.24 = 86803.4
    assert out["treatment_delta_rupees"] == 130206
    assert out["per_hectare"] is True and out["area_ha"] == 1.0


def test_cap_applies(baselines):
    loss = {"cap_pct": 79, "slope": None, "control_efficacy": 0.6}
    out = impact.estimate(60, loss, baselines.lookup("tomato", None, None), None, None)
    assert out["loss_pct"] == 79                        # min(79, 1.58 * 60 = 94.8)


def test_efficacy_zero(baselines):
    # tomato bacterial spot: cap 50 -> slope 1; S = 10 -> 10 %; 25,100 kg; efficacy 0 -> no treated figures
    loss = {"cap_pct": 50, "slope": None, "control_efficacy": 0}
    out = impact.estimate(10, loss, baselines.lookup("tomato", "Punjab", "Jalandhar"), None, PRICE_TOMATO)
    assert out["kg_lost_untreated"] == 2510
    assert out["rupees_untreated"] == 45782            # 2510 * 18.24 = 45782.4
    assert out["kg_lost_treated"] is None and out["rupees_treated"] is None
    assert out["treatment_delta_rupees"] is None and out["control_efficacy"] == 0.0


def test_missing_price(baselines):
    loss = {"cap_pct": 40, "slope": 0.26, "control_efficacy": 0.6}
    out = impact.estimate(20, loss, baselines.lookup("potato", "Karnataka", "Hassan"), 2.0, None)
    assert out["kg_lost_untreated"] == 1919 and out["kg_lost_treated"] == 768
    assert out["price_per_quintal"] is None and out["price_level"] is None and out["price_date"] is None
    assert out["rupees_untreated"] is None and out["rupees_treated"] is None
    assert out["treatment_delta_rupees"] is None and out["price_is_seed"] is False


def test_seed_price_is_flagged():
    assert impact.price_fields({"price_per_quintal": 1224, "price_level": "national", "price_date": "2026-09-25",
                                "price_is_seed": True}) == (1224.0, "national", "2026-09-25", True)
    ppq, level, date, seed = impact.price_fields({"modal_price_per_quintal": 1224, "level": "seed",
                                                  "arrival_date": "2026-09-25"})
    assert (ppq, level, date, seed) == (1224.0, "national", "2026-09-25", True)
    assert impact.price_fields({"level": "state"}) == (None, None, None, False)


def test_baseline_fallback_chain(baselines):
    assert baselines.lookup("potato", "karnataka ", "  HASSAN")["level"] == "district"      # name matching
    assert baselines.lookup("potato", "Karnataka", "Kolar")["yield_kg_ha"] == 20000          # state
    assert baselines.lookup("potato", "Punjab", "Jalandhar")["level"] == "national"          # national
    assert baselines.lookup("maize", "Punjab", "Jalandhar")["yield_kg_ha"] == 3280


def test_baselines_missing_file_uses_national(tmp_path):
    b = impact.YieldBaselines.load(tmp_path / "nope.csv")
    assert b.lookup("tomato", "X", "Y") == {"yield_kg_ha": 25100, "years": "2020-21", "level": "national",
                                            "source": "Horticultural Statistics at a Glance 2021"}


@pytest.mark.parametrize("status,cls,pct,loss,expected", [
    ("ok", {"healthy": False, "severity": True}, 12, {"cap_pct": 50}, True),
    ("uncertain", {"healthy": False, "severity": True}, 12, {"cap_pct": 50}, False),
    ("ok", {"healthy": True, "severity": False}, 0, {"cap_pct": None}, False),
    ("ok", {"healthy": False, "severity": False}, None, {"cap_pct": 98}, False),     # systemic / maize
    ("ok", {"healthy": False, "severity": True}, 12, {"cap_pct": None}, False),      # no citable cap
    ("ok", {"healthy": False, "severity": True}, 12, None, False),
])
def test_should_compute(status, cls, pct, loss, expected):
    assert impact.should_compute(status, cls, pct, loss) is expected
