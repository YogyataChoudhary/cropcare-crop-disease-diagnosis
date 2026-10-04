"""TDD §9.2 yield baseline formula (ml/build_yield_baselines.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_yield_baselines as yb  # noqa: E402


def test_latest_five_years_with_both_values():
    by_year = {f"{y}-{(y + 1) % 100:02d}": [100.0 * (y - 2014), 10.0] for y in range(2015, 2023)}
    by_year["2022-23"] = [0.0, 10.0]  # production missing: year skipped
    yld, years = yb.baseline(by_year)
    # latest 5 valid years: 2017-18 .. 2021-22 -> production 300..700, area 10 each
    assert years == "2017-18 to 2021-22"
    assert yld == round(1000 * (300 + 400 + 500 + 600 + 700) / 50)


def test_needs_three_years():
    assert yb.baseline({"2020-21": [10, 1], "2021-22": [10, 1]}) is None
    assert yb.baseline({"2019-20": [10, 1], "2020-21": [10, 1], "2021-22": [20, 1]})[0] == 13333


def test_year_key_and_columns():
    assert yb.year_key("2022-23") == "2022-23"
    assert yb.year_key("2022 - 2023") == "2022-23"
    assert yb.year_key("1999") == "1999-00"
    cols = yb.find_cols(["fiscal_year", "state", "district_as_per_source", "crop", "season",
                         "area", "production", "crop_yield"])
    assert cols["year"] == "fiscal_year" and cols["district"] == "district_as_per_source"
    assert yb.find_cols(["a", "b"]) is None
