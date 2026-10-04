"""Knowledge base validation and rendering (03 Data Model 5.3; 01 TDD 8, 9.6)."""

import shutil
from pathlib import Path

import pytest
import yaml

from app.services.kb import EXCLUDED_ACTIVES, KB, LANGS, KBError, excluded_match

DATA = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(scope="module")
def classes():
    return yaml.safe_load((DATA / "classes.yaml").read_text())


@pytest.fixture(scope="module")
def kb(classes):
    return KB.load(DATA, classes)


@pytest.fixture
def data_copy(tmp_path):
    """Writable copy of sources.yaml + kb/ for breaking files."""
    shutil.copy(DATA / "sources.yaml", tmp_path / "sources.yaml")
    shutil.copytree(DATA / "kb", tmp_path / "kb")
    return tmp_path


def _edit(path: Path, fn):
    d = yaml.safe_load(path.read_text())
    fn(d)
    path.write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False))


def _raw_entries():
    return {p.stem: yaml.safe_load(p.read_text()) for p in sorted((DATA / "kb").glob("*.yaml"))}


# ------------------------------------------------------------ real KB is valid
def test_real_kb_loads(kb, classes):
    ids = [c["id"] for c in classes["classes"]]
    assert sorted(kb.class_ids()) == sorted(ids)
    assert len(ids) == 26
    assert kb.version().startswith("kb-")


def test_every_class_has_file_with_all_languages(classes):
    entries = _raw_entries()
    for c in classes["classes"]:
        e = entries[c["id"]]
        assert set(LANGS) <= set(e["summary"])
        for step in e["cultural"]:
            assert all(step["text"][lang].strip() for lang in LANGS)


def test_every_source_id_exists():
    sources = yaml.safe_load((DATA / "sources.yaml").read_text())
    for cid, e in _raw_entries().items():
        for step in e["cultural"]:
            assert step["source"] in sources, cid
        for line in e["chemical"]:
            assert line["source"] in sources, cid
            assert line["cibrc_source"] is None or line["cibrc_source"] in sources, cid


def test_no_excluded_actives_in_kb():
    for cid, e in _raw_entries().items():
        for line in e["chemical"]:
            assert excluded_match(line["active"]) is None, (cid, line["active"])


def test_confirmed_lines_cite_a_dated_cibrc_list():
    sources = yaml.safe_load((DATA / "sources.yaml").read_text())
    n = 0
    for e in _raw_entries().values():
        for line in e["chemical"]:
            if line["cibrc"] == "confirmed":
                n += 1
                assert sources[line["cibrc_source"]]["list_date"]
    assert n > 0


def test_translations_native_reviewed():
    # kn/hi/ta native review done 2026-10-04 (decisions.md)
    for e in _raw_entries().values():
        assert all(e["reviewed"][lang] is True for lang in ("en", "kn", "hi", "ta"))


@pytest.mark.parametrize(
    "active",
    ["Streptomycin sulphate + Tetracycline", "STREPTOCYCLINE", "Phorate", "Carbofuran 3% CG",
     "Oxydemeton methyl", "Methyl demeton", "Ethyl mercury chloride", "Monocrotophos", "Dichlorvos", "Dimethoate 30% EC"],
)
def test_excluded_match_variants(active):
    assert excluded_match(active) is not None


def test_excluded_match_allows_normal_actives():
    for a in ("Mancozeb", "Chlorpyriphos", "Thiamethoxam", "Copper oxychloride"):
        assert excluded_match(a) is None
    assert "streptomycin" in EXCLUDED_ACTIVES


# ------------------------------------------------------------ broken KB refuses
def _expect_error(data_dir, classes, needle):
    with pytest.raises(KBError) as ei:
        KB.load(data_dir, classes)
    assert any(needle in e for e in ei.value.errors), ei.value.errors


def test_missing_language_raises(data_copy, classes):
    _edit(data_copy / "kb/tomato_leaf_early_blight.yaml", lambda d: d["summary"].pop("ta"))
    _expect_error(data_copy, classes, "missing or empty 'ta'")


