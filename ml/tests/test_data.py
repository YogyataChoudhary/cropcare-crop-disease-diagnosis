"""Phase 1 data-freeze tests (06 Implementation Plan, phase 1)."""
import csv
from collections import Counter, defaultdict
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "data" / "manifest.csv"
SPECIAL = {"excluded", "coco_negative", "background", "sample_unknown"}
USED = {"train", "val", "test", "field_dev", "field_test"}

pytestmark = pytest.mark.skipif(not MANIFEST.exists(), reason="no manifest (run make data)")


@pytest.fixture(scope="module")
def rows():
    return list(csv.DictReader(MANIFEST.open()))


@pytest.fixture(scope="module")
def class_ids():
    return {c["id"] for c in yaml.safe_load((ROOT / "server/data/classes.yaml").read_text())["classes"]}


def test_every_row_is_mapped(rows, class_ids):
    bad = [r["path"] for r in rows if r["class_id"] not in class_ids | SPECIAL]
    assert not bad, bad[:5]


def test_all_split_class_ids_exist(rows, class_ids):
    assert {r["class_id"] for r in rows if r["split"] in USED} <= class_ids


def test_no_group_spans_two_splits(rows):
    splits = defaultdict(set)
    for r in rows:
        if r["split"] in USED:
            splits[r["group_id"]].add(r["split"])
    bad = {g: s for g, s in splits.items() if len(s) > 1}
    assert not bad, list(bad.items())[:5]


def test_field_sets_have_no_pool_near_duplicate(rows):
    pool_groups = {r["group_id"] for r in rows if r["role"] == "pool" and r["group_id"]}
    leaked = [r["path"] for r in rows if r["split"] in ("field_dev", "field_test") and r["group_id"] in pool_groups]
    assert not leaked, leaked[:5]


AUG_FAMILY = {"pdr_pmbc875pr7", "potatocare", "faria"}


def test_largest_group_at_most_2_percent_of_class(rows):
    """Tuber classes (augmented family only) are grouped by construction (original + its augmented
    copies) and are exempt, as in dedup.py."""
    by_class, sources = defaultdict(Counter), defaultdict(set)
    for r in rows:
        if r["role"] == "pool" and r["group_id"] and r["class_id"] not in SPECIAL:
            by_class[r["class_id"]][r["group_id"]] += 1
            sources[r["class_id"]].add(r["source"])
    by_class = {c: g for c, g in by_class.items() if not sources[c] <= AUG_FAMILY}
    bad = {c: g.most_common(1)[0][1] / sum(g.values()) for c, g in by_class.items()
           if g.most_common(1)[0][1] / sum(g.values()) > 0.02}
    assert not bad, bad


def test_every_kept_class_has_100_groups(rows):
    groups = defaultdict(set)
    for r in rows:
        if r["split"] in ("train", "val", "test"):
            groups[r["class_id"]].add(r["group_id"])
    assert all(len(g) >= 100 for g in groups.values()), {c: len(g) for c, g in groups.items() if len(g) < 100}
