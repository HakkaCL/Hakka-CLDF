#!/usr/bin/env python3
"""Deterministic CLDF 1.2 compiler for the Hakka-CLDF release.

The compiler emits two independent CLDF datasets:

* ``cldf/wordlist/`` -- a Wordlist dataset with 229 base Hakka/She lects, two
  Meixian diachronic slices, and the 13 ``客家話通用詞典`` comparison points,
  plus character readings and the Tongyong cognate assignments.
* ``cldf/structure/`` -- a StructureDataset with the W4 Middle-Chinese
  innovation matrix.  It is only compiled when ``--mc-dir`` points at real W4
  outputs (or at the contract-compliant fixture under ``fixtures/mock_mc``).

Design rules (see ``specs/cldf_contract.yaml`` and ``docs/PROVENANCE.md``):

* Every CLDF ``ID`` is pure ASCII and matches ``^[a-zA-Z0-9_-]+$``.
* Characters use ``CHAR_U<HEX>`` parameter IDs (bijective with Unicode).
* Tongyong concepts use ``TY0001`` ... ``TY1347``.
* MCPDict lects use ``mcp_001`` ... ``mcp_212``; Tongyong lects use
  ``ty_<slug>``.  The original, non-ASCII slug is preserved in
  ``Original_Slug``.
* No dictionary gloss prose, example sentences, or etymological citations are
  ever copied.  The only free-text column is ``Reference``, which is limited
  to bibliographic citations and is scrubbed of ``#`` markers.

Usage
-----
    python build_cldf.py --data-dir ../data --out-dir cldf
    python build_cldf.py --data-dir ../data --mc-dir ../data/mc --out-dir cldf
    python build_cldf.py --data-dir ../data --mc-dir fixtures/mock_mc \
        --out-dir /tmp/mock_cldf --modules structure

The build is deterministic: rerunning on the same inputs produces byte-identical
CSV/JSON/BibTeX files.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import logging
import re
import sqlite3
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Iterator, Sequence

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DATASET_ID = "hakka-cldf"
DATASET_VERSION = "0.1.3"
DATASET_TITLE = (
    "Hakka-CLDF: Cross-Linguistic Phonological and Historical "
    "Dataset of 229 Hakka and She Varieties (1860-2024)"
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = REPO_ROOT / "data"
DEFAULT_DB = REPO_ROOT.parent / "hakka" / "python" / "src" / "pyhakka" / "data" / "hakka.sqlite3"
DEFAULT_OUT_DIR = REPO_ROOT / "cldf"
DEFAULT_MC_SCHEMA = REPO_ROOT / "specs" / "mc_innovation_schema.yaml"
DEFAULT_GUANGYUN = (
    REPO_ROOT.parent / "sinitic-lexicon-skills" / "shared" / "cache" / "廣韻.csv"
)

ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")
ID_DATATYPE = {"base": "string", "format": "[a-zA-Z0-9_\\-]+"}

# Strict copyright firewall.  The first four are dictionary/etymology prose
# markers; the last four are definition/gloss fragments observed in the
# upstream MCPDict notes (which we never copy).
FORBIDDEN_PATTERNS: tuple[str, ...] = (
    "～",
    "《广韵》",
    "《玉篇》",
    "《说文》",
    "#",
    "指鸡",
    "少说",
    "指物",
    "指人",
)

# Contract-counted flags.  Tongyong comparison points are deliberately *not*
# counted in the 229-lect sampling frame.
STRICT_ISLAND_SUBGROUP = "客家話－方言島"
SHE_SUBGROUP = "客家話－畲話"

# Tongyong metadata that has no exact parent in the current sqlite snapshot.
# The four fallbacks are linguistically standard subgroup assignments; they are
# documented in PROVENANCE.md.
TONGYONG_SUBGROUP_FALLBACK = {
    "ty:qujiang-maba": "客家話－粵北片",
    "ty:lianshan-xiaosanjiang": "客家話－粵北片",
    "ty:wuping-pingshe": "客家話－汀州片",
    "ty:shangyou": "客家話－雩信片",
}

MCP_HISTORICAL_SOURCES = {
    "mcp:1860新安": "basel_1860",
    "mcp:1900梅惠": "maciver_1900",
    "mcp:1919汀州": "tingzhou_1919",
    "mcp:1926綜合": "maciver_1926",
}

# Sources used by the data and by the language-level bibliography.  Every key
# that can appear in a ``Source`` cell is defined here (and therefore in
# sources.bib).
SOURCE_KEYS: tuple[str, ...] = (
    "baoan_2004",
    "basel_1860",
    "changting_2023",
    "dabu_2012",
    "hakka_char_tables",
    "hakka_word_tables",
    "hongkong_hkilang",
    "huang_1995",
    "huidong_1994",
    "huiyang_county_2003",
    "huiyang_standard",
    "maciver_1900",
    "maciver_1926",
    "mcpdict",
    "moe_taiwan",
    "shenzhen_baoan_web",
    "tingzhou_1919",
    "tongyong_2004",
    "wuhua_2010",
    "xingning_2017",
    "zhang_2020",
    "zhou_1987",
)

# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_cell(value: Any) -> str:
    """Serialize a cell, removing record separators but preserving content."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    s = str(value)
    # CSVW cannot round-trip embedded CR/LF or tabs in a single cell.
    return s.replace("\r", " ").replace("\n", " ").replace("\t", " ").strip()


def check_firewall_value(value: Any, where: str) -> str:
    """Return a clean string, raising if a forbidden copyright pattern appears.

    The test suite independently scans every emitted cell; this build-time check
    makes a leak impossible without failing the build.
    """
    s = clean_cell(value)
    for pattern in FORBIDDEN_PATTERNS:
        if pattern in s:
            raise ValueError(f"copyright firewall violation in {where}: {pattern!r} in {s[:120]!r}")
    return s


def scrub_forbidden(value: Any) -> str:
    """Remove firewall markers from analytical (StructureDataset) text.

    Wordlist names/forms use the strict :func:`check_firewall_value` path and
    fail the build on a leak.  W4 feature descriptions are analytical prose;
    scrubbing a stray ``#`` there is safer than rejecting an otherwise valid
    matrix.
    """
    s = clean_cell(value)
    for pattern in FORBIDDEN_PATTERNS:
        s = s.replace(pattern, "")
    return re.sub(r"\s+", " ", s).strip()


def sanitize_reference(value: str | None, fallback: str) -> str:
    """Keep bibliographic citations, but scrub prose/example markers.

    Upstream MCPDict references use ``#...platform...#`` markers.  The marker
    itself is metadata, not a definition; removing ``#`` keeps the citation
    while satisfying the firewall's no-``#`` guarantee.
    """
    s = clean_cell(value)
    s = s.replace("#", "")
    for pattern in FORBIDDEN_PATTERNS:
        if pattern == "#":
            continue
        s = s.replace(pattern, "")
    s = re.sub(r"\s+", " ", s).strip(" ;；,，")
    return s or fallback


def normalize_subgroup(value: str | None) -> str:
    """Normalize the four known simplified 粤 subgroup strings to 粵."""
    s = clean_cell(value)
    return s.replace("粤", "粵")


def is_she(subgroup: str) -> bool:
    return normalize_subgroup(subgroup) == SHE_SUBGROUP


def is_strict_island(subgroup: str) -> bool:
    return normalize_subgroup(subgroup) == STRICT_ISLAND_SUBGROUP


def license_value(raw: str | None) -> str:
    """Collapse composite licences to one of the three contract strata.

    ``MIT / CC BY 4.0`` is a dual-licensed core row; we retain the more
    restrictive attribution requirement (CC BY 4.0) in the machine-readable
    column and document the dual licence in PROVENANCE.md.
    """
    s = clean_cell(raw)
    if s == "MIT / CC BY 4.0":
        return "CC BY 4.0"
    if s in {"MIT", "CC BY 4.0", "CC BY-ND 3.0 TW"}:
        return s
    if "ND" in s:
        return "CC BY-ND 3.0 TW"
    if "MIT" in s and "CC" not in s:
        return "MIT"
    if "CC" in s:
        return "CC BY 4.0"
    return "CC BY 4.0"


def char_parameter_id(char: str) -> str:
    """Bijective ASCII parameter ID for one Unicode character."""
    if len(char) != 1:
        raise ValueError(f"expected one character, got {char!r}")
    return f"CHAR_U{ord(char):04X}"


def is_pua(char: str) -> bool:
    return len(char) == 1 and 0xE000 <= ord(char) <= 0xF8FF


def is_placeholder(char: str) -> bool:
    return char == "□"


def year_for(slug: str, tier: str) -> int:
    m = re.match(r"mcp:(\d{4})", slug)
    if m:
        return int(m.group(1))
    if slug == "meixian-1995":
        return 1995
    if slug == "meixian-2020":
        return 2020
    if slug == "huiyang-1987":
        return 1987
    if tier == "tongyong":
        return 2004
    # Modern synchronic lects: the frozen Batch-1 compilation year.
    return 2024


def fmt_coord(value: Any, digits: int = 6) -> str:
    if value is None or value == "":
        return ""
    f = float(value)
    text = f"{f:.{digits}f}".rstrip("0").rstrip(".")
    return text if text not in {"", "-0"} else "0"