def test_empty_cultural_text_raises(data_copy, classes):
    def f(d):
        d["cultural"][0]["text"]["kn"] = "  "
    _edit(data_copy / "kb/potato_leaf_late_blight.yaml", f)
    _expect_error(data_copy, classes, "cultural[0].text: missing or empty 'kn'")


def test_unknown_source_raises(data_copy, classes):
    def f(d):
        d["chemical"][0]["source"] = "NOPE"
    _edit(data_copy / "kb/tomato_leaf_early_blight.yaml", f)
    _expect_error(data_copy, classes, "source 'NOPE' not in sources.yaml")


def test_excluded_active_raises(data_copy, classes):
    def f(d):
        d["chemical_policy"] = "list"
        d["chemical"] = [{"active": "Streptocycline", "formulation": "SP", "dose": "0.5 g per L",
                          "phi_days": None, "cibrc": "not_confirmed", "source": "TN-BLS",
                          "cibrc_source": None}]
    _edit(data_copy / "kb/tomato_leaf_bacterial_spot.yaml", f)
    _expect_error(data_copy, classes, "matches excluded ingredient")


def test_missing_class_file_raises(data_copy, classes):
    (data_copy / "kb/maize_leaf_grasshopper.yaml").unlink()
    _expect_error(data_copy, classes, "kb/maize_leaf_grasshopper.yaml: missing")


def test_extra_class_file_raises(data_copy, classes):
    shutil.copy(data_copy / "kb/maize_leaf_grasshopper.yaml", data_copy / "kb/maize_leaf_leaf_beetle.yaml")
    _expect_error(data_copy, classes, "no such class in classes.yaml")


def test_yaml_syntax_error_raises(data_copy, classes):
    (data_copy / "kb/tomato_leaf_healthy.yaml").write_text("class_id: [unclosed\n")
    _expect_error(data_copy, classes, "YAML parse error")


def test_policy_mismatch_raises(data_copy, classes):
    _edit(data_copy / "kb/maize_leaf_grasshopper.yaml", lambda d: d.update(chemical_policy="list"))
    _expect_error(data_copy, classes, "needs at least one chemical line")


def test_efficacy_rules_raise(data_copy, classes):
    # 0.6 on a severity:false class (maize severity is off since phase 3b)
    _edit(data_copy / "kb/maize_leaf_common_rust.yaml", lambda d: d.update(control_efficacy=0.6))
    # 0.6 without a confirmed line
    _edit(data_copy / "kb/tomato_leaf_leaf_mold.yaml", lambda d: d.update(control_efficacy=0.6))
    with pytest.raises(KBError) as ei:
        KB.load(data_copy, classes)
    errs = "\n".join(ei.value.errors)
    assert "maize_leaf_common_rust.yaml: control_efficacy must be 0 for a class with severity: false" in errs
    assert "tomato_leaf_leaf_mold.yaml: control_efficacy 0.6 needs at least one confirmed" in errs


def test_healthy_rules_raise(data_copy, classes):
    def f(d):
        d["loss"]["type"] = "yield"
    _edit(data_copy / "kb/tomato_leaf_healthy.yaml", f)
    _expect_error(data_copy, classes, "healthy class needs loss.type 'none'")


def test_cibrc_list_without_date_raises(data_copy, classes):
    _edit(data_copy / "sources.yaml", lambda d: d["CIB-F26"].update(list_date=None))
    _expect_error(data_copy, classes, "CIBRC list source must carry list_date")


def test_all_errors_reported_together(data_copy, classes):
    (data_copy / "kb/maize_leaf_grasshopper.yaml").unlink()
    _edit(data_copy / "kb/tomato_leaf_early_blight.yaml", lambda d: d["summary"].pop("hi"))
    with pytest.raises(KBError) as ei:
        KB.load(data_copy, classes)
    assert len(ei.value.errors) >= 2
    assert "knowledge base validation failed" in str(ei.value)


