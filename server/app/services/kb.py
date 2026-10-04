"""Knowledge base: load, validate and render per-class advice.

Spec: 01 TDD section 8 (rules), 9.6 (loss parameters), Appendix A (seed content);
03 Data Model section 5 (format and validation). Payload shapes follow
`shared/types.ts` (`Advice`, `ChemicalLine`, `SourceRef`, `KbEntryOfficer`).

`KB.load()` validates everything and raises `KBError` listing every problem;
the server refuses to start in that case (FRD FR-S05).
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

import yaml

LANGS = ("en", "kn", "hi", "ta")
POLICIES = ("list", "consult", "none")
CIBRC_STATUS = ("confirmed", "not_confirmed")
LOSS_TYPES = ("yield", "quality", "storage", "none")
REGIONS = ("india", "non_india")
EFFICACIES = (0, 0.3, 0.6)

# 01 TDD section 8.1 rule 5. Matched case-insensitively against `active`,
# ignoring spaces, hyphens and punctuation.
EXCLUDED_ACTIVES = (
    "phosphamidon",
    "dimethoate",          # project choice 2026-10-04: restricted in India (S.O. 4294(E)), WHO class II
    "phorate",
    "carbofuran",
    "monocrotophos",
    "dichlorvos",
    "ddvp",
    "methyl demeton",
    "demeton-s-methyl",
    "oxydemeton-methyl",
    "endosulfan",
    "lindane",
    "gamma-hch",
    "chlordane",
    "organomercurial",
    "mercury",
    "mercuric",
    "mercurous",
    "streptomycin",
    "tetracycline",
    "streptocycline",
)

SOURCE_FIELDS = ("title", "publisher", "url", "region", "accessed", "list_date")
CHEM_FIELDS = ("active", "formulation", "dose", "phi_days", "cibrc", "source", "cibrc_source")
ENTRY_KEYS = {
    "class_id", "reviewed", "summary", "cultural", "chemical_policy", "chemical",
    "loss", "storage_loss_text", "control_efficacy",
}


class KBError(Exception):
    """Raised when the knowledge base fails validation (03 Data Model 5.3)."""

    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        msg = f"knowledge base validation failed ({len(self.errors)} problem(s)):\n" + "\n".join(
            f"  - {e}" for e in self.errors
        )
        super().__init__(msg)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


_EXCLUDED_NORM = tuple(_norm(x) for x in EXCLUDED_ACTIVES)


def excluded_match(active: str) -> str | None:
    """Return the excluded name that `active` matches, or None."""
    a = _norm(active)
    for raw, n in zip(EXCLUDED_ACTIVES, _EXCLUDED_NORM):
        if n and n in a:
            return raw
    return None


def _is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _check_lang_map(v: Any, where: str, errors: list[str]) -> None:
    if not isinstance(v, dict):
        errors.append(f"{where}: must be a map with languages {list(LANGS)}")
        return
    for lang in LANGS:
        t = v.get(lang)
        if not isinstance(t, str) or not t.strip():
            errors.append(f"{where}: missing or empty '{lang}' text")
    extra = set(v) - set(LANGS)
    if extra:
        errors.append(f"{where}: unknown language keys {sorted(extra)}")


def _validate_sources(sources: Any, errors: list[str]) -> dict:
    if not isinstance(sources, dict) or not sources:
        errors.append("sources.yaml: must be a non-empty map of source keys")
        return {}
    for key, s in sources.items():
        where = f"sources.yaml:{key}"
        if not isinstance(s, dict):
            errors.append(f"{where}: must be a map")
            continue
        for f in SOURCE_FIELDS:
            if f not in s:
                errors.append(f"{where}: missing field '{f}'")
        for f in ("title", "publisher", "url"):
            if f in s and (not isinstance(s[f], str) or not s[f].strip()):
                errors.append(f"{where}: '{f}' must be a non-empty string")
        if s.get("region") not in REGIONS:
            errors.append(f"{where}: region must be one of {list(REGIONS)}")
        ld = s.get("list_date")
        if ld is not None and not (isinstance(ld, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", ld)):
            errors.append(f"{where}: list_date must be null or 'YYYY-MM-DD'")
        # Rule 7: CIBRC list sources carry list_date.
        if str(key).upper().startswith("CIB") and not ld:
            errors.append(f"{where}: CIBRC list source must carry list_date")
    return sources


def _validate_entry(
    cid: str, e: Any, cls: dict, sources: dict, errors: list[str]
) -> None:
    where = f"kb/{cid}.yaml"
    if not isinstance(e, dict):
        errors.append(f"{where}: must be a map")
        return
    if e.get("class_id") != cid:
        errors.append(f"{where}: class_id '{e.get('class_id')}' does not match file name")
    missing = {"class_id", "reviewed", "summary", "cultural", "chemical_policy", "chemical",
               "loss", "control_efficacy"} - set(e)
    if missing:
        errors.append(f"{where}: missing keys {sorted(missing)}")
    extra = set(e) - ENTRY_KEYS
    if extra:
        errors.append(f"{where}: unknown keys {sorted(extra)}")

    rev = e.get("reviewed")
    if not isinstance(rev, dict):
        errors.append(f"{where}: reviewed must be a map of language -> bool")
    else:
        for lang, v in rev.items():
            if lang not in LANGS or not isinstance(v, bool):
                errors.append(f"{where}: reviewed.{lang} must be a bool for a known language")
        for lang in ("kn", "hi", "ta"):
            if lang not in rev:
                errors.append(f"{where}: reviewed.{lang} missing")

    # Rule 3: summary and cultural text in all 4 languages.
    _check_lang_map(e.get("summary"), f"{where}: summary", errors)
    cultural = e.get("cultural")
    if not isinstance(cultural, list) or not cultural:
        errors.append(f"{where}: cultural must be a non-empty list")
        cultural = []
    for i, step in enumerate(cultural):
        w = f"{where}: cultural[{i}]"
        if not isinstance(step, dict):
            errors.append(f"{w}: must be a map with text and source")
            continue
        _check_lang_map(step.get("text"), f"{w}.text", errors)
        if step.get("source") not in sources:  # Rule 2
            errors.append(f"{w}: source '{step.get('source')}' not in sources.yaml")

    # Rule 4: chemical policy vs lines.
    policy = e.get("chemical_policy")
    chem = e.get("chemical")
    if policy not in POLICIES:
        errors.append(f"{where}: chemical_policy must be one of {list(POLICIES)}")
    if not isinstance(chem, list):
        errors.append(f"{where}: chemical must be a list (use [] when empty)")
        chem = []
    if policy == "list" and not chem:
        errors.append(f"{where}: chemical_policy 'list' needs at least one chemical line")
    if policy in ("consult", "none") and chem:
        errors.append(f"{where}: chemical_policy '{policy}' must have no chemical lines")

    n_confirmed = 0
    for i, line in enumerate(chem):
        w = f"{where}: chemical[{i}]"
        if not isinstance(line, dict):
            errors.append(f"{w}: must be a map")
            continue
        for f in CHEM_FIELDS:
            if f not in line:
                errors.append(f"{w}: missing field '{f}'")
        for f in ("active", "formulation", "dose"):
            if f in line and (not isinstance(line[f], str) or not line[f].strip()):
                errors.append(f"{w}: '{f}' must be a non-empty string")
        phi = line.get("phi_days")
        if phi is not None and (not isinstance(phi, int) or isinstance(phi, bool) or phi < 0):
            errors.append(f"{w}: phi_days must be a non-negative integer or null")
        if line.get("cibrc") not in CIBRC_STATUS:
            errors.append(f"{w}: cibrc must be one of {list(CIBRC_STATUS)}")
        if line.get("source") not in sources:
            errors.append(f"{w}: source '{line.get('source')}' not in sources.yaml")
        cs = line.get("cibrc_source")
        if cs is not None and cs not in sources:
            errors.append(f"{w}: cibrc_source '{cs}' not in sources.yaml")
        if line.get("cibrc") == "confirmed":
            n_confirmed += 1
            if cs is None:
                errors.append(f"{w}: a confirmed line needs cibrc_source")
            elif cs in sources and not sources[cs].get("list_date"):
                errors.append(f"{w}: cibrc_source '{cs}' has no list_date")
        active = line.get("active")
        if isinstance(active, str):
            hit = excluded_match(active)  # Rule 5
            if hit:
                errors.append(f"{w}: active '{active}' matches excluded ingredient '{hit}'")

    # Loss block.
    loss = e.get("loss")
    if not isinstance(loss, dict):
        errors.append(f"{where}: loss must be a map")
        loss = {}
    else:
        for f in ("type", "cap_pct", "slope", "source_text"):
            if f not in loss:
                errors.append(f"{where}: loss.{f} missing")
        if loss.get("type") not in LOSS_TYPES:
            errors.append(f"{where}: loss.type must be one of {list(LOSS_TYPES)}")
        cap = loss.get("cap_pct")
        if cap is not None and (not _is_num(cap) or not 0 < cap <= 100):
            errors.append(f"{where}: loss.cap_pct must be null or in (0, 100]")
        slope = loss.get("slope")
        if slope is not None and (not _is_num(slope) or slope <= 0):
            errors.append(f"{where}: loss.slope must be null or > 0")
        if slope is not None and cap is None:
            errors.append(f"{where}: loss.slope set without loss.cap_pct")
        st = loss.get("source_text")
        if st is not None and not isinstance(st, str):
            errors.append(f"{where}: loss.source_text must be a string or null")
        if cap is not None and not st:
            errors.append(f"{where}: loss.cap_pct needs a source_text")

    slt = e.get("storage_loss_text")
    if slt is not None:
        _check_lang_map(slt, f"{where}: storage_loss_text", errors)
    if cls.get("organ") == "tuber":
        if not cls.get("healthy") and slt is None:
            errors.append(f"{where}: diseased tuber class needs storage_loss_text")
        if loss.get("cap_pct") is not None:
            errors.append(f"{where}: tuber classes have loss.cap_pct null (TDD Appendix A.4)")
    elif slt is not None:
        errors.append(f"{where}: storage_loss_text is for tuber classes only")

    # Rule 6: efficacy and healthy constraints.
    eff = e.get("control_efficacy")
    if not _is_num(eff) or not any(abs(eff - x) < 1e-9 for x in EFFICACIES):
        errors.append(f"{where}: control_efficacy must be one of {list(EFFICACIES)}")
    else:
        if not cls.get("severity") and eff != 0:
            errors.append(f"{where}: control_efficacy must be 0 for a class with severity: false")
        if abs(eff - 0.6) < 1e-9 and n_confirmed == 0:
            errors.append(f"{where}: control_efficacy 0.6 needs at least one confirmed chemical line")
        if abs(eff - 0.3) < 1e-9 and (cls.get("kind") != "bacterial" or not chem):
            errors.append(f"{where}: control_efficacy 0.3 is only for a bacterial class with a sourced chemical line")
    if cls.get("healthy"):
        if loss.get("type") != "none":
            errors.append(f"{where}: healthy class needs loss.type 'none'")
        if policy != "none":
            errors.append(f"{where}: healthy class needs chemical_policy 'none'")


class KB:
    """Validated knowledge base. Build with `KB.load(data_dir, classes)`."""

    def __init__(self, entries: dict[str, dict], sources: dict[str, dict],
                 classes: dict[str, dict], version: str):
        self._entries = entries
        self._sources = sources
        self._classes = classes
        self._version = version

    # ------------------------------------------------------------------ load
    @classmethod
    def load(cls, data_dir: Path, classes: dict) -> "KB":
        """Load `<data_dir>/sources.yaml` and `<data_dir>/kb/*.yaml` and validate.

        `classes` is the parsed `classes.yaml` dict. Raises `KBError` listing every
        problem found (03 Data Model 5.3).
        """
        data_dir = Path(data_dir)
        errors: list[str] = []
        h = hashlib.sha256()

        class_list = (classes or {}).get("classes") if isinstance(classes, dict) else None
        if not isinstance(class_list, list) or not class_list:
            raise KBError(["classes.yaml: no classes given"])
        by_id = {c["id"]: c for c in class_list if isinstance(c, dict) and "id" in c}

        src_path = data_dir / "sources.yaml"
        sources: dict = {}
        try:
            raw = src_path.read_bytes()
            h.update(b"sources.yaml\0" + raw)
            sources = _validate_sources(yaml.safe_load(raw), errors)
        except FileNotFoundError:
            errors.append(f"{src_path}: file not found")
        except yaml.YAMLError as ex:
            errors.append(f"sources.yaml: YAML parse error: {ex}")

        kb_dir = data_dir / "kb"
        files = sorted(kb_dir.glob("*.yaml")) if kb_dir.is_dir() else []
        if not kb_dir.is_dir():
            errors.append(f"{kb_dir}: directory not found")
        file_ids = {p.stem for p in files}

        # Rule 1: one KB file per class, and vice versa.
        for cid in by_id:
            if cid not in file_ids:
                errors.append(f"kb/{cid}.yaml: missing (class in classes.yaml)")
        for fid in sorted(file_ids - set(by_id)):
            errors.append(f"kb/{fid}.yaml: no such class in classes.yaml")

        entries: dict[str, dict] = {}
        for p in files:
            cid = p.stem
            try:
                raw = p.read_bytes()
                h.update(p.name.encode() + b"\0" + raw)
                data = yaml.safe_load(raw)
            except yaml.YAMLError as ex:
                errors.append(f"kb/{p.name}: YAML parse error: {ex}")
                continue
            if cid not in by_id:
                continue
            _validate_entry(cid, data, by_id[cid], sources, errors)
            entries[cid] = data

        if errors:
            raise KBError(errors)
        return cls(entries, sources, by_id, "kb-" + h.hexdigest()[:12])

    # --------------------------------------------------------------- helpers
    def version(self) -> str:
        """Content hash of sources.yaml and all KB files."""
        return self._version

    def class_ids(self) -> list[str]:
        return list(self._entries)

    def _entry(self, class_id: str) -> dict:
        try:
            return self._entries[class_id]
        except KeyError:
            raise KeyError(f"unknown class_id: {class_id}") from None

    def source_ref(self, key: str | None) -> dict | None:
        """`SourceRef` payload for a sources.yaml key (None for None)."""
        if key is None:
            return None
        s = self._sources[key]
        return {
            "key": key,
            "title": s["title"],
            "publisher": s["publisher"],
            "url": s["url"],
            "region": s["region"],
            "list_date": s.get("list_date"),
        }

    @staticmethod
    def _pick(text: dict, lang: str) -> str:
        """Text in `lang`, falling back to English when missing or empty."""
        t = text.get(lang)
        return t if isinstance(t, str) and t.strip() else text["en"]

    # ---------------------------------------------------------------- public
    def advice(self, class_id: str, lang: str) -> dict:
        """Farmer `Advice` payload rendered in `lang` (shared/types.ts).

        An unknown language falls back to English. `machine_translated` is true
        when the entry is not marked reviewed for `lang` (FRD FR-A44); English
        is the source text and is never machine translated.
        """
        e = self._entry(class_id)
        if lang not in LANGS:
            lang = "en"
        reviewed = e.get("reviewed") or {}
        machine = lang != "en" and not reviewed.get(lang, False)
        slt = e.get("storage_loss_text")
        return {
            "class_id": class_id,
            "summary": self._pick(e["summary"], lang),
            "cultural": [
                {"text": self._pick(s["text"], lang), "source": self.source_ref(s["source"])}
                for s in e["cultural"]
            ],
            "chemical_policy": e["chemical_policy"],
            "chemical": [
                {
                    "active": c["active"],
                    "formulation": c["formulation"],
                    "dose": c["dose"],
                    "phi_days": c["phi_days"],
                    "cibrc": c["cibrc"],
                    "source": self.source_ref(c["source"]),
                    "cibrc_source": self.source_ref(c.get("cibrc_source")),
                }
                for c in e["chemical"]
            ],
            "machine_translated": machine,
            "storage_loss_text": self._pick(slt, lang) if slt else None,
        }

    def officer(self, class_id: str, lang: str = "en") -> dict:
        """Officer `KbEntryOfficer` payload: advice plus loss and class fields."""
        e = self._entry(class_id)
        cls = self._classes[class_id]
        out = self.advice(class_id, lang)
        loss = e["loss"]
        out.update(
            {
                "loss": {
                    "type": loss["type"],
                    "cap_pct": loss["cap_pct"],
                    "slope": loss["slope"],
                    "source_text": loss["source_text"],
                },
                "control_efficacy": e["control_efficacy"],
                "weather_rule": cls.get("weather_rule", "none"),
                "evidence": cls.get("evidence"),
                "severity": bool(cls.get("severity")),
            }
        )
        return out

    def loss(self, class_id: str) -> dict:
        """Loss parameters for the impact estimate (01 TDD 9.6).

        `slope` is the stored value (None means cap_pct / 50); `slope_effective`
        applies that default. Both are None when cap_pct is None.
        """
        e = self._entry(class_id)
        loss = e["loss"]
        cap = loss["cap_pct"]
        slope = loss["slope"]
        eff_slope = None if cap is None else (slope if slope is not None else cap / 50)
        return {
            "type": loss["type"],
            "cap_pct": cap,
            "slope": slope,
            "slope_effective": eff_slope,
            "source_text": loss["source_text"],
            "control_efficacy": e["control_efficacy"],
        }