def deterministic_json(obj: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def write_csv(path: Path, header: Sequence[str], rows: Iterable[Sequence[Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, delimiter=",", lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(header)
        for row in rows:
            writer.writerow([clean_cell(v) for v in row])
            n += 1
    return n


def read_tsv(path: Path, *, gzipped: bool | None = None) -> Iterator[dict[str, str]]:
    if gzipped is None:
        gzipped = path.suffix == ".gz"
    opener = gzip.open if gzipped else open
    with opener(path, "rt", encoding="utf-8-sig", newline="") as fh:  # type: ignore[operator]
        reader = csv.DictReader(fh, delimiter="\t")
        for row in reader:
            yield dict(row)


# ---------------------------------------------------------------------------
# CLDF metadata builders
# ---------------------------------------------------------------------------

CLDF = "http://cldf.clld.org/v1.0/terms.rdf#"


def column(
    name: str,
    *,
    property_name: str | None = None,
    required: bool = False,
    datatype: Any | None = None,
    separator: str | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    col: dict[str, Any] = {"name": name}
    if property_name:
        col["propertyUrl"] = CLDF + property_name
    if required:
        col["required"] = True
    if datatype is not None:
        col["datatype"] = datatype
    if separator is not None:
        col["separator"] = separator
        col["dc:extent"] = "multivalued"
    if description:
        col["dc:description"] = description
    return col


def metadata_shell(
    conforms_to: str,
    title: str,
    identifier: str,
    description: str,
    tables: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "@context": ["http://www.w3.org/ns/csvw", {"@language": "en"}],
        "dc:conformsTo": CLDF + conforms_to,
        "dc:title": title,
        "dc:identifier": identifier,
        "dc:description": description,
        "dc:license": "https://creativecommons.org/licenses/by/4.0/",
        "dialect": {"delimiter": ",", "header": True, "commentPrefix": None},
        "tables": tables,
    }


def table(url: str, conforms_to: str, columns: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "url": url,
        "dc:conformsTo": CLDF + conforms_to,
        "tableSchema": {"columns": columns, "primaryKey": ["ID"]},
    }


LANGUAGE_COLUMNS = [
    column("ID", property_name="id", required=True, datatype=ID_DATATYPE),
    column("Name", property_name="name", required=True, datatype="string"),
    column("Name_Trad", datatype="string"),
    column("Glottocode", property_name="glottocode", datatype="string"),
    column("ISO639P3code", property_name="iso639P3code", datatype="string"),
    column("Latitude", property_name="latitude", datatype={"base": "decimal"}),
    column("Longitude", property_name="longitude", datatype={"base": "decimal"}),
    column("Tier", datatype="string"),
    column("Subgroup", datatype="string"),
    column("Location", datatype="string"),
    column("Is_Strict_Island", datatype="integer"),
    column("Is_Dispersed", datatype="integer"),
    column("Is_Historical", datatype="integer"),
    column("Is_She", datatype="integer"),
    column("Year", datatype="integer"),
    column("Tones_JSON", datatype="string"),
    column("Source_License", datatype="string"),
    column("Reference", datatype="string"),
    column("Original_Slug", datatype="string"),
]

LANGUAGE_HEADER = [c["name"] for c in LANGUAGE_COLUMNS]


def wordlist_metadata(*, include_cognates: bool = False) -> dict[str, Any]:
    parameter_columns = [
        column("ID", property_name="id", required=True, datatype=ID_DATATYPE),
        column("Name", property_name="name", required=True, datatype="string"),
        column("Parameter_Type", datatype="string"),
        column("Core_Dialect_Count", datatype="integer"),
        # W4 Middle Chinese summary (blank when --mc-dir is not supplied).
        column("MC_Pos", datatype="string"),
        column("MC_Pos_Count", datatype="integer"),
        column(
            "MC_Readings",
            datatype="string",
            description=(
                "JSON array of [音韻地位, 反切] pairs; the character's 廣韻 rows "
                "plus positions evidenced by aligned variant readings, with the "
                "primary position first when MC_Pos is present."
            ),
        ),
        column("MC_Initial", datatype="string"),
        column("MC_Voicing", datatype="string"),
        column("MC_She", datatype="string"),
        column("MC_Division", datatype="string"),
        column("MC_Kaihe", datatype="string"),
        column("MC_Tone", datatype="string"),
        column("MC_Alignment_Count", datatype="integer"),
        column("MC_EM_Posterior_Mean", datatype="decimal"),
        column("MC_Strict_1to1_Rate", datatype="decimal"),
        column("MC_Via_Variant_Rate", datatype="decimal"),
        # Tongyong concept metadata.
        column("POS", datatype="string"),
        column("Headword_Alt", datatype="string"),
        column("Num_Cognate_Sets", datatype="integer"),
    ]
    form_columns = [
        column("ID", property_name="id", required=True, datatype=ID_DATATYPE),
        column("Language_ID", property_name="languageReference", required=True, datatype="string"),
        column("Parameter_ID", property_name="parameterReference", required=True, datatype="string"),
        column("Value", property_name="value", datatype="string"),
        column("Form", property_name="form", required=True, datatype="string"),
        column("Segments", property_name="segments", datatype="string", separator=" "),
        column("Comment", property_name="comment", datatype="string"),
        column("Source", property_name="source", datatype={"base": "string"}, separator=";"),
        column("Broad_Segments", datatype="string", separator=" "),
        column("Onset", datatype="string"),
        column("Medial", datatype="string"),
        column("Nucleus", datatype="string"),
        column("Coda", datatype="string"),
        column("Tone_Class", datatype="string"),
        column("Tone_Contour", datatype="string"),
        column("Reading_Mark", datatype="string"),
        column("Wordform", datatype="string"),
        column("Form_Script", datatype="string"),
        column("Loan_Char", datatype="string"),
        column("Unattested_Char", datatype="string"),
        column("Is_Dirty", datatype="integer"),
        column("Is_Multisyllable", datatype="integer"),
        column("Provenance_License", datatype="string"),
        column(
            "MC_Pos",
            datatype="string",
            description="Guangyun position aligned to this Hakka form.",
        ),
        column("MC_EM_Posterior", datatype="decimal"),
    ]
    cognate_columns = [
        column("ID", property_name="id", required=True, datatype=ID_DATATYPE),
        column("Form_ID", property_name="formReference", required=True, datatype="string"),
        column("Cognateset_ID", property_name="cognatesetReference", required=True, datatype="string"),
        column("Cognate_Method", datatype="string"),
        column("Form_Source", datatype="string"),
        column("Source", property_name="source", datatype={"base": "string"}, separator=";"),
    ]
    tables = [
        table("languages.csv", "LanguageTable", LANGUAGE_COLUMNS),
        table("parameters.csv", "ParameterTable", parameter_columns),
        table("forms.csv", "FormTable", form_columns),
    ]
    if include_cognates:
        tables.append(table("cognates.csv", "CognateTable", cognate_columns))
    desc = (
        "Character readings and lexical cognates for 229 Hakka/She lects, "
        "two Meixian diachronic slices, and optional comparative wordlists. "
        "Only factual pronunciation and cognate assignments are included; "
        "dictionary definitions and examples are excluded."
        if include_cognates
        else (
            "CLTS/BIPA-normalized character readings and Middle Chinese "
            "alignments across 229 open-source Hakka and She varieties "
            "(plus two Meixian diachronic slices, 1860-2024). Only objective "
            "phonological facts are included."
        )
    )
    return metadata_shell(
        "Wordlist",
        DATASET_TITLE,
        f"{DATASET_ID}-wordlist",
        desc,
        tables,
    )


def structure_metadata() -> dict[str, Any]:
    parameter_columns = [
        column("ID", property_name="id", required=True, datatype=ID_DATATYPE),
        column("Name", property_name="name", required=True, datatype="string"),
        column("Description", property_name="description", datatype="string"),
        column("Domain", datatype="string"),
        column("MC_Condition", datatype="string"),
        column("Target_Slot", datatype="string"),
        column("Min_Sample_Size", datatype="integer"),
    ]
    code_columns = [
        column("ID", property_name="id", required=True, datatype=ID_DATATYPE),
        column("Parameter_ID", property_name="parameterReference", required=True, datatype="string"),
        column("Name", property_name="name", required=True, datatype="string"),
        column("Description", property_name="description", datatype="string"),
    ]
    value_columns = [
        column("ID", property_name="id", required=True, datatype=ID_DATATYPE),
        column("Language_ID", property_name="languageReference", required=True, datatype="string"),
        column("Parameter_ID", property_name="parameterReference", required=True, datatype="string"),
        column("Value", property_name="value", datatype="string"),
        column("Code_ID", property_name="codeReference", datatype="string"),
        column("Comment", property_name="comment", datatype="string"),
        column("Source", property_name="source", datatype={"base": "string"}, separator=";"),
        column("Dominant_Reflex", datatype="string"),
        column("Support_Count", datatype="integer"),
        column("Total_Count", datatype="integer"),
        column("Dominant_Ratio", datatype="decimal"),
        column("Secondary_Reflex", datatype="string"),
        column("Secondary_Ratio", datatype="decimal"),
        column("Entropy_Bits", datatype="decimal"),
    ]
    return metadata_shell(
        "StructureDataset",
        "Hakka-CLDF StructureDataset: Middle Chinese Innovation Matrix",
        f"{DATASET_ID}-structure",
        (
            "Discrete Middle Chinese to Modern Hakka phonological innovation "
            "features for the 231-lect universe, with dominant-reflex support "
            "counts and Shannon entropy diagnostics."
        ),
        [
            table("languages.csv", "LanguageTable", LANGUAGE_COLUMNS),
            table("parameters.csv", "ParameterTable", parameter_columns),
            table("codes.csv", "CodeTable", code_columns),
            table("values.csv", "ValueTable", value_columns),
        ],
    )


# ---------------------------------------------------------------------------
# Language inventory
# ---------------------------------------------------------------------------


@dataclass
class Language:
    id: str
    slug: str
    original_slug: str
    name: str
    name_trad: str
    tier: str
    subgroup: str
    location: str
    lat: float | None
    lon: float | None
    is_strict_island: int
    is_dispersed: int
    is_historical: int
    is_she: int
    year: int
    tones_json: str
    source_license: str
    reference: str
    parent_slug: str | None = None
    source_contains: str | None = None

    def row(self) -> list[Any]:
        return [
            self.id,
            self.name,
            self.name_trad,
            "shee1238" if self.is_she else "hakk1236",
            "shx" if self.is_she else "hak",
            fmt_coord(self.lat),
            fmt_coord(self.lon),
            self.tier,
            self.subgroup,
            self.location,
            self.is_strict_island,
            self.is_dispersed,
            self.is_historical,
            self.is_she,
            self.year,
            self.tones_json,
            self.source_license,
            self.reference,
            self.original_slug,
        ]


def load_dialects(db_path: Path) -> list[sqlite3.Row]:
    con = sqlite3.connect(str(db_path))
    con.row_factory = sqlite3.Row
    try:
        return list(con.execute("SELECT * FROM dialects ORDER BY id"))
    finally:
        con.close()


def build_languages(db_path: Path, tongyong_schema: Path | None = None) -> tuple[list[Language], dict[str, Language]]:
    rows = load_dialects(db_path)
    languages: list[Language] = []
    by_slug: dict[str, Language] = {}

    # MCP lects are numbered in deterministic Unicode order of their original
    # slugs (mcp_001 .. mcp_212); the mapping is reproducible on every build.
    mcp_slugs = sorted([r["slug"] for r in rows if r["slug"].startswith("mcp:")])
    mcp_ids = {slug: f"mcp_{i:03d}" for i, slug in enumerate(mcp_slugs, start=1)}

    for r in rows:
        slug = r["slug"]
        if slug.startswith("mcp:"):
            lang_id = mcp_ids[slug]
        else:
            lang_id = slug.replace(":", "_")
        if not ID_PATTERN.match(lang_id):
            raise ValueError(f"non-ASCII/invalid language ID: {lang_id!r}")
        subgroup = normalize_subgroup(r["subgroup"])
        lang = Language(
            id=lang_id,
            slug=slug,
            original_slug=slug,
            name=r["name_trad"],
            name_trad=r["name_trad"],
            tier=r["tier"],
            subgroup=subgroup,
            location=clean_cell(r["location"]),
            lat=r["lat"],
            lon=r["lon"],
            is_strict_island=1 if is_strict_island(subgroup) else 0,
            is_dispersed=int(bool(r["is_island"])),
            is_historical=int(bool(r["is_historical"])),
            is_she=1 if is_she(subgroup) else 0,
            year=year_for(slug, r["tier"]),
            tones_json=clean_cell(r["tones_json"]) or "{}",
            source_license=license_value(r["source_license"]),
            reference=sanitize_reference(
                r["reference"],
                "MCPDict" if slug.startswith("mcp:") else "HakkaCL",
            ),
        )
        languages.append(lang)
        by_slug[slug] = lang

    # The two Meixian diachronic slices (contract, section 1).
    parent = by_slug["meixian"]
    for slice_id, source_contains, year, reference in [
        ("meixian-1995", "梅縣詞典", 1995, "黃雪貞《梅縣方言詞典》（江蘇教育出版社，1995）"),
        ("meixian-2020", "標準音詞典", 2020, "張維耿《客家方言標準音詞典》（廣東人民出版社，2020）"),
    ]:
        lang = Language(
            id=slice_id,
            slug=slice_id,
            original_slug=slice_id,
            name=f"梅縣（{year}）",
            name_trad=f"梅縣（{year}）",
            tier="diachronic",
            subgroup=parent.subgroup,
            location=parent.location,
            lat=parent.lat,
            lon=parent.lon,
            is_strict_island=0,
            is_dispersed=0,
            is_historical=0,
            is_she=0,
            year=year,
            tones_json=parent.tones_json,
            source_license="CC BY 4.0",
            reference=reference,
            parent_slug="meixian",
            source_contains=source_contains,
        )
        languages.append(lang)
        by_slug[slice_id] = lang

    # The 13 Tongyong comparison points.  If the schema file is unavailable we
    # still emit the 231-lect wordlist; the Tongyong block is optional only in
    # the sense that its metadata file is part of the frozen Batch-1 inputs.
    if tongyong_schema and tongyong_schema.exists():
        import yaml  # local import: optional dependency for this block only

        spec = yaml.safe_load(tongyong_schema.read_text(encoding="utf-8"))
        for d in spec["dialects"]:
            slug = d["slug"]
            lang_id = slug.replace(":", "_")
            linked_slug = d.get("linked_hakka_slug") or ""
            linked = by_slug.get(linked_slug)
            subgroup = (
                linked.subgroup
                if linked is not None
                else TONGYONG_SUBGROUP_FALLBACK.get(slug, "客家話－未分類")
            )
            tones_json = linked.tones_json if linked is not None else "{}"
            lang = Language(
                id=lang_id,
                slug=slug,
                original_slug=slug,
                name=d["name_trad"],
                name_trad=d["name_trad"],
                tier="tongyong",
                subgroup=normalize_subgroup(subgroup),
                location=(
                    d["province"] + "/" + d["name_trad"][len(d["province"]):]
                    if d["name_trad"].startswith(d["province"])
                    else d["name_trad"]
                ),
                lat=float(d["lat"]),
                lon=float(d["lon"]),
                is_strict_island=0,
                is_dispersed=0,
                is_historical=0,
                is_she=0,
                year=2004,
                tones_json=tones_json,
                source_license="CC BY 4.0",
                reference="羅美珍、林立芳、饒長溶主編《客家話通用詞典》（廣州：中山大學出版社，2004）",
            )
            languages.append(lang)
            by_slug[slug] = lang

    return languages, by_slug


# ---------------------------------------------------------------------------
# Source bibliography
# ---------------------------------------------------------------------------

BIB_ENTRIES: dict[str, str] = {
    "mcpdict": r"""
@misc{mcpdict,
  title = {{MCPDict}: A Database of Chinese Dialects},
  author = {{MCPDict Project}},
  year = {2024},
  url = {https://github.com/mcpdict/mcpdict},
  note = {MIT License; factual character-pronunciation pairs only}
}
""",
    "hongkong_hkilang": r"""
@misc{hongkong_hkilang,
  title = {{HKILANG} {TTS} Pronunciation Dictionary},
  author = {{Hong Kong Native Language Conservation Association}},
  year = {2024},
  url = {https://github.com/hkilang/TTS},
  note = {MIT License; factual pronunciation data only}
}
""",
    "moe_taiwan": r"""
@misc{moe_taiwan,
  title = {臺灣客語辭典},
  author = {{臺灣教育部}},
  year = {2024},
  url = {https://hakkadict.moe.edu.tw/},
  note = {CC BY-ND 3.0 TW; factual character and word pronunciation pairs only}
}
""",
    "huang_1995": r"""
@book{huang_1995,
  author = {黃雪貞},
  title = {梅縣方言詞典},
  publisher = {江蘇教育出版社},
  address = {南京},
  year = {1995}
}
""",
    "zhang_2020": r"""
@book{zhang_2020,
  author = {張維耿},
  title = {客家方言標準音詞典},
  publisher = {廣東人民出版社},
  address = {廣州},
  year = {2020}
}
""",
    "tongyong_2004": r"""
@book{tongyong_2004,
  editor = {羅美珍 and 林立芳 and 饒長溶},
  title = {客家話通用詞典},
  publisher = {中山大學出版社},
  address = {廣州},
  year = {2004}
}
""",
    "basel_1860": r"""
@book{basel_1860,
  author = {{Basel Mission}},
  title = {馬太傳福音書客家俗話},
  publisher = {Basel Mission Press},
  address = {Basel},
  year = {1860}
}
""",
    "maciver_1900": r"""
@book{maciver_1900,
  author = {MacIver, Donald},
  title = {A Hakka Dictionary},
  publisher = {Basel Mission Press},
  address = {Hong Kong},
  year = {1900}
}
""",
    "maciver_1926": r"""
@book{maciver_1926,
  author = {MacIver, Donald},
  title = {A Hakka Dictionary},
  edition = {2},
  publisher = {Basel Mission Press},
  address = {Hong Kong},
  year = {1926}
}
""",
    "tingzhou_1919": r"""
@book{tingzhou_1919,
  author = {{Tingzhou Mission}},
  title = {汀州客家話字音表},
  publisher = {Basel Mission Press},
  address = {Tingzhou},
  year = {1919}
}
""",
    "huiyang_standard": r"""
@misc{huiyang_standard,
  title = {HakkaCL Standard Huiyang Pronunciation Table},
  author = {{HakkaCL Project}},
  year = {2024},
  note = {CC BY 4.0; standard six-tone Huiyang variety}
}
""",
    "hakka_char_tables": r"""
@misc{hakka_char_tables,
  title = {Hakka Character Tables},
  author = {{HakkaCL Project}},
  year = {2024},
  note = {CC BY 4.0; curated character-pronunciation tables}
}
""",
    "hakka_word_tables": r"""
@misc{hakka_word_tables,
  title = {Hakka Word Tables},
  author = {{HakkaCL Project}},
  year = {2024},
  note = {CC BY 4.0; curated word-pronunciation tables}
}
""",
    "zhou_1987": r"""
@article{zhou_1987,
  author = {周日健},
  title = {廣東省惠陽客家話音系},
  journal = {方言},
  year = {1987},
  number = {3}
}
""",
    "baoan_2004": r"""
@misc{baoan_2004,
  title = {客家話大辭典（寶安腔）},
  author = {{寶安腔詞典編纂組}},
  year = {2004},
  url = {https://hakkadictionary.com},
  note = {Factual pronunciation data only}
}
""",
    "changting_2023": r"""
@book{changting_2023,
  author = {周存},
  title = {長汀話詞典},
  publisher = {世界圖書出版廣東有限公司},
  address = {廣州},
  year = {2023}
}
""",
    "xingning_2017": r"""
@book{xingning_2017,
  author = {饒秉才},
  title = {興寧客家話詞典},
  publisher = {廣東人民出版社},
  address = {廣州},
  year = {2017}
}
""",
    "wuhua_2010": r"""
@book{wuhua_2010,
  author = {朱炳玉},
  title = {五華客家話研究},
  publisher = {華南理工大學出版社},
  address = {廣州},
  year = {2010}
}
""",
    "dabu_2012": r"""
@book{dabu_2012,
  author = {何耿鏞},
  title = {客家方言詞典},
  publisher = {新加坡文藝協會},
  address = {Singapore},
  year = {2012}
}
""",
    "huiyang_county_2003": r"""
@book{huiyang_county_2003,
  title = {惠陽縣志 第三十七篇 方言},
  publisher = {廣東人民出版社},
  address = {廣州},
  year = {2003}
}
""",
    "huidong_1994": r"""
@article{huidong_1994,
  author = {周日健},
  title = {廣東省惠東客家方言的語綴},
  journal = {方言},
  year = {1994}
}
""",
    "shenzhen_baoan_web": r"""
@misc{shenzhen_baoan_web,
  title = {客家話大辭典（寶安腔）網絡版},
  author = {{寶安腔詞典編纂組}},
  year = {2024},
  url = {https://hakkadictionary.com},
  note = {Factual pronunciation data only}
}
""",
}


def write_sources_bib(path: Path, *, include_tongyong: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    chunks = []
    for key in sorted(BIB_ENTRIES):
        if key == "tongyong_2004" and not include_tongyong:
            continue
        chunks.append(BIB_ENTRIES[key].strip())
    path.write_text("\n\n".join(chunks) + "\n", encoding="utf-8")


def source_keys_for(lang: Language, normalized_source: str) -> str:
    """Map one row's upstream source label to controlled BibTeX keys."""
    keys: list[str] = []
    slug = lang.original_slug
    src = normalized_source or ""

    if lang.tier == "tongyong":
        keys.append("tongyong_2004")
    elif lang.tier == "diachronic":
        keys.append("huang_1995" if "1995" in lang.id else "zhang_2020")
    elif slug in MCP_HISTORICAL_SOURCES:
        keys.append(MCP_HISTORICAL_SOURCES[slug])
    elif lang.tier == "taiwan":
        keys.append("moe_taiwan")
    elif lang.tier == "standard":
        keys.append("huiyang_standard")
    elif slug.startswith("mcp:"):
        keys.append("mcpdict")
    else:
        keys.append("hakka_char_tables")

    # Per-row refinements.  These are factual source labels, never glosses.
    if "梅縣詞典" in src:
        keys.append("huang_1995")
    if "標準音詞典" in src:
        keys.append("zhang_2020")
    if "HKILANG" in src:
        keys.append("hongkong_hkilang")
    if "寶安腔辭典" in src:
        keys.append("baoan_2004")
    if "周日健1987" in src:
        keys.append("zhou_1987")
    if "臺灣客語辭典" in src:
        keys.append("moe_taiwan")

    # Deduplicate, preserving deterministic first-occurrence order.
    seen: set[str] = set()
    ordered = []
    for k in keys:
        if k not in seen:
            seen.add(k)
            ordered.append(k)
    for k in ordered:
        if k not in SOURCE_KEYS:
            raise ValueError(f"source key {k!r} not defined in sources.bib")
    return ";".join(ordered)


# ---------------------------------------------------------------------------
# BIPA tokenization for Tongyong syllable strings
# ---------------------------------------------------------------------------

BIPA_KEYSET: set[str] | None = None
BIPA_MAXLEN = 0


def _init_bipa_keyset() -> tuple[set[str], int]:
    global BIPA_KEYSET, BIPA_MAXLEN
    if BIPA_KEYSET is not None:
        return BIPA_KEYSET, BIPA_MAXLEN
    from pyclts import CLTS
    from pyclts.models import Marker

    clts_path = REPO_ROOT / ".cache" / "clts"
    if not clts_path.exists():
        BIPA_KEYSET, BIPA_MAXLEN = set(), 1
        return BIPA_KEYSET, BIPA_MAXLEN
    bipa = CLTS(clts_path).bipa
    keys = {
        k
        for k in bipa.sounds
        if k and not isinstance(bipa.sounds[k], Marker) and not unicodedata.combining(k[0])
    }
    BIPA_KEYSET = keys
    BIPA_MAXLEN = max((len(k) for k in keys), default=1)
    return BIPA_KEYSET, BIPA_MAXLEN


def segment_bipa_syllable(syllable: str) -> list[str]:
    """Greedy longest-match BIPA segmentation of one syllable."""
    keys, maxlen = _init_bipa_keyset()
    s = unicodedata.normalize("NFD", syllable)
    out: list[str] = []
    i = 0
    while i < len(s):
        for size in range(min(maxlen, len(s) - i), 0, -1):
            candidate = s[i : i + size]
            if candidate in keys:
                out.append(candidate)
                i += size
                break
        else:
            # Keep an explicit unknown symbol rather than silently dropping it;
            # the test suite will surface it as an invalid segment.
            out.append(s[i])
            i += 1
    return out


def segment_bipa_cell(cell: str, *, syllables: bool) -> list[str]:
    """Convert a CLTS cell to a flat list of BIPA segments.

    Character rows already contain space-separated segments.  Tongyong rows
    contain space-separated *syllables* (e.g. ``pa ʃɿ fu``), so each syllable is
    tokenized with the longest-match BIPA lexer.
    """
    cell = clean_cell(cell)
    if not cell:
        return []
    if syllables:
        out: list[str] = []
        for syllable in cell.split():
            out.extend(segment_bipa_syllable(syllable))
        return out
    return cell.split()


# ---------------------------------------------------------------------------
# Wordlist builder
# ---------------------------------------------------------------------------


@dataclass
class BuildStats:
    languages_total: int = 0
    languages_hakka: int = 0
    languages_tongyong: int = 0
    parameters_char: int = 0
    parameters_concept: int = 0
    char_forms_base: int = 0
    char_forms_slices: int = 0
    char_forms_total: int = 0
    tongyong_forms: int = 0
    forms_total: int = 0
    cognates: int = 0
    excluded_lpa: int = 0
    excluded_empty_bipa: int = 0
    excluded_total: int = 0
    multisyllable_retained: int = 0
    dirty_retained: int = 0
    island: int = 0
    dispersed: int = 0
    historical: int = 0
    she: int = 0
    form_script_counts: Counter = field(default_factory=Counter)
    source_counts: Counter = field(default_factory=Counter)
    axis_overlap: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        d = {k: v for k, v in self.__dict__.items() if not isinstance(v, Counter)}
        d["form_script_counts"] = dict(sorted(self.form_script_counts.items()))
        d["source_counts"] = dict(sorted(self.source_counts.items()))
        d["axis_overlap"] = dict(self.axis_overlap)
        return d


def build_wordlist(
    data_dir: Path,
    out_dir: Path,
    db_path: Path,
    mc_dir: Path | None,
    guangyun_path: Path | None = None,
    *,
    quiet: bool = False,
) -> tuple[dict[str, Any], BuildStats]:
    stats = BuildStats()
    wordlist_dir = out_dir / "wordlist"
    wordlist_dir.mkdir(parents=True, exist_ok=True)

    tongyong_schema = data_dir.parent / "specs" / "tongyong_schema.yaml"
    if not tongyong_schema.exists():
        tongyong_schema = DEFAULT_MC_SCHEMA.parent / "tongyong_schema.yaml"
    concepts_path = data_dir / "tongyong_concepts.tsv"
    ty_clean_path = data_dir / "tongyong_13pts_clean.tsv"
    include_tongyong = (
        tongyong_schema.exists() and concepts_path.exists() and ty_clean_path.exists()
    )
    languages, by_slug = build_languages(db_path, tongyong_schema if include_tongyong else None)
    stats.languages_total = len(languages)
    stats.languages_hakka = sum(1 for x in languages if x.tier != "tongyong")
    stats.languages_tongyong = sum(1 for x in languages if x.tier == "tongyong")
    stats.island = sum(x.is_strict_island for x in languages)
    stats.dispersed = sum(x.is_dispersed for x in languages)
    stats.historical = sum(x.is_historical for x in languages)
    stats.she = sum(x.is_she for x in languages)
    expected_ty = 13 if include_tongyong else 0
    if stats.languages_hakka != 231 or stats.languages_tongyong != expected_ty:
        raise ValueError(
            f"expected 231 Hakka + {expected_ty} Tongyong lects, got "
            f"{stats.languages_hakka} + {stats.languages_tongyong}"
        )

    # Language table -------------------------------------------------------
    write_csv(wordlist_dir / "languages.csv", LANGUAGE_HEADER, (x.row() for x in languages))

    # Character inventory and per-character lect coverage ------------------
    norm_path = data_dir / "normalized_chars.tsv.gz"
    if not norm_path.exists():
        raise FileNotFoundError(norm_path)

    char_langs: dict[str, set[str]] = defaultdict(set)
    char_counts: Counter = Counter()
    slice_rows: dict[str, int] = Counter()
    total_norm = 0
    for row in read_tsv(norm_path):
        total_norm += 1
        char = row["char"]
        char_counts[char] += 1
        slug = row["dialect_slug"]
        lang = by_slug.get(slug)
        if lang is None:
            raise ValueError(f"normalized_chars has unknown slug {slug!r}")
        keep = bool(row["clts_bipa"]) and row["clts_bipa"] != "lpa" and row["raw_ipa"] != "lpa"
        if keep:
            char_langs[char].add(lang.id)
            if slug == "meixian" and lang.tier != "tongyong":
                src = row.get("source", "")
                if "梅縣詞典" in src:
                    char_langs[char].add("meixian-1995")
                    slice_rows["meixian-1995"] += 1
                if "標準音詞典" in src:
                    char_langs[char].add("meixian-2020")
                    slice_rows["meixian-2020"] += 1

    # MC enrichment --------------------------------------------------------
    mc_summary: dict[str, dict[str, Any]] = {}
    guangyun_summary: dict[str, list[tuple[str, str]]] = {}
    form_alignment: dict[tuple[str, str, int], tuple[str, str]] = {}
    if mc_dir:
        mc_summary = load_mc_parameter_summary(mc_dir)
        if not quiet:
            print(f"  MC parameter summary: {len(mc_summary):,} characters", file=sys.stderr)
    if guangyun_path:
        guangyun_summary = load_guangyun_readings(guangyun_path)
        if not quiet:
            print(
                f"  Guangyun readings: {len(guangyun_summary):,} characters, "
                f"{sum(len(v) for v in guangyun_summary.values()):,} positions",
                file=sys.stderr,
            )
    guangyun_fanqie: dict[str, str] = {}
    for char_readings in guangyun_summary.values():
        for position, fanqie in char_readings:
            if fanqie:
                guangyun_fanqie.setdefault(position, fanqie)
    if mc_dir:
        form_alignment = load_mc_form_alignment(mc_dir)
        if not quiet:
            print(
                f"  MC form alignments: {len(form_alignment):,} per-lect forms",
                file=sys.stderr,
            )

    # Parameters -----------------------------------------------------------
    param_rows: list[list[Any]] = []
    for char in sorted(char_langs, key=lambda c: ord(c)):
        pid = char_parameter_id(char)
        mc = mc_summary.get(char, {})
        mc_readings = merge_mc_readings(
            clean_cell(mc.get("mc_pos", "")),
            guangyun_summary.get(char, []),
            mc.get("mc_positions", ()),
            guangyun_fanqie,
        )
        param_rows.append(
            [
                pid,
                check_firewall_value(char, f"parameters/{pid}/Name"),
                "char",
                len(char_langs[char]),
                mc.get("mc_pos", ""),
                mc.get("mc_pos_count", ""),
                json.dumps(mc_readings, ensure_ascii=False, separators=(",", ":")) if mc_readings else "",
                mc.get("mc_initial", ""),
                mc.get("mc_voicing", ""),
                mc.get("mc_she", ""),
                mc.get("mc_division", ""),
                mc.get("mc_kaihe", ""),
                mc.get("mc_tone", ""),
                mc.get("mc_alignment_count", ""),
                mc.get("mc_em_posterior_mean", ""),
                mc.get("mc_strict_1to1_rate", ""),
                mc.get("mc_via_variant_rate", ""),
                "",
                "",
                "",
            ]
        )
    stats.parameters_char = len(param_rows)

    if include_tongyong:
        for c in read_tsv(concepts_path):
            cid = c["concept_id"]
            name = check_firewall_value(c["headword_form"], f"parameters/{cid}/Name")
            if len(name) > 14:
                raise ValueError(f"Tongyong concept name too long: {cid} {name!r}")
            alta = check_firewall_value(c.get("headword_alt", ""), f"parameters/{cid}/Headword_Alt")
            if len(alta) > 14:
                raise ValueError(f"Tongyong alt name too long: {cid} {alta!r}")
            param_rows.append(
                [
                    cid,
                    name,
                    "concept",
                    int(c.get("num_dialects_attested") or 0),
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    c.get("pos", ""),
                    alta,
                    int(c.get("num_cognate_sets") or 0),
                ]
            )
        stats.parameters_concept = len(param_rows) - stats.parameters_char
    else:
        stats.parameters_concept = 0

    write_csv(
        wordlist_dir / "parameters.csv",
        [
            "ID",
            "Name",
            "Parameter_Type",
            "Core_Dialect_Count",
            "MC_Pos",
            "MC_Pos_Count",
            "MC_Readings",
            "MC_Initial",
            "MC_Voicing",
            "MC_She",
            "MC_Division",
            "MC_Kaihe",
            "MC_Tone",
            "MC_Alignment_Count",
            "MC_EM_Posterior_Mean",
            "MC_Strict_1to1_Rate",
            "MC_Via_Variant_Rate",
            "POS",
            "Headword_Alt",
            "Num_Cognate_Sets",
        ],
        param_rows,
    )

    # FormScript lookup ----------------------------------------------------
    form_script: dict[tuple[int, str, int], str] = {}
    con = sqlite3.connect(str(db_path))
    try:
        slug_to_id = {s: i for s, i in con.execute("SELECT slug, id FROM dialects")}
        for did, char, seq, form in con.execute(
            "SELECT dialect_id, char, seq, form FROM char_readings"
        ):
            form_script[(int(did), char, int(seq))] = clean_cell(form)
    finally:
        con.close()

    form_header = [
        "ID",
        "Language_ID",
        "Parameter_ID",
        "Value",
        "Form",
        "Segments",
        "Comment",
        "Source",
        "Broad_Segments",
        "Onset",
        "Medial",
        "Nucleus",
        "Coda",
        "Tone_Class",
        "Tone_Contour",
        "Reading_Mark",
        "Wordform",
        "Form_Script",
        "Loan_Char",
        "Unattested_Char",
        "Is_Dirty",
        "Is_Multisyllable",
        "Provenance_License",
        "MC_Pos",
        "MC_EM_Posterior",
    ]

    def char_form_rows() -> Iterator[list[Any]]:
        nonlocal stats
        for row in read_tsv(norm_path):
            slug = row["dialect_slug"]
            lang = by_slug[slug]
            raw = clean_cell(row["raw_ipa"])
            segments_cell = clean_cell(row["clts_bipa"])
            broad_cell = clean_cell(row["clts_broad"])
            is_lpa = segments_cell == "lpa" or raw == "lpa"
            is_empty = not segments_cell
            if is_lpa or is_empty:
                stats.excluded_lpa += int(is_lpa)
                stats.excluded_empty_bipa += int(is_empty)
                stats.excluded_total += 1
                continue
            char = row["char"]
            param_id = char_parameter_id(char)
            did = slug_to_id[slug]
            script = form_script.get((did, char, int(row["seq"])), "")
            stats.form_script_counts[script or "(blank)"] += 1
            if row.get("is_dirty") == "1":
                stats.dirty_retained += 1
            if row.get("is_multisyllable") == "1":
                stats.multisyllable_retained += 1

            segments = segments_cell.split()
            broad = broad_cell.split() if broad_cell else []
            form = "".join(segments)
            source = source_keys_for(lang, row.get("source", ""))
            stats.source_counts[source] += 1
            mc_pos, mc_posterior = form_alignment.get(
                (slug, char, int(row["seq"])),
                ("", ""),
            )

            common = [
                param_id,
                raw,
                form,
                segments_cell,
                "",
                source,
                broad_cell,
                clean_cell(row["onset"]),
                clean_cell(row["medial"]),
                clean_cell(row["nucleus"]),
                clean_cell(row["coda"]),
                clean_cell(row["tone_class"]),
                clean_cell(row["tone_contour"]),
                clean_cell(row["mark"]),
                char,
                script,
                "false",
                "true" if (is_placeholder(char) or is_pua(char)) else "false",
                row.get("is_dirty", "0"),
                row.get("is_multisyllable", "0"),
                lang.source_license,
            ]

            base_id = f"c_{lang.id}_{param_id}_{int(row['seq'])}"
            if not ID_PATTERN.match(base_id):
                raise ValueError(f"invalid form ID: {base_id!r}")
            yield [base_id, lang.id, *common, mc_pos, mc_posterior]
            stats.char_forms_base += 1

            # Diachronic slices duplicate the parent rows intentionally: the
            # CLDF LanguageTable has one row per lect, and the slices are
            # independent lects for RQ4 longitudinal comparison.
            if slug == "meixian":
                src = row.get("source", "")
                for slice_id, needle in [
                    ("meixian-1995", "梅縣詞典"),
                    ("meixian-2020", "標準音詞典"),
                ]:
                    if needle not in src:
                        continue
                    sl = by_slug[slice_id]
                    sid = f"c_{slice_id}_{param_id}_{int(row['seq'])}"
                    yield [
                        sid,
                        slice_id,
                        param_id,
                        raw,
                        form,
                        segments_cell,
                        "",
                        source_keys_for(sl, src),
                        broad_cell,
                        clean_cell(row["onset"]),
                        clean_cell(row["medial"]),
                        clean_cell(row["nucleus"]),
                        clean_cell(row["coda"]),
                        clean_cell(row["tone_class"]),
                        clean_cell(row["tone_contour"]),
                        clean_cell(row["mark"]),
                        char,
                        script,
                        "false",
                        "true" if (is_placeholder(char) or is_pua(char)) else "false",
                        row.get("is_dirty", "0"),
                        row.get("is_multisyllable", "0"),
                        sl.source_license,
                        mc_pos,
                        mc_posterior,
                    ]
                    stats.char_forms_slices += 1

    def tongyong_rows() -> Iterator[tuple[list[Any], list[Any]]]:
        nonlocal stats
        tp = data_dir / "tongyong_13pts_clean.tsv"
        if not tp.exists():
            raise FileNotFoundError(tp)
        for row in read_tsv(tp):
            slug = row["dialect_slug"]
            lang = by_slug.get(slug)
            if lang is None:
                raise ValueError(f"Tongyong row has unknown dialect {slug!r}")
            cid = row["concept_id"]
            seq = int(row["variant_seq"])
            raw = clean_cell(row["raw_ipa"])
            segments = segment_bipa_cell(row["clts_bipa"], syllables=True)
            broad = segment_bipa_cell(row["clts_broad"], syllables=True)
            if not segments:
                raise ValueError(f"empty Tongyong segmentation: {slug} {cid} {raw!r}")
            form = "".join(segments)
            wordform = check_firewall_value(row["wordform"], f"forms/{cid}/Wordform")
            if len(wordform) > 14:
                raise ValueError(f"Tongyong wordform too long: {slug} {cid} {wordform!r}")
            is_multi = 1 if len(segments) > 3 or " " in clean_cell(row["tone_classes"]) else 0
            fid = f"t_{lang.id}_{cid}_{seq}"
            if not ID_PATTERN.match(fid):
                raise ValueError(f"invalid form ID: {fid!r}")
            form_row = [
                fid,
                lang.id,
                cid,
                raw,
                form,
                " ".join(segments),
                "",
                "tongyong_2004",
                " ".join(broad),
                "",
                "",
                "",
                "",
                clean_cell(row["tone_classes"]),
                "",
                "",
                wordform,
                "",
                "true" if row["loan_char_flag"].lower() == "true" else "false",
                "true" if row["unattested_char_flag"].lower() == "true" else "false",
                0,
                is_multi,
                lang.source_license,
                "",
                "",
            ]
            cog_row = [
                f"cog_{fid}",
                fid,
                row["cognate_set_id"],
                row.get("cognate_method", ""),
                row.get("form_source", ""),
                "tongyong_2004",
            ]
            stats.tongyong_forms += 1
            stats.cognates += 1
            yield form_row, cog_row

    # Write forms in two passes: chars first, then Tongyong.  The generator
    # above mutates stats, so materialize counts via the writer return value.
    forms_path = wordlist_dir / "forms.csv"
    forms_path.parent.mkdir(parents=True, exist_ok=True)
    n_forms = 0
    with forms_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, delimiter=",", lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(form_header)
        for row in char_form_rows():
            writer.writerow([clean_cell(v) for v in row])
            n_forms += 1
        if include_tongyong:
            for form_row, _cog in tongyong_rows():
                writer.writerow([clean_cell(v) for v in form_row])
                n_forms += 1
    stats.forms_total = n_forms
    stats.char_forms_total = stats.char_forms_base + stats.char_forms_slices
    if n_forms != stats.char_forms_total + stats.tongyong_forms:
        raise AssertionError("form count mismatch")

    # Cognates (only emitted when optional comparative wordlist is present) -
    cog_csv_path = wordlist_dir / "cognates.csv"
    if include_tongyong:
        def cognate_rows() -> Iterator[list[Any]]:
            for row in read_tsv(ty_clean_path):
                lang = by_slug[row["dialect_slug"]]
                fid = f"t_{lang.id}_{row['concept_id']}_{int(row['variant_seq'])}"
                yield [
                    f"cog_{fid}",
                    fid,
                    row["cognate_set_id"],
                    row.get("cognate_method", ""),
                    row.get("form_source", ""),
                    "tongyong_2004",
                ]

        n_cogs = write_csv(
            cog_csv_path,
            ["ID", "Form_ID", "Cognateset_ID", "Cognate_Method", "Form_Source", "Source"],
            cognate_rows(),
        )
        if n_cogs != stats.cognates:
            raise AssertionError(f"cognate count mismatch: {n_cogs} vs {stats.cognates}")
    elif cog_csv_path.exists():
        cog_csv_path.unlink()

    # Metadata, bibliography, manifest ------------------------------------
    deterministic_json(
        wordlist_metadata(include_cognates=include_tongyong),
        wordlist_dir / "Wordlist-metadata.json",
    )
    write_sources_bib(wordlist_dir / "sources.bib", include_tongyong=include_tongyong)

    # Diachronic-axis overlap diagnostics (reported in SUMMARY.md).
    sets: dict[str, set[str]] = defaultdict(set)
    for row in read_tsv(norm_path):
        if not row["clts_bipa"] or row["clts_bipa"] == "lpa":
            continue
        sets[row["dialect_slug"]].add(row["char"])
    for row in read_tsv(norm_path):
        if row["dialect_slug"] != "meixian" or not row["clts_bipa"]:
            continue
        if "梅縣詞典" in row.get("source", ""):
            sets["meixian-1995"].add(row["char"])
        if "標準音詞典" in row.get("source", ""):
            sets["meixian-2020"].add(row["char"])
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
    for name, members in axes.items():
        missing = [s for s in members if s not in sets]
        if missing:
            raise ValueError(f"axis {name} missing lects: {missing}")
        stats.axis_overlap[name] = len(set.intersection(*[sets[s] for s in members]))

    manifest_inputs: dict[str, str] = {
        "normalized_chars_sha256": sha256_file(norm_path),
        "hakka_db_sha256": sha256_file(db_path),
    }
    if guangyun_path:
        manifest_inputs["guangyun_sha256"] = sha256_file(guangyun_path)
    if mc_dir:
        aligned_path = _resolve_mc_file(mc_dir, "mc_aligned_231", ".tsv")
        if aligned_path:
            manifest_inputs["mc_aligned_sha256"] = sha256_file(aligned_path)
    manifest_file_names = [
        "languages.csv",
        "parameters.csv",
        "forms.csv",
        "sources.bib",
        "Wordlist-metadata.json",
    ]
    if include_tongyong:
        manifest_inputs["concepts_sha256"] = sha256_file(concepts_path)
        manifest_inputs["tongyong_13pts_sha256"] = sha256_file(ty_clean_path)
        manifest_file_names.insert(3, "cognates.csv")

    manifest = {
        "dataset": DATASET_ID,
        "version": DATASET_VERSION,
        "module": "wordlist",
        "counts": stats.as_dict(),
        "inputs": manifest_inputs,
        "files": {
            name: {
                "rows": None,
                "sha256": sha256_file(wordlist_dir / name),
            }
            for name in manifest_file_names
        },
    }
    for name in manifest["files"]:
        if name.endswith(".csv"):
            manifest["files"][name]["rows"] = sum(
                1 for _ in (wordlist_dir / name).open("r", encoding="utf-8")
            ) - 1
    return manifest, stats


# ---------------------------------------------------------------------------
# Middle Chinese summary for parameters.csv
# ---------------------------------------------------------------------------


def _resolve_mc_file(mc_dir: Path, stem: str, suffix: str) -> Path | None:
    for candidate in [
        mc_dir / f"{stem}{suffix}",
        mc_dir / f"{stem}{suffix}.gz",
        mc_dir / "outputs" / f"{stem}{suffix}",
        mc_dir / "outputs" / f"{stem}{suffix}.gz",
    ]:
        if candidate.exists():
            return candidate
    return None


def load_mc_form_alignment(mc_dir: Path) -> dict[tuple[str, str, int], tuple[str, str]]:
    """Load per-reading Guangyun alignment from the W4 aligned table."""
    path = _resolve_mc_file(mc_dir, "mc_aligned_231", ".tsv")
    if path is None:
        return {}
    out: dict[tuple[str, str, int], tuple[str, str]] = {}
    for row in read_tsv(path):
        slug = row.get("dialect_slug", "").strip()
        char = row.get("char", "").strip()
        seq_raw = row.get("seq", "").strip()
        mc_pos = row.get("mc_pos", "").strip()
        if not slug or not char or not seq_raw.isdigit() or not mc_pos:
            continue
        out[(slug, char, int(seq_raw))] = (
            mc_pos,
            row.get("em_posterior", "").strip(),
        )
    return out


GUANGYUN_HAN_RE = re.compile(
    r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U000323af]"
)


def load_guangyun_readings(path: Path) -> dict[str, list[tuple[str, str]]]:
    """Load complete Guangyun readings (音韻地位 + 反切) from 廣韻.csv.

    Annotated headwords retain the first Han character (``汦〈泜〉`` → 汦);
    entries wrapped in ``｛…｝`` are marked for removal and skipped.  Rows are
    deduplicated by 音韻地位 per character, preserving source order.
    """
    readings: dict[str, list[tuple[str, str]]] = defaultdict(list)
    seen: dict[str, set[str]] = defaultdict(set)
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            raw_head = (row.get("字頭") or "").strip()
            if not raw_head or raw_head.startswith("｛") or raw_head.startswith("{"):
                continue
            match = GUANGYUN_HAN_RE.search(raw_head)
            if not match or "⿱" in raw_head:
                continue
            ch = match.group(0)
            position = re.sub(r"\s+", "", (row.get("音韻地位") or "").strip())
            fanqie = (row.get("反切") or "").strip()
            if not position or position in seen[ch]:
                continue
            seen[ch].add(position)
            readings[ch].append((position, fanqie))
    return dict(readings)


def merge_mc_readings(
    primary: str,
    readings: Sequence[tuple[str, str]],
    extra_positions: Sequence[str] = (),
    fanqie_by_position: dict[str, str] | None = None,
) -> list[list[str]]:
    """Put the aligned primary position first, then all remaining GY readings."""
    merged: list[list[str]] = []
    seen: set[str] = set()
    if primary:
        fanqie = next((fq for pos, fq in readings if pos == primary), "")
        if not fanqie and fanqie_by_position:
            fanqie = fanqie_by_position.get(primary, "")
        merged.append([primary, fanqie])
        seen.add(primary)
    for position, fanqie in readings:
        if position in seen:
            continue
        seen.add(position)
        merged.append([position, fanqie])
    for position in extra_positions:
        if not position or position in seen:
            continue
        seen.add(position)
        merged.append([
            position,
            (fanqie_by_position or {}).get(position, ""),
        ])
    return merged


def load_mc_parameter_summary(mc_dir: Path) -> dict[str, dict[str, Any]]:
    """Aggregate per-character MC information from W4's aligned table.

    A character can have several Guangyun positions (polysemy / variant
    readings).  The parameter table reports the modal position plus explicit
    diversity diagnostics, so nothing is hidden.
    """
    path = _resolve_mc_file(mc_dir, "mc_aligned_231", ".tsv")
    if path is None:
        return {}
    counters: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "positions": Counter(),
            "own_positions": Counter(),
            "initials": Counter(),
            "voicings": Counter(),
            "shes": Counter(),
            "divisions": Counter(),
            "kaihes": Counter(),
            "tones": Counter(),
            "posterior": [],
            "strict": [],
            "via": [],
            "n": 0,
        }
    )
    for row in read_tsv(path):
        char = row.get("char", "")
        if not char:
            continue
        d = counters[char]
        d["n"] += 1
        for key, field_name in [
            ("mc_pos", "positions"),
            ("mc_initial", "initials"),
            ("mc_voicing", "voicings"),
            ("mc_she", "shes"),
            ("mc_division", "divisions"),
            ("mc_kaihe", "kaihes"),
            ("mc_tone", "tones"),
        ]:
            value = clean_cell(row.get(key, ""))
            if value:
                d[field_name][value] += 1
        if d["positions"] and clean_cell(row.get("mc_pos", "")):
            if str(row.get("via_variant", "")).strip() != "1":
                d["own_positions"][clean_cell(row.get("mc_pos", ""))] += 1
        try:
            d["posterior"].append(float(row.get("em_posterior") or 0))
        except ValueError:
            pass
        d["strict"].append(1.0 if str(row.get("is_strict_1to1", "")).strip() == "1" else 0.0)
        d["via"].append(1.0 if str(row.get("via_variant", "")).strip() == "1" else 0.0)

    out: dict[str, dict[str, Any]] = {}
    for char, d in counters.items():
        def mode(counter: Counter) -> str:
            if not counter:
                return ""
            # Deterministic tie-break: highest count, then lexical order.
            return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]

        def mode_position() -> str:
            counter = d["positions"]
            if not counter:
                return ""
            top = max(counter.values())
            tied = [key for key, count in counter.items() if count == top]
            if len(tied) > 1:
                own = d["own_positions"]
                own_top = max(own.get(key, 0) for key in tied)
                if own_top > 0:
                    tied = [key for key in tied if own.get(key, 0) == own_top]
            return sorted(tied)[0]

        n = d["n"]
        out[char] = {
            "mc_pos": mode_position(),
            "mc_pos_count": len(d["positions"]),
            "mc_positions": tuple(sorted(d["positions"])),
            "mc_initial": mode(d["initials"]),
            "mc_voicing": mode(d["voicings"]),
            "mc_she": mode(d["shes"]),
            "mc_division": mode(d["divisions"]),
            "mc_kaihe": mode(d["kaihes"]),
            "mc_tone": mode(d["tones"]),
            "mc_alignment_count": n,
            "mc_em_posterior_mean": round(sum(d["posterior"]) / len(d["posterior"]), 6)
            if d["posterior"]
            else "",
            "mc_strict_1to1_rate": round(sum(d["strict"]) / n, 6) if n else "",
            "mc_via_variant_rate": round(sum(d["via"]) / n, 6) if n else "",
        }
    return out


# ---------------------------------------------------------------------------
# StructureDataset builder
# ---------------------------------------------------------------------------


def _load_feature_catalog(mc_dir: Path) -> list[dict[str, Any]]:
    path = _resolve_mc_file(mc_dir, "mc_feature_catalog", ".json")
    if path is None:
        raise FileNotFoundError(f"mc_feature_catalog.json not found under {mc_dir}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        for key in ("features", "catalog", "parameters"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
    if not isinstance(data, list):
        raise ValueError("mc_feature_catalog.json must be a list of feature objects")
    features = []
    seen = set()
    for f in data:
        fid = clean_cell(f.get("id") or f.get("feature_id") or "")
        if not fid or not ID_PATTERN.match(fid):
            raise ValueError(f"invalid feature ID: {fid!r}")
        if fid in seen:
            raise ValueError(f"duplicate feature ID: {fid}")
        seen.add(fid)
        codes = f.get("codes") or []
        if isinstance(codes, dict):
            codes = [
                {"code_id": k, **(v if isinstance(v, dict) else {"label": v})}
                for k, v in codes.items()
            ]
        if not isinstance(codes, list) or not codes:
            raise ValueError(f"feature {fid} has no codes")
        norm_codes = []
        code_seen = set()
        for c in codes:
            cid = clean_cell(c.get("code_id") or c.get("id") or "")
            if not cid:
                raise ValueError(f"feature {fid} has a code without code_id")
            if cid in code_seen:
                raise ValueError(f"feature {fid} duplicate code {cid}")
            code_seen.add(cid)
            norm_codes.append(
                {
                    "code_id": cid,
                    "label": scrub_forbidden(c.get("label") or c.get("name") or cid),
                    "description": scrub_forbidden(c.get("description") or ""),
                }
            )
        features.append(
            {
                "id": fid,
                "name": scrub_forbidden(f.get("name") or fid),
                "domain": scrub_forbidden(f.get("domain") or ""),
                "description": scrub_forbidden(f.get("description") or ""),
                "mc_condition": scrub_forbidden(f.get("mc_condition") or ""),
                "target_slot": clean_cell(f.get("target_slot") or ""),
                "min_sample_size": int(f.get("min_sample_size") or 5),
                "codes": norm_codes,
            }
        )
    return features


def _load_innovations(mc_dir: Path) -> list[dict[str, str]]:
    path = _resolve_mc_file(mc_dir, "mc_innovations_231", ".tsv")
    if path is None:
        raise FileNotFoundError(f"mc_innovations_231.tsv not found under {mc_dir}")
    required = {
        "dialect_slug",
        "feature_id",
        "state_code",
        "dominant_reflex",
        "support_count",
        "total_count",
        "dominant_ratio",
        "secondary_reflex",
        "secondary_ratio",
        "entropy_bits",
    }
    rows = list(read_tsv(path))
    if rows:
        missing = required - set(rows[0])
        if missing:
            raise ValueError(f"mc_innovations_231.tsv missing columns: {sorted(missing)}")
    return rows


def _code_pk(feature_id: str, code_id: str) -> str:
    """Build a globally unique, ASCII-safe CLDF code ID.

    W4 uses code IDs such as ``AM`` and ``AM~``; naive character replacement
    maps both to ``AM`` and breaks the CodeTable primary key.  Any code ID that
    is not already CLDF-safe gets a deterministic hash suffix, preserving
    injectivity for arbitrary W4 vocabulary.
    """
    raw = f"{feature_id}_{code_id}"
    if ID_PATTERN.match(raw):
        return raw
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", raw).strip("_")
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8]
    pk = f"{safe}_{digest}" if safe else f"CODE_{digest}"
    if not ID_PATTERN.match(pk):
        raise ValueError(f"cannot construct ASCII code ID from {raw!r}")
    return pk


def build_structure(
    data_dir: Path,
    out_dir: Path,
    db_path: Path,
    mc_dir: Path,
    *,
    quiet: bool = False,
) -> dict[str, Any]:
    structure_dir = out_dir / "structure"
    structure_dir.mkdir(parents=True, exist_ok=True)

    languages, by_slug = build_languages(db_path, None)
    lang_by_original = {x.original_slug: x for x in languages}

    features = _load_feature_catalog(mc_dir)
    innovations = _load_innovations(mc_dir)
    feature_by_id = {f["id"]: f for f in features}

    # Determine the lect universe from the innovation matrix.  For the real W4
    # output this is exactly the 231-lect universe; for the fixture it is the
    # fixture's lects.  Unknown slugs are a hard error.
    lect_slugs = sorted({row["dialect_slug"] for row in innovations})
    lects: list[Language] = []
    for slug in lect_slugs:
        lang = lang_by_original.get(slug)
        if lang is None:
            raise ValueError(f"innovation matrix has unknown dialect_slug {slug!r}")
        lects.append(lang)
    lects.sort(key=lambda x: x.id)
    lect_ids = {x.original_slug: x.id for x in lects}

    # Languages ------------------------------------------------------------
    write_csv(structure_dir / "languages.csv", LANGUAGE_HEADER, (x.row() for x in lects))

    # Parameters -----------------------------------------------------------
    write_csv(
        structure_dir / "parameters.csv",
        ["ID", "Name", "Description", "Domain", "MC_Condition", "Target_Slot", "Min_Sample_Size"],
        [
            [
                f["id"],
                f["name"],
                f["description"],
                f["domain"],
                f["mc_condition"],
                f["target_slot"],
                f["min_sample_size"],
            ]
            for f in features
        ],
    )

    # Codes ---------------------------------------------------------------
    code_rows = []
    code_lookup: dict[tuple[str, str], str] = {}
    used_code_pks: set[str] = set()
    for f in features:
        for c in f["codes"]:
            pk = _code_pk(f["id"], c["code_id"])
            if (f["id"], c["code_id"]) in code_lookup:
                raise ValueError(f"duplicate code mapping {f['id']}/{c['code_id']}")
            if pk in used_code_pks:
                raise ValueError(f"duplicate code primary key {pk!r}")
            used_code_pks.add(pk)
            code_lookup[(f["id"], c["code_id"])] = pk
            code_rows.append([pk, f["id"], c["label"], c["description"]])
    write_csv(
        structure_dir / "codes.csv",
        ["ID", "Parameter_ID", "Name", "Description"],
        code_rows,
    )

    # Values --------------------------------------------------------------
    # Index by (lect, feature); duplicate cells are an error.
    values: dict[tuple[str, str], dict[str, str]] = {}
    for row in innovations:
        slug = row["dialect_slug"]
        fid = row["feature_id"]
        if fid not in feature_by_id:
            raise ValueError(f"innovation row has unknown feature_id {fid!r}")
        key = (lect_ids[slug], fid)
        if key in values:
            raise ValueError(f"duplicate innovation cell {slug}/{fid}")
        values[key] = row

    value_header = [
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
    ]

    def value_rows() -> Iterator[list[Any]]:
        for lang in lects:
            for f in features:
                row = values.get((lang.id, f["id"]))
                if row is None:
                    # Absent cell = missing, not a fabricated state.
                    yield [
                        f"{lang.id}_{f['id']}",
                        lang.id,
                        f["id"],
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                    ]
                    continue
                state = clean_cell(row.get("state_code", ""))
                if state in {"", "?"}:
                    # CLDF missing value: both Value and Code_ID empty.  This
                    # keeps the foreign key check happy (no dangling code).
                    yield [
                        f"{lang.id}_{f['id']}",
                        lang.id,
                        f["id"],
                        "",
                        "",
                        "",
                        "",
                        scrub_forbidden(row.get("dominant_reflex", "")),
                        clean_cell(row.get("support_count", "")),
                        clean_cell(row.get("total_count", "")),
                        clean_cell(row.get("dominant_ratio", "")),
                        scrub_forbidden(row.get("secondary_reflex", "")),
                        clean_cell(row.get("secondary_ratio", "")),
                        clean_cell(row.get("entropy_bits", "")),
                    ]
                    continue
                code_pk = code_lookup.get((f["id"], state))
                if code_pk is None:
                    raise ValueError(
                        f"state_code {state!r} for {lang.original_slug}/{f['id']} "
                        f"is not defined in mc_feature_catalog.json"
                    )
                code_meta = next(c for c in f["codes"] if c["code_id"] == state)
                yield [
                    f"{lang.id}_{f['id']}",
                    lang.id,
                    f["id"],
                    scrub_forbidden(code_meta["label"] or state),
                    code_pk,
                    "",
                    "",
                    scrub_forbidden(row.get("dominant_reflex", "")),
                    clean_cell(row.get("support_count", "")),
                    clean_cell(row.get("total_count", "")),
                    clean_cell(row.get("dominant_ratio", "")),
                    scrub_forbidden(row.get("secondary_reflex", "")),
                    clean_cell(row.get("secondary_ratio", "")),
                    clean_cell(row.get("entropy_bits", "")),
                ]

    n_values = write_csv(structure_dir / "values.csv", value_header, value_rows())

    deterministic_json(structure_metadata(), structure_dir / "StructureDataset-metadata.json")
    write_sources_bib(structure_dir / "sources.bib")

    states = Counter(clean_cell(r.get("state_code", "")) for r in innovations)
    mc_dir_rel = (
        mc_dir.resolve().relative_to(REPO_ROOT).as_posix()
        if mc_dir.resolve().is_relative_to(REPO_ROOT)
        else mc_dir.name
    )
    manifest = {
        "dataset": DATASET_ID,
        "version": DATASET_VERSION,
        "module": "structure",
        "mc_dir": mc_dir_rel,
        "counts": {
            "languages": len(lects),
            "parameters": len(features),
            "codes": len(code_rows),
            "values": n_values,
            "values_missing": sum(1 for r in innovations if clean_cell(r.get("state_code", "")) in {"", "?"}),
            "state_codes": dict(sorted(states.items())),
        },
        "domains": dict(sorted(Counter(f["domain"] for f in features).items())),
        "files": {
            name: {"sha256": sha256_file(structure_dir / name)}
            for name in [
                "languages.csv",
                "parameters.csv",
                "codes.csv",
                "values.csv",
                "sources.bib",
                "StructureDataset-metadata.json",
            ]
        },
    }
    for name in manifest["files"]:
        if name.endswith(".csv"):
            manifest["files"][name]["rows"] = sum(
                1 for _ in (structure_dir / name).open("r", encoding="utf-8")
            ) - 1
    return manifest


# ---------------------------------------------------------------------------
# Internal validation
# ---------------------------------------------------------------------------


def validate_dataset(metadata_path: Path, *, quiet: bool = False) -> bool:
    import logging

    from pycldf import Dataset

    ds = Dataset.from_metadata(str(metadata_path))
    logger = logging.getLogger(f"validate.{metadata_path.parent.name}")
    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    logger.addHandler(handler)
    ok = ds.validate(log=logger)
    if not quiet:
        print(f"  pycldf validate {metadata_path}: {'OK' if ok else 'FAILED'}", file=sys.stderr)
    return bool(ok)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Compile the Hakka-CLDF Wordlist and StructureDataset (CLDF 1.2)."
    )
    p.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    p.add_argument(
        "--mc-dir",
        type=Path,
        default=None,
        help="Directory with W4 mc_feature_catalog.json, mc_innovations_231.tsv, "
        "and (optionally) mc_aligned_231.tsv.gz.  When omitted, only the "
        "wordlist module is compiled.",
    )
    p.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    p.add_argument("--db", type=Path, default=DEFAULT_DB)
    p.add_argument(
        "--guangyun",
        type=Path,
        default=DEFAULT_GUANGYUN,
        help="Path to 廣韻.csv (nk2028/tshet-uinh-data, CC0). "
        "Used to populate the complete MC_Readings column.",
    )
    p.add_argument(
        "--modules",
        choices=["all", "wordlist", "structure"],
        default="all",
        help="Which module(s) to compile (default: all; structure requires --mc-dir).",
    )
    p.add_argument(
        "--validate",
        action="store_true",
        help="Run pycldf.Dataset.validate() on the newly written metadata.",
    )
    p.add_argument("--quiet", action="store_true")
    return p.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    data_dir: Path = args.data_dir.resolve()
    out_dir: Path = args.out_dir.resolve()
    db_path: Path = args.db.resolve()
    mc_dir = args.mc_dir.resolve() if args.mc_dir else None
    guangyun_path: Path | None = args.guangyun.resolve() if args.guangyun else None

    if not data_dir.exists():
        print(f"error: data dir not found: {data_dir}", file=sys.stderr)
        return 2
    if not db_path.exists():
        print(f"error: sqlite DB not found: {db_path}", file=sys.stderr)
        return 2

    if args.modules in {"all", "structure"} and mc_dir is None:
        if args.modules == "structure":
            print("error: --modules structure requires --mc-dir", file=sys.stderr)
            return 2
        if not args.quiet:
            print("note: no --mc-dir supplied; compiling wordlist only.", file=sys.stderr)
    if mc_dir is not None and not mc_dir.exists():
        print(f"error: --mc-dir not found: {mc_dir}", file=sys.stderr)
        return 2
    if guangyun_path is not None and not guangyun_path.exists():
        if not args.quiet:
            print(
                f"note: Guangyun CSV not found at {guangyun_path}; MC_Readings will be blank.",
                file=sys.stderr,
            )
        guangyun_path = None

    out_dir.mkdir(parents=True, exist_ok=True)
    manifests: dict[str, Any] = {}

    if args.modules in {"all", "wordlist"}:
        if not args.quiet:
            print(f"[wordlist] {data_dir} -> {out_dir / 'wordlist'}", file=sys.stderr)
        manifest, stats = build_wordlist(
            data_dir,
            out_dir,
            db_path,
            mc_dir,
            guangyun_path,
            quiet=args.quiet,
        )
        manifests["wordlist"] = manifest
        if not args.quiet:
            print(
                "  languages={languages_total} (hakka={languages_hakka}, ty={languages_tongyong}) "
                "parameters={parameters_char}+{parameters_concept} forms={forms_total:,} "
                "cognates={cognates:,}".format(**stats.as_dict()),
                file=sys.stderr,
            )
        if args.validate:
            if not validate_dataset(out_dir / "wordlist" / "Wordlist-metadata.json", quiet=args.quiet):
                return 1

    if args.modules in {"all", "structure"} and mc_dir is not None:
        if not args.quiet:
            print(f"[structure] {mc_dir} -> {out_dir / 'structure'}", file=sys.stderr)
        manifest = build_structure(data_dir, out_dir, db_path, mc_dir, quiet=args.quiet)
        manifests["structure"] = manifest
        if not args.quiet:
            c = manifest["counts"]
            print(
                f"  languages={c['languages']} parameters={c['parameters']} "
                f"codes={c['codes']} values={c['values']:,}",
                file=sys.stderr,
            )
        if args.validate:
            if not validate_dataset(
                out_dir / "structure" / "StructureDataset-metadata.json", quiet=args.quiet
            ):
                return 1

    if manifests:
        deterministic_json(
            {
                "dataset": DATASET_ID,
                "version": DATASET_VERSION,
                "modules": manifests,
            },
            out_dir / "build_manifest.json",
        )
    if not args.quiet:
        print(f"done: {out_dir}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
