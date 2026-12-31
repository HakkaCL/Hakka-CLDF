#!/usr/bin/env python3
"""CLDF Integrity & Copyright Firewall test suite for Hakka-CLDF (WP1 Phase D).

Run with::

    .venv/bin/pytest -q tests/test_cldf_integrity.py

The suite covers every gate in ``specs/cldf_contract.yaml``:

1. ``cldf validate`` on the real Wordlist (0 errors / 0 warnings).
2. ``cldf validate`` on the StructureDataset fixture (and on real W4 data when
   it is present).
3. 231 open-source language rows (229 base + 2 Meixian diachronic slices) with
   coordinates, traditional ``Subgroup``, Glottocode / ISO codes, and exact
   contract flags.
4. CLTS/BIPA segment validity >= 99.5 % on non-dirty character forms.
5. Core phylogenetic matrix: >= 180 base lects with >= 1,000 characters.
6. All three diachronic axes present with non-empty overlapping character sets.
7. Copyright firewall: zero gloss prose, example markers, etymology citations,
   ``#`` markers, or ``lpa`` placeholders in any emitted cell.

The suite deliberately uses the real generated ``cldf/wordlist/`` rather than a
toy sample; the StructureDataset is tested against the committed fixture and,
when available, against the real W4 output.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import json
import logging
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterator

import pytest

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
SCRIPTS = REPO / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
DATA = REPO / "data"
DB = REPO.parent / "hakka" / "python" / "src" / "pyhakka" / "data" / "hakka.sqlite3"
WORDLIST = REPO / "cldf" / "wordlist"
STRUCTURE = REPO / "cldf" / "structure"
FIXTURE = ROOT / "fixtures" / "mock_mc"
CLTS_PATH = REPO / ".cache" / "clts"

WORDLIST_METADATA = WORDLIST / "Wordlist-metadata.json"
STRUCTURE_METADATA = STRUCTURE / "StructureDataset-metadata.json"

FORBIDDEN_PATTERNS = ("～", "《广韵》", "《玉篇》", "《说文》", "#", "指鸡", "少说", "指物", "指人")
ID_RE = re.compile(r"^[a-zA-Z0-9_-]+$")

# Contract counts (pure open-source 231-lect release) -----------------------
EXPECTED_LANGUAGES = 231
EXPECTED_HAKKA = 231
EXPECTED_TONGYONG = 0
EXPECTED_CHAR_PARAMS = 17775
EXPECTED_CONCEPTS = 0
EXPECTED_BASE_FORMS = 706722
EXPECTED_SLICE_FORMS = 7601
EXPECTED_TY_FORMS = 0
EXPECTED_FORMS = 714323
EXPECTED_ISLAND = 42
EXPECTED_DISPERSED = 96
EXPECTED_HISTORICAL = 4
EXPECTED_SHE = 16
AXIS_OVERLAP = {
    "meixian_axis": 1576,
    "xinan_east_prd_axis": 206,
    "tingzhou_axis": 1099,
}


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------


class CollectingHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:  # pragma: no cover - trivial
        self.records.append(record)


def validate_with_log(metadata: Path) -> tuple[bool, list[logging.LogRecord]]:
    """Run the real pycldf validator and return (ok, records)."""
    from pycldf import Dataset

    ds = Dataset.from_metadata(str(metadata))
    handler = CollectingHandler()
    logger = logging.getLogger(f"pytest.pycldf.{metadata.parent.name}.{id(handler)}")
    logger.handlers[:] = [handler]
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    ok = ds.validate(log=logger)
    return bool(ok), handler.records


def read_csv(path: Path) -> Iterator[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        yield from csv.DictReader(fh)


def read_tsv_any(path: Path) -> Iterator[dict[str, str]]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", newline="") as fh:  # type: ignore[operator]
        yield from csv.DictReader(fh, delimiter="\t")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Session fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def wordlist_validation() -> tuple[bool, list[logging.LogRecord]]:
    assert WORDLIST_METADATA.exists(), f"missing {WORDLIST_METADATA}; run build_cldf.py first"
    return validate_with_log(WORDLIST_METADATA)


@pytest.fixture(scope="session")
def mock_structure_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    import build_cldf

    out = tmp_path_factory.mktemp("mock_structure")
    rc = build_cldf.main(
        [
            "--data-dir",
            str(DATA),
            "--mc-dir",
            str(FIXTURE),
            "--out-dir",
            str(out),
            "--modules",
            "structure",
            "--quiet",
        ]
    )
    assert rc == 0
    return out


@pytest.fixture(scope="session")
def mock_structure_validation(mock_structure_dir: Path) -> tuple[bool, list[logging.LogRecord]]:
    metadata = mock_structure_dir / "structure" / "StructureDataset-metadata.json"
    return validate_with_log(metadata)


def find_real_mc_dir() -> Path | None:
    candidates = [REPO / "data" / "mc", REPO / "work" / "w4_mc"]
    for candidate in candidates:
        catalog = candidate / "mc_feature_catalog.json"
        innovations = candidate / "mc_innovations_231.tsv"
        innovations_gz = candidate / "mc_innovations_231.tsv.gz"
        if catalog.exists() and (innovations.exists() or innovations_gz.exists()):
            return candidate
    return None


@pytest.fixture(scope="session")
def real_mc_dir() -> Path | None:
    return find_real_mc_dir()


# ---------------------------------------------------------------------------
# Gate 1/2: saxon validation
# ---------------------------------------------------------------------------


def test_gate1_wordlist_pycldf_validate(wordlist_validation) -> None:
    ok, records = wordlist_validation
    errors = [r for r in records if r.levelno >= logging.ERROR]
    warnings = [r for r in records if r.levelno == logging.WARNING]
    assert ok, "pycldf validation failed:\n" + "\n".join(r.getMessage() for r in errors)
    assert not errors, "\n".join(r.getMessage() for r in errors)
    assert not warnings, "\n".join(r.getMessage() for r in warnings)


def test_gate1_cldf_cli_on_structure_fixture(mock_structure_dir: Path) -> None:
    """Exercise the real ``cldf validate`` CLI end-to-end (fast fixture).

    The full Wordlist is validated through the identical pycldf code path in
    ``test_gate1_wordlist_pycldf_validate``; the full CLI run takes ~3 minutes
    and is recorded in SUMMARY.md.
    """
    exe = Path(sys.executable).parent / "cldf"
    assert exe.exists(), exe
    proc = subprocess.run(
        [str(exe), "validate", str(mock_structure_dir / "structure" / "StructureDataset-metadata.json")],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert "ERROR" not in proc.stderr


def test_gate2_mock_structure_pycldf_validate(mock_structure_validation) -> None:
    ok, records = mock_structure_validation
    errors = [r for r in records if r.levelno >= logging.ERROR]
    warnings = [r for r in records if r.levelno == logging.WARNING]
    assert ok, "mock StructureDataset validation failed:\n" + "\n".join(
        r.getMessage() for r in errors
    )
    assert not errors
    assert not warnings


def test_gate2_shipped_structure_pycldf_validate() -> None:
    """Validate the real StructureDataset if it has been compiled."""
    if not STRUCTURE_METADATA.exists():
        pytest.skip("cldf/structure not built yet; run build_cldf.py --mc-dir <W4 outputs>")
    ok, records = validate_with_log(STRUCTURE_METADATA)
    errors = [r for r in records if r.levelno >= logging.ERROR]
    warnings = [r for r in records if r.levelno == logging.WARNING]
    assert ok, "\n".join(r.getMessage() for r in errors)
    assert not errors
    assert not warnings

    languages = list(read_csv(STRUCTURE / "languages.csv"))
    parameters = list(read_csv(STRUCTURE / "parameters.csv"))
    codes = list(read_csv(STRUCTURE / "codes.csv"))
    values = list(read_csv(STRUCTURE / "values.csv"))
    raw_catalog = load_json(DATA / "mc" / "mc_feature_catalog.json")
    catalog = raw_catalog["features"] if isinstance(raw_catalog, dict) else raw_catalog
    expected_codes = sum(len(f["codes"]) for f in catalog)
    assert len(languages) == EXPECTED_HAKKA
    assert len(parameters) == len(catalog) == 105
    assert len(codes) == expected_codes == 663
    assert len(values) == EXPECTED_HAKKA * len(catalog) == 24255
    assert {r["Domain"] for r in parameters} == {
        "tone", "initial", "final", "coda", "isogloss"
    }
    code_ids = {r["ID"] for r in codes}
    assert len(code_ids) == expected_codes == 663
    missing = 0
    for row in values:
        if row["Code_ID"]:
            assert row["Code_ID"] in code_ids
            assert row["Value"]
        else:
            assert row["Value"] == ""
            missing += 1
    assert missing == 121


def test_gate2_real_structure_when_available(real_mc_dir: Path | None, tmp_path: Path) -> None:
    if real_mc_dir is None:
        pytest.skip("real W4 mc_feature_catalog.json / mc_innovations_231.tsv not available yet")
    import build_cldf

    out = tmp_path / "real_structure"
    rc = build_cldf.main(
        [
            "--data-dir",
            str(DATA),
            "--mc-dir",
            str(real_mc_dir),
            "--out-dir",
            str(out),
            "--modules",
            "structure",
            "--quiet",
        ]
    )
    assert rc == 0
    metadata = out / "structure" / "StructureDataset-metadata.json"
    ok, records = validate_with_log(metadata)
    errors = [r for r in records if r.levelno >= logging.ERROR]
    warnings = [r for r in records if r.levelno == logging.WARNING]
    assert ok, "\n".join(r.getMessage() for r in errors)
    assert not errors
    assert not warnings

    languages = list(read_csv(out / "structure" / "languages.csv"))
    parameters = list(read_csv(out / "structure" / "parameters.csv"))
    values = list(read_csv(out / "structure" / "values.csv"))
    assert len(languages) == EXPECTED_HAKKA, f"real W4 matrix has {len(languages)} lects"
    assert len(parameters) >= 90, f"real W4 catalog has only {len(parameters)} features"
    assert len(values) == len(languages) * len(parameters)
    # Every state_code must be either ? (empty Code_ID) or a real code.
    code_ids = {r["ID"] for r in read_csv(out / "structure" / "codes.csv")}
    for row in values:
        if row["Code_ID"]:
            assert row["Code_ID"] in code_ids
            assert row["Value"]


# ---------------------------------------------------------------------------
# Gate 3: language inventory
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def languages() -> list[dict[str, str]]:
    return list(read_csv(WORDLIST / "languages.csv"))


@pytest.fixture(scope="session")
def parameters() -> list[dict[str, str]]:
    return list(read_csv(WORDLIST / "parameters.csv"))


@pytest.fixture
def forms() -> Iterator[dict[str, str]]:
    # Function-scoped: a 732k-row iterator cannot be shared across tests.
    return read_csv(WORDLIST / "forms.csv")


@pytest.fixture(scope="session")
def cognates() -> list[dict[str, str]]:
    path = WORDLIST / "cognates.csv"
    return list(read_csv(path)) if path.exists() else []


def test_gate3_language_inventory(languages) -> None:
    assert len(languages) == EXPECTED_LANGUAGES
    ids = [r["ID"] for r in languages]
    assert len(ids) == len(set(ids))
    assert all(ID_RE.match(x) for x in ids)

    required = {
        "ID",
        "Name",
        "Name_Trad",
        "Glottocode",
        "ISO639P3code",
        "Latitude",
        "Longitude",
        "Tier",
        "Subgroup",
        "Location",
        "Is_Strict_Island",
        "Is_Dispersed",
        "Is_Historical",
        "Is_She",
        "Year",
        "Tones_JSON",
        "Source_License",
        "Reference",
    }
    assert required <= set(languages[0])
    assert "Original_Slug" in languages[0]

    tiers = Counter(r["Tier"] for r in languages)
    assert tiers["tongyong"] == EXPECTED_TONGYONG
    assert sum(1 for r in languages if r["Tier"] in {"core", "standard", "taiwan", "mcpdict"}) == 229
    assert tiers["diachronic"] == 2

    for row in languages:
        assert row["Latitude"] and row["Longitude"], row["ID"]
        lat, lon = float(row["Latitude"]), float(row["Longitude"])
        assert -90 <= lat <= 90 and -180 <= lon <= 180, row["ID"]
        assert row["Subgroup"], row["ID"]
        assert "粤" not in row["Subgroup"], f"simplified 粤 in {row['ID']}: {row['Subgroup']}"
        expected_glottocode = "shee1238" if row["Is_She"] == "1" else "hakk1236"
        expected_iso = "shx" if row["Is_She"] == "1" else "hak"
        assert row["Glottocode"] == expected_glottocode
        assert row["ISO639P3code"] == expected_iso
        assert row["Source_License"] in {"MIT", "CC BY 4.0", "CC BY-ND 3.0 TW"}
        assert re.fullmatch(r"\d{4}", row["Year"]), row["ID"]
        json.loads(row["Tones_JSON"])  # must be valid JSON
        assert row["Original_Slug"], row["ID"]


def test_gate3_contract_flags(languages) -> None:
    assert sum(int(r["Is_Strict_Island"]) for r in languages) == EXPECTED_ISLAND
    assert sum(int(r["Is_Dispersed"]) for r in languages) == EXPECTED_DISPERSED
    assert sum(int(r["Is_Historical"]) for r in languages) == EXPECTED_HISTORICAL
    assert sum(int(r["Is_She"]) for r in languages) == EXPECTED_SHE

    # She lects: 16 exactly; 清流林畲 is Tingzhou Hakka, not She.
    she = {r["Original_Slug"] for r in languages if r["Is_She"] == "1"}
    assert len(she) == EXPECTED_SHE
    assert "mcp:清流林畲" not in she
    assert all("畲話" in r["Subgroup"] for r in languages if r["Is_She"] == "1")


def test_gate3_original_slug_inventory(languages) -> None:
    by_slug = {r["Original_Slug"]: r for r in languages}
    assert len(by_slug) == EXPECTED_LANGUAGES
    assert by_slug["meixian-1995"]["Tier"] == "diachronic"
    assert by_slug["meixian-2020"]["Tier"] == "diachronic"
    assert not any(r["Tier"] == "tongyong" or r["ID"].startswith("ty_") for r in languages)
    # The 50 formerly simplified 粤 rows are all traditional now.
    fix_map = json.loads((DATA / "subgroup_fix_map.json").read_text(encoding="utf-8"))
    simplified = {
        slug
        for item in fix_map["subgroup_normalization"]
        for slug in item["dialects"]
    }
    assert len(simplified) == 50, len(simplified)
    for slug in simplified:
        assert "粤" not in by_slug[slug]["Subgroup"], slug
        assert "粵" in by_slug[slug]["Subgroup"], slug
    assert not any("粤" in r["Subgroup"] for r in languages)


# ---------------------------------------------------------------------------
# Gate 3b/4: parameter inventory and form coverage
# ---------------------------------------------------------------------------


def test_parameters_inventory(parameters) -> None:
    assert len(parameters) == EXPECTED_CHAR_PARAMS + EXPECTED_CONCEPTS
    ids = [r["ID"] for r in parameters]
    assert len(ids) == len(set(ids))
    assert all(ID_RE.match(x) for x in ids)

    chars = [r for r in parameters if r["Parameter_Type"] == "char"]
    concepts = [r for r in parameters if r["Parameter_Type"] == "concept"]
    assert len(chars) == EXPECTED_CHAR_PARAMS
    assert len(concepts) == EXPECTED_CONCEPTS

    # Bijective CHAR_U<HEX> scheme.
    seen_codepoints = set()
    for row in chars:
        m = re.fullmatch(r"CHAR_U([0-9A-F]{4,6})", row["ID"])
        assert m, row["ID"]
        cp = int(m.group(1), 16)
        assert chr(cp) == row["Name"], (row["ID"], row["Name"])
        assert len(row["Name"]) == 1
        assert cp not in seen_codepoints
        seen_codepoints.add(cp)
        assert 0 <= int(row["Core_Dialect_Count"]) <= EXPECTED_HAKKA

    assert len(concepts) == 0


def test_forms_count_and_coverage(forms, languages, parameters) -> None:
    lang_ids = {r["ID"] for r in languages}
    param_ids = {r["ID"] for r in parameters}
    seen_ids: set[str] = set()
    counts = Counter()
    lang_with_forms: set[str] = set()
    form_scripts = Counter()
    base_ids = {r["ID"] for r in languages if r["Tier"] in {"standard", "core", "taiwan", "mcpdict"}}
    for row in forms:
        assert ID_RE.match(row["ID"]), row["ID"]
        assert row["ID"] not in seen_ids, f"duplicate form ID {row['ID']}"
        seen_ids.add(row["ID"])
        assert row["Language_ID"] in lang_ids
        assert row["Parameter_ID"] in param_ids
        assert row["Form"], row["ID"]
        assert row["Segments"], row["ID"]
        assert row["Value"], row["ID"]
        assert row["Comment"] == ""
        assert row["Form_Script"] in {"", "繁", "簡", "通"}
        if row["ID"].startswith("c_") and row["Language_ID"] in base_ids:
            form_scripts[row["Form_Script"] or "(blank)"] += 1
        kind = "tongyong" if row["ID"].startswith("t_") else "char"
        counts[kind] += 1
        lang_with_forms.add(row["Language_ID"])

    assert counts["char"] == EXPECTED_BASE_FORMS + EXPECTED_SLICE_FORMS
    assert counts["tongyong"] == EXPECTED_TY_FORMS
    assert sum(counts.values()) == EXPECTED_FORMS
    assert len(lang_with_forms) == EXPECTED_LANGUAGES
    # 706,722 base character readings + 7,601 duplicated Meixian slice rows.
    assert form_scripts["簡"] == 14865
    assert form_scripts["繁"] == 15443
    assert form_scripts["通"] == 58791


def test_forms_no_lpa_and_dirty_flags(forms) -> None:
    dirty = 0
    multi = 0
    for row in forms:
        assert row["Value"] != "lpa"
        assert row["Form"] != "lpa"
        assert "lpa" not in row["Segments"].split()
        assert row["Segments"].strip() != ""
        dirty += int(row["Is_Dirty"])
        if row["ID"].startswith("c_"):
            multi += int(row["Is_Multisyllable"])
    assert dirty == 60  # 62 audited dirty rows minus 2 quarantined lpa rows
    assert multi == 3


def test_no_restricted_tongyong_or_machine_paths(languages, forms) -> None:
    assert not (WORDLIST / "cognates.csv").exists()
    assert not any(r["ID"].startswith("ty_") or r["Tier"] == "tongyong" for r in languages)
    assert not any(r["ID"].startswith("t_") or "tongyong" in r["Source"] for r in forms)
    for rel in [
        "cldf/build_manifest.json",
        "cldf/wordlist/Wordlist-metadata.json",
        "cldf/structure/StructureDataset-metadata.json",
    ]:
        text = (REPO / rel).read_text(encoding="utf-8")
        assert ("/" + "Users" + "/") not in text, f"machine path leak in {rel}"


# ---------------------------------------------------------------------------
# Gate 4: CLTS/BIPA
# ---------------------------------------------------------------------------


def test_gate4_clts_bipa_rate(forms) -> None:
    pyclts = pytest.importorskip("pyclts")
    from pyclts.models import Marker, UnknownSound

    assert CLTS_PATH.exists(), f"missing CLTS cache: {CLTS_PATH}"
    bipa = pyclts.CLTS(CLTS_PATH).bipa
    cache: dict[str, bool] = {}
    char_total = char_invalid = 0
    ty_total = ty_invalid = 0
    bad: Counter = Counter()
    for row in forms:
        is_ty = row["ID"].startswith("t_")
        if not is_ty:
            if not row["ID"].startswith("c_") or row["Is_Dirty"] == "1":
                continue
        for segment in row["Segments"].split():
            if is_ty:
                ty_total += 1
            else:
                char_total += 1
            if segment not in cache:
                sound = bipa[segment]
                cache[segment] = isinstance(sound, (Marker, UnknownSound))
            if cache[segment]:
                if is_ty:
                    ty_invalid += 1
                else:
                    char_invalid += 1
                bad[segment] += 1
    assert char_total > 2_000_000
    assert ty_total == 0
    rate = 1 - char_invalid / char_total
    assert rate >= 0.995, (
        f"character CLTS/BIPA valid rate {rate:.4%} < 99.5%; "
        f"bad={bad.most_common(20)}"
    )
    assert char_invalid == 0, f"character invalid segments: {bad.most_common(20)}"


# ---------------------------------------------------------------------------
# Gate 5: core phylogenetic matrix
# ---------------------------------------------------------------------------


def test_gate5_core_phylogenetic_matrix(forms, languages) -> None:
    by_id = {r["ID"]: r for r in languages}
    base_ids = {
        r["ID"]
        for r in languages
        if r["Tier"] in {"standard", "core", "taiwan", "mcpdict"}
    }
    assert len(base_ids) == 229
    char_sets: dict[str, set[str]] = defaultdict(set)
    for row in forms:
        if not row["ID"].startswith("c_"):
            continue
        if row["Language_ID"] not in base_ids:
            continue
        # Traditional-only phylogenetic view: simplified aliases would
        # double-count the same character in core/standard/Taiwan tables.
        if row["Form_Script"] == "簡":
            continue
        if row["Is_Dirty"] == "1":
            continue
        char_sets[row["Language_ID"]].add(row["Parameter_ID"])
    assert len(char_sets) == 229
    qualified = {k: v for k, v in char_sets.items() if len(v) >= 1000}
    assert len(qualified) >= 180, f"only {len(qualified)} base lects have >=1000 characters"
    union = set().union(*char_sets.values())
    assert len(union) >= 1000
    assert len(qualified) == 198  # exact Batch-1 result
    assert len(union) == 17364


# ---------------------------------------------------------------------------
# Gate 6: diachronic axes
# ---------------------------------------------------------------------------


def _axis_character_sets(forms, languages) -> dict[str, dict[str, set[str]]]:
    by_slug = {r["Original_Slug"]: r["ID"] for r in languages}
    axes = {
        "meixian_axis": ["mcp:1900梅惠", "mcp:1926綜合", "meixian-1995", "meixian-2020"],
        "xinan_east_prd_axis": [
            "mcp:1860新安",
            "shenzhen-baoan",
            "hongkong-newterritories",
            "huiyang-1987",
            "huiyang-danshui",
        ],
        "tingzhou_axis": ["mcp:1919汀州", "changting"],
    }
    result: dict[str, dict[str, set[str]]] = {}
    for name, members in axes.items():
        assert all(s in by_slug for s in members), (name, members)
        result[name] = {s: set() for s in members}
    id_to_slug = {v: k for k, v in by_slug.items()}
    for row in forms:
        if not row["ID"].startswith("c_"):
            continue
        slug = id_to_slug[row["Language_ID"]]
        for name, members in axes.items():
            if slug in members:
                result[name][slug].add(row["Parameter_ID"])
    return result


def test_gate6_diachronic_axes(forms, languages) -> None:
    axis_sets = _axis_character_sets(forms, languages)
    for name, members in axis_sets.items():
        overlap = set.intersection(*members.values())
        assert len(overlap) > 0, f"{name} has empty overlap"
        assert len(overlap) == AXIS_OVERLAP[name], (
            f"{name} overlap {len(overlap)} != expected {AXIS_OVERLAP[name]}"
        )
        # Also check that every member has a non-trivial character inventory.
        assert all(len(s) >= 500 for s in members.values()), name


def test_gate6_axis_members_present_in_languages(languages) -> None:
    slugs = {r["Original_Slug"] for r in languages}
    required = {
        "mcp:1900梅惠",
        "mcp:1926綜合",
        "meixian-1995",
        "meixian-2020",
        "mcp:1860新安",
        "shenzhen-baoan",
        "hongkong-newterritories",
        "huiyang-1987",
        "huiyang-danshui",
        "mcp:1919汀州",
        "changting",
    }
    assert required <= slugs


# ---------------------------------------------------------------------------
# Gate 7: copyright firewall
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "relative",
    [
        "cldf/wordlist/languages.csv",
        "cldf/wordlist/parameters.csv",
        "cldf/wordlist/forms.csv",
    ],
)
def test_gate7_copyright_firewall_raw_files(relative: str) -> None:
    path = REPO / relative
    text = path.read_text(encoding="utf-8")
    for pattern in FORBIDDEN_PATTERNS:
        assert pattern not in text, f"forbidden pattern {pattern!r} found in {relative}"


def test_gate7_copyright_firewall_structured(languages, parameters, forms, cognates) -> None:
    # Language names/references: no prose leaks, no # markers.
    for row in languages:
        for key in ("Name", "Name_Trad", "Subgroup", "Location", "Reference"):
            value = row[key]
            for pattern in FORBIDDEN_PATTERNS:
                assert pattern not in value, (row["ID"], key, pattern)
        if row["Tier"] == "tongyong":
            assert len(row["Name"]) <= 14

    # Parameter names: one character for char parameters; short Tongyong words.
    for row in parameters:
        for pattern in FORBIDDEN_PATTERNS:
            assert pattern not in row["Name"]
            assert pattern not in row["Headword_Alt"]
        if row["Parameter_Type"] == "char":
            assert len(row["Name"]) == 1
        else:
            assert len(row["Name"]) <= 14
            assert len(row["Headword_Alt"]) <= 14

    # Forms: no long Tongyong wordforms, no lpa placeholders.  The raw-file
    # scan above already covers every cell for forbidden substrings.
    for row in forms:
        if row["ID"].startswith("t_"):
            # 821 Tongyong cells are explicitly `ambiguous` (no Hanzi anchor
            # in the source); they legitimately carry an empty Wordform.
            assert len(row["Wordform"]) <= 14, row["ID"]
            if not row["Wordform"]:
                assert row["Source"] == "tongyong_2004"
        else:
            assert len(row["Wordform"]) == 1, row["ID"]
        assert row["Value"] != "lpa"
        assert row["Form"] != "lpa"
        assert "lpa" not in row["Segments"].split()
        assert row["Comment"] == ""

    # Cognates: controlled vocabulary only; no free-text comment column.
    for row in cognates:
        for key in ("Cognate_Method", "Form_Source"):
            for pattern in FORBIDDEN_PATTERNS:
                assert pattern not in row[key]


def test_gate7_structure_firewall(mock_structure_dir: Path) -> None:
    for name in ["languages.csv", "parameters.csv", "codes.csv", "values.csv"]:
        path = mock_structure_dir / "structure" / name
        text = path.read_text(encoding="utf-8")
        for pattern in FORBIDDEN_PATTERNS:
            assert pattern not in text, f"{pattern!r} in structure/{name}"


# ---------------------------------------------------------------------------
# Schema / foreign key / bibliography checks
# ---------------------------------------------------------------------------


def test_schema_ids_and_foreign_keys(languages, parameters, forms, cognates) -> None:
    lang_ids = {r["ID"] for r in languages}
    param_ids = {r["ID"] for r in parameters}

    form_ids: set[str] = set()
    used: set[str] = set()
    bad_language: list[str] = []
    bad_parameter: list[str] = []
    for row in forms:
        form_ids.add(row["ID"])
        used.add(row["Parameter_ID"])
        if row["Language_ID"] not in lang_ids:
            bad_language.append(row["ID"])
        if row["Parameter_ID"] not in param_ids:
            bad_parameter.append(row["ID"])

    assert len(lang_ids) == EXPECTED_LANGUAGES
    assert len(param_ids) == EXPECTED_CHAR_PARAMS + EXPECTED_CONCEPTS
    assert len(form_ids) == EXPECTED_FORMS
    assert not bad_language, bad_language[:5]
    assert not bad_parameter, bad_parameter[:5]
    assert all(ID_RE.match(x) for x in lang_ids | param_ids | form_ids)
    assert all(r["Form_ID"] in form_ids for r in cognates)

    # Every parameter is attested by at least one form (no dead inventory).
    assert param_ids == used


def test_bibliography_complete(forms, cognates) -> None:
    from pycldf.sources import Sources

    sources = Sources.from_file(str(WORDLIST / "sources.bib"))
    keys = set(sources.keys())
    assert len(keys) >= 10
    for required in [
        "mcpdict",
        "hongkong_hkilang",
        "moe_taiwan",
        "huang_1995",
        "zhang_2020",
        "basel_1860",
        "maciver_1900",
        "maciver_1926",
        "tingzhou_1919",
    ]:
        assert required in keys, required

    used = set()
    for row in forms:
        used.update(k for k in row["Source"].split(";") if k)
    for row in cognates:
        used.update(k for k in row["Source"].split(";") if k)
    assert used <= keys, f"undefined citekeys: {sorted(used - keys)}"


def test_metadata_contract() -> None:
    wl = load_json(WORDLIST_METADATA)
    assert wl["dc:conformsTo"].endswith("#Wordlist")
    urls = {t["url"] for t in wl["tables"]}
    assert {"languages.csv", "parameters.csv", "forms.csv"} <= urls
    assert "cognates.csv" not in urls

    fixture_meta = load_json(FIXTURE / "mc_feature_catalog.json")
    assert isinstance(fixture_meta, list) and len(fixture_meta) >= 8
    for feature in fixture_meta:
        assert {"id", "name", "domain", "description", "mc_condition",
                "target_slot", "min_sample_size", "codes"} <= set(feature)
        assert feature["codes"]
        for code in feature["codes"]:
            assert {"code_id", "label", "description"} <= set(code)


def test_manifest_hashes() -> None:
    manifest = load_json(REPO / "cldf" / "build_manifest.json")
    for module, base in [("wordlist", WORDLIST), ("structure", STRUCTURE)]:
        if module not in manifest["modules"]:
            continue
        for name, info in manifest["modules"][module]["files"].items():
            path = base / name
            h = hashlib.sha256(path.read_bytes()).hexdigest()
            assert h == info["sha256"], f"{module}/{name}"
            if "rows" in info and name.endswith(".csv"):
                n = sum(1 for _ in path.open("r", encoding="utf-8")) - 1
                assert n == info["rows"], f"{module}/{name}"


# ---------------------------------------------------------------------------
# StructureDataset fixture contract
# ---------------------------------------------------------------------------


def test_structure_fixture_schema(mock_structure_dir: Path) -> None:
    structure = mock_structure_dir / "structure"
    expected_headers = {
        "languages.csv": [
            "ID",
            "Name",
            "Name_Trad",
            "Glottocode",
            "ISO639P3code",
            "Latitude",
            "Longitude",
            "Tier",
            "Subgroup",
            "Location",
            "Is_Strict_Island",
            "Is_Dispersed",
            "Is_Historical",
            "Is_She",
            "Year",
            "Tones_JSON",
            "Source_License",
            "Reference",
            "Original_Slug",
        ],
        "parameters.csv": [
            "ID",
            "Name",
            "Description",
            "Domain",
            "MC_Condition",
            "Target_Slot",
            "Min_Sample_Size",
        ],
        "codes.csv": ["ID", "Parameter_ID", "Name", "Description"],
        "values.csv": [
            "ID",
            "Language_ID",
            "Parameter_ID",
            "Value",
            "Code_ID",
            "Comment",
            "Source",
            "Dominant_Reflex",
            "Support_Count",
            "Total_Count",
            "Dominant_Ratio",
            "Secondary_Reflex",
            "Secondary_Ratio",
            "Entropy_Bits",
        ],
    }
    for name, header in expected_headers.items():
        with (structure / name).open("r", encoding="utf-8", newline="") as fh:
            assert next(csv.reader(fh)) == header, name

    params = list(read_csv(structure / "parameters.csv"))
    codes = list(read_csv(structure / "codes.csv"))
    values = list(read_csv(structure / "values.csv"))
    languages = list(read_csv(structure / "languages.csv"))
    assert len(languages) == 6
    assert len(params) == 12
    assert len(codes) == 37
    assert len(values) == 72
    assert {r["Domain"] for r in params} == {"tone", "initial", "final", "coda", "isogloss"}

    code_ids = {r["ID"] for r in codes}
    values_by_param = defaultdict(set)
    for row in values:
        values_by_param[row["Parameter_ID"]].add(row["Code_ID"])
        if row["Code_ID"]:
            assert row["Code_ID"] in code_ids
        else:
            assert row["Value"] == ""
    assert len(values_by_param) == len(params)


def test_structure_fixture_missing_state_is_empty(mock_structure_dir: Path) -> None:
    rows = list(read_csv(mock_structure_dir / "structure" / "values.csv"))
    missing = [r for r in rows if r["Code_ID"] == ""]
    assert missing, "fixture should exercise the CLDF missing-value path"
    for row in missing:
        assert row["Value"] == ""
        assert row["Total_Count"] == "2"  # below min_sample_size


def test_structure_builder_deterministic(mock_structure_dir: Path, tmp_path: Path) -> None:
    import build_cldf

    out2 = tmp_path / "again"
    rc = build_cldf.main(
        [
            "--data-dir",
            str(DATA),
            "--mc-dir",
            str(FIXTURE),
            "--out-dir",
            str(out2),
            "--modules",
            "structure",
            "--quiet",
        ]
    )
    assert rc == 0
    for name in ["languages.csv", "parameters.csv", "codes.csv", "values.csv", "sources.bib"]:
        assert (mock_structure_dir / "structure" / name).read_bytes() == (
            out2 / "structure" / name
        ).read_bytes()


# ---------------------------------------------------------------------------
# MC enrichment (unit-level; full wordlist rebuild is covered by the real build)
# ---------------------------------------------------------------------------


def test_wordlist_mc_enrichment(parameters) -> None:
    """The shipped build used --mc-dir, so Part A carries W4 MC summaries."""
    mc_rows = [r for r in parameters if r["MC_Pos"]]
    assert len(mc_rows) == 14583
    one = next(r for r in parameters if r["ID"] == "CHAR_U4E00")
    assert one["MC_Pos"]
    assert one["MC_Initial"] == "影"
    assert one["MC_Voicing"] == "全清"
    assert one["MC_She"] == "臻"
    assert int(one["MC_Alignment_Count"]) > 0
    assert 0 <= float(one["MC_EM_Posterior_Mean"]) <= 1
    assert 0 <= float(one["MC_Strict_1to1_Rate"]) <= 1
    teach = next(r for r in parameters if r["Name"] == "教")
    teach_readings = json.loads(teach["MC_Readings"])
    assert teach_readings[0][0] == teach["MC_Pos"]
    assert {pos for pos, _ in teach_readings} == {"見開二肴平", "見開二肴去"}
    assert all(
        r["MC_Readings"]
        for r in parameters
        if r["Parameter_Type"] == "char" and r["MC_Pos"]
    )
    wei = next(r for r in parameters if r["Name"] == "為")
    wei_readings = json.loads(wei["MC_Readings"])
    assert wei["MC_Pos"] == "云合三B支平"
    assert wei["MC_Tone"] == "平"
    assert {pos for pos, _ in wei_readings} == {"云合三B支平", "云合三B支去"}
    assert all(fanqie for _pos, fanqie in wei_readings)
    # Concept rows never carry MC fields.
    assert all(not r["MC_Pos"] for r in parameters if r["Parameter_Type"] == "concept")
    assert all(
        not r["MC_Readings"] for r in parameters if r["Parameter_Type"] == "concept"
    )


def test_wordlist_form_mc_alignment(forms) -> None:
    """Each lect-form carries the Guangyun position aligned to that reading."""
    huiyang_teach: dict[str, str] = {}
    wei: dict[str, str] = {}
    for row in forms:
        if row["Language_ID"] != "huiyang":
            continue
        if row["Parameter_ID"] == "CHAR_U6559":
            huiyang_teach[row["Value"]] = row["MC_Pos"]
        elif row["Parameter_ID"] == "CHAR_U70BA":
            wei[row["Value"]] = row["MC_Pos"]
    assert huiyang_teach == {
        "kau5": "見開二肴去",
        "kau1": "見開二肴平",
    }
    assert wei == {
        "vui2": "云合三B支平",
        "vui5": "云合三B支去",
    }


def test_guangyun_readings_parser(tmp_path) -> None:
    import build_cldf

    path = tmp_path / "guangyun.csv"
    path.write_text(
        "\n".join(
            [
                "小韻號,小韻字號,韻目原貌,音韻地位,反切,直音,字頭,字頭說明,釋義,釋義參照",
                "688,1,肴,見開二肴平,古肴,,教,,, ",
                "2791,1,效,見開二肴去,古孝,,教,,, ",
                "1,2,庚,澄開二庚平,直庚,,䟫〈𣥺〉,,, ",
                "2,3,陽,昌開三陽上,昌兩,,䟫,,, ",
                "3,1,齊,匣合四齊平,戶圭,,｛𪈥｝,,, ",
            ]
        ),
        encoding="utf-8",
    )
    readings = build_cldf.load_guangyun_readings(path)
    assert readings["教"] == [("見開二肴平", "古肴"), ("見開二肴去", "古孝")]
    assert readings["䟫"] == [("澄開二庚平", "直庚"), ("昌開三陽上", "昌兩")]
    assert "𪈥" not in readings
    merged = build_cldf.merge_mc_readings(
        "見開二肴去",
        [("見開二肴平", "古肴"), ("見開二肴去", "古孝")],
    )
    assert merged == [["見開二肴去", "古孝"], ["見開二肴平", "古肴"]]
    extended = build_cldf.merge_mc_readings(
        "丙",
        [("甲", "a")],
        ("乙", "丙"),
        {"乙": "b", "丙": "c"},
    )
    assert extended == [["丙", "c"], ["甲", "a"], ["乙", "b"]]


def test_mc_parameter_summary_enrichment() -> None:
    import build_cldf

    summary = build_cldf.load_mc_parameter_summary(FIXTURE)
    assert set(summary) == {"一", "二", "三"}
    assert summary["一"]["mc_pos_count"] == 2
    assert summary["一"]["mc_pos"] in {"影一東平", "影四先入"}
    assert summary["二"]["mc_alignment_count"] == 2
    assert summary["三"]["mc_she"] == "咸"
    assert 0 <= summary["一"]["mc_em_posterior_mean"] <= 1