# ------------------------------------------------------------ rendering
def test_advice_shape_and_lang(kb):
    a = kb.advice("tomato_leaf_early_blight", "hi")
    assert set(a) == {"class_id", "summary", "cultural", "chemical_policy", "chemical",
                      "machine_translated", "storage_loss_text"}
    assert a["machine_translated"] is False                                    # hi reviewed
    assert "फफूंद" in a["summary"]
    line = a["chemical"][0]
    assert line["active"] == "Mancozeb" and line["phi_days"] == 10 and line["cibrc"] == "confirmed"
    assert line["cibrc_source"]["list_date"] == "2026-03-31"
    assert set(line["source"]) == {"key", "title", "publisher", "url", "region", "list_date"}
    assert a["cultural"][0]["source"]["key"] == "TN-EB"


def test_advice_english_fallback(kb):
    en = kb.advice("potato_leaf_late_blight", "en")
    assert en["machine_translated"] is False
    fr = kb.advice("potato_leaf_late_blight", "fr")  # unsupported language -> English
    assert fr["summary"] == en["summary"] and fr["machine_translated"] is False
    # chemical names and doses are never translated
    assert kb.advice("potato_leaf_late_blight", "ta")["chemical"] == en["chemical"]


def test_advice_policies_and_storage_text(kb):
    assert kb.advice("tomato_leaf_mosaic_virus", "en")["chemical_policy"] == "none"
    assert kb.advice("tomato_leaf_leaf_mold", "en")["chemical"] == []
    assert kb.advice("potato_tuber_dry_rot", "kn")["storage_loss_text"].startswith("6 ರಿಂದ 25%")
    assert kb.advice("tomato_leaf_early_blight", "kn")["storage_loss_text"] is None


def test_officer_fields(kb):
    o = kb.officer("potato_leaf_early_blight")
    assert o["loss"] == {"type": "yield", "cap_pct": 40, "slope": 0.26,
                         "source_text": o["loss"]["source_text"]}
    assert o["control_efficacy"] == 0.6
    assert o["weather_rule"] == "humid_wet" and o["evidence"] == "strong" and o["severity"] is True
    assert o["summary"] == kb.advice("potato_leaf_early_blight", "en")["summary"]


def test_loss_values(kb):
    eb = kb.loss("tomato_leaf_early_blight")  # default slope = cap / 50
    assert eb["cap_pct"] == 79 and eb["slope"] is None and eb["slope_effective"] == pytest.approx(1.58)
    assert eb["control_efficacy"] == 0.6
    peb = kb.loss("potato_leaf_early_blight")  # literature slope
    assert peb["slope"] == 0.26 and peb["slope_effective"] == 0.26 and peb["cap_pct"] == 40
    pb = kb.loss("potato_leaf_bacterial")  # bacterial with a sourced line
    assert pb["control_efficacy"] == 0.3 and pb["cap_pct"] == 80
    rust = kb.loss("maize_leaf_common_rust")  # maize severity off: stored but efficacy 0
    assert rust["slope"] == 0.47 and rust["cap_pct"] == 61 and rust["control_efficacy"] == 0
    dry = kb.loss("potato_tuber_dry_rot")
    assert dry["type"] == "storage" and dry["cap_pct"] is None and dry["slope_effective"] is None
    assert kb.loss("maize_leaf_healthy")["type"] == "none"


def test_unknown_class_raises_keyerror(kb):
    with pytest.raises(KeyError):
        kb.advice("tomato_leaf_nonexistent", "en")


def test_unreviewed_language_is_marked_machine_translated(data_copy, classes):
    _edit(data_copy / "kb" / "tomato_leaf_early_blight.yaml", lambda d: d["reviewed"].update(kn=False))
    k = KB.load(data_copy, classes)
    assert k.advice("tomato_leaf_early_blight", "kn")["machine_translated"] is True
    assert k.advice("tomato_leaf_early_blight", "hi")["machine_translated"] is False
