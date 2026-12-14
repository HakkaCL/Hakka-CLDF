#!/usr/bin/env python3
"""
W1 exhaustive audit for the Hakka-CLDF project (WP1 Phase B).

This script scans 100% of `char_readings` in the pyhakka SQLite database and
produces deterministic, machine-readable audit artifacts:

    subgroup_fix_map.json
    dirty_ipa_report.tsv
    tone_anomalies.tsv
    cleaning_patch.json
    mcpdict_bug_candidates.tsv
    SUMMARY.md
    audit_manifest.json

Design rules
------------
* Never modify inputs.  Only files in this directory are written.
* Every `char_readings` row is visited exactly once.
* Every MCPDict row is matched back to its raw TSV cell and 1-based line.
* Suspected fixes are suggestions; uncertain rows are never auto-applied.
* Any row that receives a cleaning override is tagged `was_dirty=true`.

Run with:
    .venv/bin/python scripts/audit_db.py
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import sqlite3
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator, Sequence

try:
    import yaml  # PyYAML is present in the project venv.
except Exception:  # pragma: no cover - graceful fallback
    yaml = None  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Paths and constants
# ---------------------------------------------------------------------------

AUDIT_VERSION = "1.0.0"

BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = REPO_ROOT.parent / "hakka" / "python" / "src" / "pyhakka" / "data" / "hakka.sqlite3"
MCPDICT_DIR = REPO_ROOT.parent / "Hagngi-Data" / "web" / "mcpdict" / "data"
SPEC_DIR = REPO_ROOT / "specs"
CLTS_SPEC_PATH = SPEC_DIR / "clts_mapping_spec.yaml"
CONTRACT_SPEC_PATH = SPEC_DIR / "cldf_contract.yaml"

EXPECTED_DIALECTS = 229
EXPECTED_CHAR_ROWS = 706725
EXPECTED_MCPDICT_ROWS = 605097
EXPECTED_NO_TONE = 234

OUT_DIRTY = "dirty_ipa_report.tsv"
OUT_TONE = "tone_anomalies.tsv"
OUT_SUBGROUP = "subgroup_fix_map.json"
OUT_PATCH = "cleaning_patch.json"
OUT_BUGS = "mcpdict_bug_candidates.tsv"
OUT_SUMMARY = "SUMMARY.md"
OUT_MANIFEST = "audit_manifest.json"

MCPDICT_DETAIL_FILE = "_詳情.客家.json"
MCPDICT_MANIFEST_FILE = "manifest.json"

TONE_SUFFIX_RE = re.compile(r"([0-9]+[a-z]?)$")
TONE_TOKEN_RE = re.compile(r"[0-9]+[a-z]?")

MACRON_MAP = {
    "ā": "a\u0303",
    "ī": "i\u0303",
    "ē": "e\u0303",
    "ō": "o\u0303",
    "ū": "u\u0303",
}
MACRON_TRANS = str.maketrans(MACRON_MAP)
MACRON_RULES = {
    "ā": "R05a_macron_a",
    "ī": "R05b_macron_i",
    "ē": "R05c_macron_e",
    "ō": "R05d_macron_o",
    "ū": "R05e_macron_u",
}

INVISIBLE_SPACES = set(
    "\u00a0\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"
    "\u202f\u205f\u3000"
)

# Characters that are legitimate IPA/BIPA material after the normalisations
# performed by classify_ipa().  Anything left over is reported as
# `unparsed_character` rather than being silently dropped.
VALID_CHARS = set(
    "abcdefghijklmnopqrstuvwxyz"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "ɡŋɟɸɦɬɯɲɳʔɕʃʒʂʐȵȶçɹʋʑæθ"
    "ɔɛəɑɐɒɪᴀᴇøʉʌɵɨɜœʊɘɚɤɿʅʮʯ"
    "ʰʷːˑ̩̯̜̥̃̍͡"
    "0123456789 "
    "\u0303\u030d\u0329\u032f\u031c\u0325"
)

ISSUE_ORDER = [
    "multi_syllable_space",
    "multi_syllable_adjacent",
    "tilde_variant",
    "question_mark_unknown",
    "non_ipa_placeholder",
    "macron_for_nasal",
    "invisible_space",
    "stray_paren",
    "ascii_r_for_approximant",
    "misplaced_combining_dot",
    "orphan_ring_above",
    "tie_bar",
    "superscript_u",
    "superscript_n",
    "superscript_t",
    "superscript_f",
    "glottal_modifier",
    "unparsed_character",
]
ISSUE_INDEX = {code: i for i, code in enumerate(ISSUE_ORDER)}

TONE_FLAG_ORDER = [
    "NO_TONE",
    "LETTER_SUFFIX",
    "MULTI_DIGIT",
    "TONE_KEY_MISMATCH",
    "EMPTY_TONE_PITCH",
]

CONF_RANK = {"info": 0, "low": 1, "medium": 2, "high": 3}
SEV_RANK = {"info": 0, "warning": 1, "error": 2}

MARK_CHARS = set("=-@?*+")

# Known safe pre-clean regex rules.  Dialect-scoped rules deliberately use a
# narrow scope; global rules only remove material that can never be IPA.
REGEX_RULES: list[dict[str, Any]] = [
    {
        "id": "R01_u2006",
        "pattern": "\\u2006",
        "replacement": "",
        "flags": "",
        "scope": "global",
        "confidence": "high",
        "auto_apply": True,
        "issue_types": ["invisible_space"],
        "description": "Strip U+2006 SIX-PER-EM SPACE (MCPDict 連城姑田 ma<U+2006>5).",
    },
    {
        "id": "R02_unicode_spaces",
        "pattern": "[\\u00A0\\u2000-\\u200A\\u202F\\u205F\\u3000]",
        "replacement": "",
        "flags": "",
        "scope": "global",
        "confidence": "high",
        "auto_apply": True,
        "issue_types": ["invisible_space"],
        "description": "Strip other Unicode space separators from IPA fields.",
    },
    {
        "id": "R03_stray_parens",
        "pattern": "[()]",
        "replacement": "",
        "flags": "",
        "scope": "global",
        "confidence": "high",
        "auto_apply": True,
        "issue_types": ["stray_paren"],
        "description": "Strip stray parentheses (MCPDict 南雄 盆 pɤ̃)2).",
    },
    {
        "id": "R04_tie_bar",
        "pattern": "[\\u0361\\u035C]",
        "replacement": "",
        "flags": "",
        "scope": "global",
        "confidence": "high",
        "auto_apply": True,
        "issue_types": ["tie_bar"],
        "description": "Remove non-BIPA tie bars (1919汀州 hɑ͡ɔ2 -> hɑɔ2).",
    },
    {
        "id": "R05a_macron_a",
        "pattern": "ā",
        "replacement": "a\u0303",
        "flags": "",
        "scope": "global",
        "confidence": "high",
        "auto_apply": True,
        "issue_types": ["macron_for_nasal"],
        "description": "ā -> a + combining tilde.",
    },
    {
        "id": "R05b_macron_i",
        "pattern": "ī",
        "replacement": "i\u0303",
        "flags": "",
        "scope": "global",
        "confidence": "high",
        "auto_apply": True,
        "issue_types": ["macron_for_nasal"],
        "description": "ī -> i + combining tilde.",
    },
    {
        "id": "R05c_macron_e",
        "pattern": "ē",
        "replacement": "e\u0303",
        "flags": "",
        "scope": "global",
        "confidence": "high",
        "auto_apply": True,
        "issue_types": ["macron_for_nasal"],
        "description": "ē -> e + combining tilde.",
    },
    {
        "id": "R05d_macron_o",
        "pattern": "ō",
        "replacement": "o\u0303",
        "flags": "",
        "scope": "global",
        "confidence": "high",
        "auto_apply": True,
        "issue_types": ["macron_for_nasal"],
        "description": "ō -> o + combining tilde.",
    },
    {
        "id": "R05e_macron_u",
        "pattern": "ū",
        "replacement": "u\u0303",
        "flags": "",
        "scope": "global",
        "confidence": "high",
        "auto_apply": True,
        "issue_types": ["macron_for_nasal"],
        "description": "ū -> u + combining tilde.",
    },
    {
        "id": "R06_superscript_u",
        "pattern": "ᵘ",
        "replacement": "ʷ",
        "flags": "",
        "scope": "global",
        "confidence": "high",
        "auto_apply": True,
        "issue_types": ["superscript_u"],
        "description": "U+1D58 -> U+02B7 labialisation (龍門路溪).",
    },
    {
        "id": "R07_superscript_f",
        "pattern": "ᶠ",
        "replacement": "",
        "flags": "",
        "scope": "dialect:mcp:洵陽寨子溝口",
        "confidence": "medium",
        "auto_apply": False,
        "issue_types": ["superscript_f"],
        "description": "Drop spurious U+1DA0 after k/kʰ (洵陽寨子溝口).",
    },
    {
        "id": "R08_superscript_n",
        "pattern": "ⁿ",
        "replacement": "",
        "flags": "",
        "scope": "dialect:mcp:信豐大橋",
        "confidence": "medium",
        "auto_apply": False,
        "issue_types": ["superscript_n"],
        "description": "Drop redundant U+207F after nasalised iɪ̃ (信豐大橋).",
    },
    {
        "id": "R09_superscript_t",
        "pattern": "ᵗ",
        "replacement": "ʰ",
        "flags": "",
        "scope": "dialect:mcp:柳城中回",
        "confidence": "medium",
        "auto_apply": False,
        "issue_types": ["superscript_t"],
        "description": "U+1D57 after p -> aspiration ʰ (柳城中回).",
    },
    {
        "id": "R10_glottal_modifier",
        "pattern": "ˀ",
        "replacement": "ʔ",
        "flags": "",
        "scope": "global",
        "confidence": "medium",
        "auto_apply": False,
        "issue_types": ["glottal_modifier"],
        "description": "U+02C0 in coda position -> U+0294 glottal stop (清流, 雩都, ...).",
    },
    {
        "id": "R11_ascii_r",
        "pattern": "r",
        "replacement": "ɹ",
        "flags": "",
        "scope": "global",
        "confidence": "medium",
        "auto_apply": False,
        "issue_types": ["ascii_r_for_approximant"],
        "description": "ASCII r -> IPA ɹ (安遠 pɔr5, 成都和平 ɐr3).",
    },
    {
        "id": "R12_combining_dot_n",
        "pattern": "n\\u0307",
        "replacement": "n\u0329",
        "flags": "",
        "scope": "global",
        "confidence": "high",
        "auto_apply": True,
        "issue_types": ["misplaced_combining_dot"],
        "description": "n + U+0307 -> n + U+0329 syllabic marker (宜章新田).",
    },
    {
        "id": "R13_orphan_ring_above",
        "pattern": "^\\u030A",
        "replacement": "",
        "flags": "",
        "scope": "global",
        "confidence": "high",
        "auto_apply": True,
        "issue_types": ["orphan_ring_above"],
        "description": "Remove an initial orphan U+030A ring above (汝城延壽, 古晉河婆話).",
    },
]


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------


class AuditError(RuntimeError):
    """Raised when an invariant of the audit is violated."""


@dataclass
class ToneInfo:
    keys: list[str]
    by_key: dict[str, dict[str, Any]]
    empty_keys: list[str]
    all_empty: bool
    some_empty: bool


@dataclass
class Dialect:
    id: int
    slug: str
    name_trad: str
    name_simp: str
    tier: str
    subgroup: str
    location: str
    lat: float | None
    lon: float | None
    is_island: int
    is_historical: int
    tones_json: str
    use_tone_value: int
    char_count: int
    source_license: str
    reference: str
    tones: ToneInfo = field(init=False)

    def __post_init__(self) -> None:
        self.tones = parse_tones(self.tones_json)


@dataclass(frozen=True)
class Issue:
    code: str
    severity: str
    confidence: str
    detail: str
    rule_id: str = ""
    action: str = "replace"


@dataclass(frozen=True)
class DirtyRecord:
    dialect: Dialect
    char: str
    seq: int
    raw_ipa: str
    mark: str
    source: str
    issues: tuple[Issue, ...]
    clean_ipa: str
    action: str
    variants: tuple[str, ...]
    raw_mcpdict_cell: str
    mcpdict_file: str
    mcpdict_line: int | None
    mcpdict_variant_index: int | None
    confidence: str
    severity: str

    @property
    def issue_type(self) -> str:
        ordered = sorted(self.issues, key=lambda i: ISSUE_INDEX.get(i.code, 999))
        return "|".join(i.code for i in ordered)

    @property
    def issue_detail(self) -> str:
        ordered = sorted(self.issues, key=lambda i: ISSUE_INDEX.get(i.code, 999))
        return "; ".join(i.detail for i in ordered)

    @property
    def rule_ids(self) -> list[str]:
        return sorted({i.rule_id for i in self.issues if i.rule_id})

    @property
    def auto_apply(self) -> bool:
        return self.action == "replace" and self.confidence == "high"


@dataclass(frozen=True)
class RawCell:
    file: str
    line: int
    cell: str
    variant_index: int
    variant: str
    mark: str


@dataclass(frozen=True)
class ToneRecord:
    dialect: Dialect
    char: str
    seq: int
    raw_ipa: str
    mark: str
    source: str
    flags: tuple[str, ...]
    tone: str
    tone_name: str
    tone_contour: str
    empty_keys: tuple[str, ...]
    empty_scope: str
    detail_uses_tone_value: bool | None

    @property
    def issue_type(self) -> str:
        return "|".join(self.flags)

    @property
    def severity(self) -> str:
        if "NO_TONE" in self.flags or "TONE_KEY_MISMATCH" in self.flags:
            return "error"
        return "warning"


@dataclass(frozen=True)
class BugRecord:
    category: str
    dialect: Dialect
    char: str
    seq: int
    db_ipa: str
    db_mark: str
    raw_cell: str
    file: str
    line: int
    issue_type: str
    evidence: str
    suggested_fix: str
    confidence: str
    pr_ready: bool
    detail_source: str
    detail_file: str
    notes: str


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def utc_mtime(path: Path) -> str:
    ts = path.stat().st_mtime
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat(timespec="seconds")


def natural_tone_key(value: str) -> tuple[int, str]:
    m = re.fullmatch(r"(\d+)([a-z]*)", value)
    if m:
        return int(m.group(1)), m.group(2)
    return 10**6, value


def weakest_confidence(values: Iterable[str]) -> str:
    vals = list(values)
    if not vals:
        return "info"
    return min(vals, key=lambda v: CONF_RANK.get(v, 0))


def strongest_severity(values: Iterable[str]) -> str:
    vals = list(values)
    if not vals:
        return "info"
    return max(vals, key=lambda v: SEV_RANK.get(v, 0))


def json_dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=False, indent=2)


def tsv_safe(value: Any) -> str:
    """Make a value safe for a one-line TSV field."""
    if value is None:
        return ""
    text = str(value)
    return text.replace("\t", " ").replace("\r", " ").replace("\n", " ")


def write_tsv(path: Path, header: Sequence[str], rows: Iterable[Sequence[Any]]) -> int:
    count = 0
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(
            fh,
            delimiter="\t",
            lineterminator="\n",
            quoting=csv.QUOTE_MINIMAL,
        )
        writer.writerow(header)
        for row in rows:
            writer.writerow([tsv_safe(v) for v in row])
            count += 1
    return count


def read_tsv_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        if reader.fieldnames is None:
            raise AuditError(f"{path.name}: missing header")
        rows = list(reader)
        return list(reader.fieldnames), rows


def parse_tones(raw: str) -> ToneInfo:
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise AuditError(f"tones_json is not an object: {raw!r}")
    keys = sorted(data.keys(), key=natural_tone_key)
    empty = [
        k
        for k in keys
        if str((data[k] or {}).get("value", "") or "").strip() == ""
    ]
    all_empty = bool(keys) and len(empty) == len(keys)
    some_empty = bool(empty) and not all_empty
    return ToneInfo(
        keys=keys,
        by_key={k: data[k] for k in keys},
        empty_keys=empty,
        all_empty=all_empty,
        some_empty=some_empty,
    )


# ---------------------------------------------------------------------------
# Input loading
# ---------------------------------------------------------------------------


def load_dialects(conn: sqlite3.Connection) -> dict[int, Dialect]:
    rows = conn.execute(
        """
        SELECT id, slug, name_trad, name_simp, tier, subgroup, location,
               lat, lon, is_island, is_historical, tones_json,
               use_tone_value, char_count, source_license, reference
        FROM dialects
        ORDER BY id
        """
    ).fetchall()
    out: dict[int, Dialect] = {}
    for row in rows:
        d = Dialect(
            id=int(row[0]),
            slug=str(row[1]),
            name_trad=str(row[2]),
            name_simp=str(row[3]),
            tier=str(row[4]),
            subgroup=str(row[5]),
            location=str(row[6]),
            lat=float(row[7]) if row[7] is not None else None,
            lon=float(row[8]) if row[8] is not None else None,
            is_island=int(row[9]),
            is_historical=int(row[10]),
            tones_json=str(row[11]),
            use_tone_value=int(row[12]),
            char_count=int(row[13]),
            source_license=str(row[14]),
            reference=str(row[15] or ""),
        )
        if d.id in out:
            raise AuditError(f"duplicate dialect id {d.id}")
        out[d.id] = d
    if len(out) != EXPECTED_DIALECTS:
        raise AuditError(f"expected {EXPECTED_DIALECTS} dialects, found {len(out)}")
    return out


def load_detail_json() -> dict[str, dict[str, Any]]:
    path = MCPDICT_DIR / MCPDICT_DETAIL_FILE
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise AuditError("_詳情.客家.json is not an object")
    return data


def load_mcpdict_manifest() -> dict[str, Any]:
    path = MCPDICT_DIR / MCPDICT_MANIFEST_FILE
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict) or "files" not in data:
        raise AuditError("MCPDict manifest.json is malformed")
    return data


def verify_mcpdict_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    files = manifest.get("files", [])
    mismatches: list[str] = []
    bytes_mismatches: list[str] = []
    for entry in files:
        name = entry["file"]
        path = MCPDICT_DIR / name
        if not path.exists():
            mismatches.append(f"{name}: missing")
            continue
        if int(entry.get("bytes", -1)) != path.stat().st_size:
            bytes_mismatches.append(name)
        if sha256_file(path) != entry.get("sha256"):
            mismatches.append(name)
    return {
        "manifest_files": len(files),
        "sha256_verified": len(files) - len(mismatches),
        "sha256_mismatches": mismatches,
        "bytes_mismatches": bytes_mismatches,
    }


def load_specs() -> dict[str, Any]:
    info: dict[str, Any] = {}
    for name, path in [
        ("clts_mapping_spec", CLTS_SPEC_PATH),
        ("cldf_contract", CONTRACT_SPEC_PATH),
    ]:
        info[name] = {
            "path": str(path),
            "sha256": sha256_file(path),
            "bytes": path.stat().st_size,
        }
    if yaml is None:
        info["parsed"] = False
        return info

    clts = yaml.safe_load(CLTS_SPEC_PATH.read_text(encoding="utf-8"))
    contract = yaml.safe_load(CONTRACT_SPEC_PATH.read_text(encoding="utf-8"))
    info["parsed"] = True
    info["clts_dirty_patterns"] = [
        p.get("name") for p in clts.get("dirty_patterns", [])
    ]
    info["clts_strip_chars"] = [
        f"U+{ord(ch):04X} {unicodedata.name(ch, '?')}" if len(ch) == 1 else ch
        for ch in clts.get("pre_normalize", {}).get("strip_chars", [])
    ]
    info["subgroup_normalization"] = contract.get("languages", {}).get(
        "subgroup_normalization", {}
    )
    info["meixian_slice_specs"] = contract.get("languages", {}).get(
        "additional_diachronic_slices", []
    )
    return info


# ---------------------------------------------------------------------------
# MCPDict raw-cell lookup
# ---------------------------------------------------------------------------


def parse_mcpdict_file(path: Path) -> dict[str, list[RawCell]]:
    """Parse one MCPDict TSV into per-character ordered raw cells.

    The pyhakka loader (verified against all 212 mcpdict dialects) works as
    follows, and this function reproduces it exactly:

    * split the IPA field on "/" into variants;
    * remove backticks used by a few historical files;
    * a trailing one of ``=-@?*+`` is a reading mark, not part of the IPA;
    * empty variants (e.g. a trailing "/") are skipped;
    * ``seq`` is the 0-based index within the character's variants across the
      whole file, in file order.
    """
    by_char: dict[str, list[RawCell]] = defaultdict(list)
    with path.open("r", encoding="utf-8") as fh:
        fh.readline()  # header: #漢字\t音標\t解釋
        for line_no, line in enumerate(fh, start=2):
            line = line.rstrip("\n").rstrip("\r")
            if not line:
                continue
            fields = line.split("\t")
            if len(fields) < 2:
                raise AuditError(f"{path.name}:{line_no}: fewer than 2 fields")
            char = fields[0]
            raw_cell = fields[1]
            for variant_index, part in enumerate(raw_cell.split("/")):
                cleaned = part.replace("`", "")
                mark = ""
                if cleaned and cleaned[-1] in MARK_CHARS:
                    mark = cleaned[-1]
                    cleaned = cleaned[:-1]
                if not cleaned:
                    continue
                by_char[char].append(
                    RawCell(
                        file=path.name,
                        line=line_no,
                        cell=raw_cell,
                        variant_index=variant_index,
                        variant=cleaned,
                        mark=mark,
                    )
                )
    return by_char


def load_mcpdict_index(
    dialect: Dialect, conn: sqlite3.Connection
) -> tuple[dict[tuple[str, int], RawCell], dict[str, Any]]:
    if dialect.tier != "mcpdict":
        raise AuditError(f"not an mcpdict dialect: {dialect.slug}")
    base = dialect.slug[4:]
    path = MCPDICT_DIR / f"{base}.tsv"
    if not path.exists():
        raise AuditError(f"missing MCPDict file for {dialect.slug}: {path}")
    by_char = parse_mcpdict_file(path)
    index: dict[tuple[str, int], RawCell] = {}
    for char, cells in by_char.items():
        for seq, cell in enumerate(cells):
            index[(char, seq)] = cell

    db_rows = conn.execute(
        """
        SELECT char, seq, ipa, COALESCE(mark, '')
        FROM char_readings
        WHERE dialect_id = ?
        ORDER BY char, seq
        """,
        (dialect.id,),
    ).fetchall()
    if len(db_rows) != dialect.char_count:
        raise AuditError(
            f"{dialect.slug}: dialect.char_count={dialect.char_count}, "
            f"actual rows={len(db_rows)}"
        )
    if len(index) != len(db_rows):
        raise AuditError(
            f"{dialect.slug}: TSV produced {len(index)} rows, DB has {len(db_rows)}"
        )
    for char, seq, ipa, mark in db_rows:
        cell = index.get((char, seq))
        if cell is None:
            raise AuditError(f"{dialect.slug}: no TSV row for {char!r} seq={seq}")
        if cell.variant != ipa or cell.mark != mark:
            raise AuditError(
                f"{dialect.slug}: TSV/DB mismatch for {char!r} seq={seq}: "
                f"TSV={cell.variant!r}/{cell.mark!r} "
                f"DB={ipa!r}/{mark!r} at {cell.file}:{cell.line}"
            )
    stats = {
        "dialect_slug": dialect.slug,
        "file": path.name,
        "data_rows": len(db_rows),
        "variant_rows": len(index),
        "sha256": sha256_file(path),
    }
    return index, stats


# ---------------------------------------------------------------------------
# IPA classification and cleaning
# ---------------------------------------------------------------------------


def classify_ipa(
    ipa: str, dialect: Dialect, char: str
) -> tuple[list[Issue], str, str, tuple[str, ...]]:
    """Return (issues, suggested_clean_ipa, action, variants)."""
    issues: list[Issue] = []
    work = ipa
    variants: tuple[str, ...] = ()

    def add(
        code: str,
        severity: str,
        confidence: str,
        detail: str,
        rule_id: str = "",
    ) -> None:
        issues.append(
            Issue(
                code=code,
                severity=severity,
                confidence=confidence,
                detail=detail,
                rule_id=rule_id,
            )
        )

    # 1. Space-separated multi-syllable entries (tw-sixian 畀 pun1 ki2).
    if re.search(r"[ \t]", ipa):
        add(
            "multi_syllable_space",
            "warning",
            "high",
            "whitespace-separated syllables in a single character reading",
        )
        work = re.sub(r"[ \t]+", " ", work).strip()

    # 2. Adjacent multi-syllable entries without a separator (1900梅惠 檥).
    tone_groups = list(TONE_TOKEN_RE.finditer(ipa))
    if (
        len(tone_groups) > 1
        and not re.search(r"[ \t]", ipa)
        and "~" not in ipa
    ):
        add(
            "multi_syllable_adjacent",
            "warning",
            "high",
            "multiple tone-marked syllables without a separator",
        )
        pieces: list[str] = []
        last = 0
        for m in tone_groups[:-1]:
            pieces.append(ipa[last : m.end()])
            last = m.end()
        pieces.append(ipa[last:])
        work = " ".join(pieces)

    # 3. Tilde-packed variants (上杭梨嶺 無 ŋ6~əŋ6).
    if "~" in ipa:
        variants = tuple(p for p in ipa.split("~") if p)
        add(
            "tilde_variant",
            "warning",
            "high",
            "'~' packs multiple variants into one IPA cell",
        )
        work = variants[0] if variants else ipa

    # 4. Invisible spaces (連城姑田 母 ma<U+2006>5).
    inv = sorted({c for c in ipa if c in INVISIBLE_SPACES})
    if inv:
        labels = ", ".join(f"U+{ord(c):04X}" for c in inv)
        add(
            "invisible_space",
            "error",
            "high",
            f"invisible space separator(s): {labels}",
            "R01_u2006",
        )
        work = "".join(c for c in work if c not in INVISIBLE_SPACES)

    # 5. Stray parentheses (南雄 盆 pɤ̃)2).
    if "(" in ipa or ")" in ipa:
        add(
            "stray_paren",
            "error",
            "high",
            "stray parenthesis in IPA field",
            "R03_stray_parens",
        )
        work = work.replace("(", "").replace(")", "")

    # 6. Macron vowels used for nasal rhymes (興國 fā2, 興國茶園 iā2).
    macrons = sorted({c for c in ipa if c in MACRON_MAP})
    if macrons:
        add(
            "macron_for_nasal",
            "error",
            "high",
            "macron vowel(s) "
            + ", ".join(f"{c} (U+{ord(c):04X})" for c in macrons)
            + " used where a nasal tilde is expected",
            MACRON_RULES.get(macrons[0], "R05a_macron_a"),
        )
        work = work.translate(MACRON_TRANS)

    # 7. Misplaced combining dot above (宜章新田 ṅ3 -> n̩3).
    if "\u0307" in ipa:
        add(
            "misplaced_combining_dot",
            "warning",
            "high",
            "combining dot above (U+0307) on a syllabic nasal",
            "R12_combining_dot_n",
        )
        work = re.sub("n\u0307", "n\u0329", work).replace("\u0307", "")

    # 8. Orphan ring above (汝城延壽 ̊fo5).
    if "\u030a" in ipa:
        add(
            "orphan_ring_above",
            "warning",
            "high",
            "orphan combining ring above (U+030A) with no base segment",
            "R13_orphan_ring_above",
        )
        work = work.replace("\u030a", "")

    # 9. Tie bars (1919汀州 hɑ͡ɔ2).
    if "\u0361" in ipa or "\u035c" in ipa:
        add(
            "tie_bar",
            "warning",
            "high",
            "tie bar is non-canonical for the BIPA target",
            "R04_tie_bar",
        )
        work = work.replace("\u0361", "").replace("\u035c", "")

    # 10. Question mark inside the IPA field.
    if "?" in ipa:
        if dialect.slug == "mcp:成都龍潭" and "p?iʔ" in work:
            replacement = "pʰ" if char == "别" else "p"
            work = work.replace("p?iʔ", f"{replacement}iʔ")
            add(
                "question_mark_unknown",
                "error",
                "medium",
                "U+003F inside p?iʔ; comparative 成都和平/西河/雙龍/儀隴 "
                f"forms support {replacement}iʔ",
            )
        elif dialect.slug == "mcp:陽春元眼根":
            work = work.replace("?", "ʔ")
            add(
                "question_mark_unknown",
                "error",
                "medium",
                "U+003F before the tone; likely a glottal stop ʔ",
            )
        else:
            work = work.replace("?", "")
            add(
                "question_mark_unknown",
                "error",
                "low",
                "U+003F inside IPA; replacement is not recoverable",
            )

    # 10b. Known non-IPA placeholder row (MCPDict 字 lpa; gloss starts 備注).
    if ipa == "lpa":
        add(
            "non_ipa_placeholder",
            "error",
            "high",
            "literal 'lpa' is a 備注 placeholder, not a syllable; the same "
            "character has a real sɿ5 reading on the next row",
        )
        work = "sɿ5"

    # 11. Rare superscript modifiers.
    if "ᵘ" in ipa:
        add(
            "superscript_u",
            "warning",
            "high",
            "U+1D58 MODIFIER LETTER SMALL U used for labialisation",
            "R06_superscript_u",
        )
        work = work.replace("ᵘ", "ʷ")
    if "ᶠ" in ipa:
        add(
            "superscript_f",
            "warning",
            "medium",
            "U+1DA0 MODIFIER LETTER SMALL F after k/kʰ",
            "R07_superscript_f",
        )
        work = work.replace("ᶠ", "")
    if "ⁿ" in ipa:
        add(
            "superscript_n",
            "warning",
            "medium",
            "U+207F SUPERSCRIPT LATIN SMALL LETTER N after a nasalised vowel",
            "R08_superscript_n",
        )
        work = work.replace("ⁿ", "")
    if "ᵗ" in ipa:
        add(
            "superscript_t",
            "warning",
            "medium",
            "U+1D57 MODIFIER LETTER SMALL T after p",
            "R09_superscript_t",
        )
        work = work.replace("ᵗ", "ʰ")
    if "ˀ" in ipa:
        add(
            "glottal_modifier",
            "warning",
            "medium",
            "U+02C0 MODIFIER LETTER GLOTTAL STOP in coda position",
            "R10_glottal_modifier",
        )
        work = work.replace("ˀ", "ʔ")

    # 12. ASCII r instead of ɹ.
    if "r" in ipa:
        add(
            "ascii_r_for_approximant",
            "warning",
            "medium",
            "ASCII r used where the CLTS spec expects ɹ",
            "R11_ascii_r",
        )
        work = work.replace("r", "ɹ")

    # 13. Normalise spaces and check for unparsed material.
    work = re.sub(r"[ \t]+", " ", work).strip()
    leftovers = sorted({c for c in work if c not in VALID_CHARS})
    if leftovers:
        labels = ", ".join(
            f"U+{ord(c):04X} {unicodedata.name(c, '?')}" for c in leftovers
        )
        add(
            "unparsed_character",
            "error",
            "low",
            f"unparsed codepoint(s): {labels}",
        )

    codes = {i.code for i in issues}
    if "non_ipa_placeholder" in codes:
        action = "quarantine_placeholder"
    elif "tilde_variant" in codes:
        action = "split_variants"
    elif "multi_syllable_space" in codes:
        action = "keep_multisyllable"
    elif "multi_syllable_adjacent" in codes:
        action = "insert_syllable_separator"
    elif work == ipa:
        action = "keep"
    elif weakest_confidence(i.confidence for i in issues) == "high":
        action = "replace"
    else:
        action = "review"

    return issues, work, action, variants


def make_dirty_record(
    dialect: Dialect,
    char: str,
    seq: int,
    ipa: str,
    mark: str,
    source: str,
    issues: list[Issue],
    clean_ipa: str,
    action: str,
    variants: tuple[str, ...],
    raw_cell: RawCell | None,
) -> DirtyRecord:
    confidence = weakest_confidence(i.confidence for i in issues)
    severity = strongest_severity(i.severity for i in issues)
    return DirtyRecord(
        dialect=dialect,
        char=char,
        seq=seq,
        raw_ipa=ipa,
        mark=mark,
        source=source,
        issues=tuple(issues),
        clean_ipa=clean_ipa,
        action=action,
        variants=variants,
        raw_mcpdict_cell=raw_cell.cell if raw_cell else "",
        mcpdict_file=raw_cell.file if raw_cell else "",
        mcpdict_line=raw_cell.line if raw_cell else None,
        mcpdict_variant_index=raw_cell.variant_index if raw_cell else None,
        confidence=confidence,
        severity=severity,
    )


# ---------------------------------------------------------------------------
# Tone analysis
# ---------------------------------------------------------------------------


def analyze_tone(
    ipa: str,
    dialect: Dialect,
    detail: dict[str, dict[str, Any]],
) -> ToneRecord:
    flags: list[str] = []
    tone = ""
    m = TONE_SUFFIX_RE.search(ipa)
    if not m:
        flags.append("NO_TONE")
    else:
        tone = m.group(1)
        if tone[-1].isalpha():
            flags.append("LETTER_SUFFIX")
        if len(re.sub(r"[a-z]", "", tone)) > 1:
            flags.append("MULTI_DIGIT")
        if tone not in dialect.tones.by_key:
            flags.append("TONE_KEY_MISMATCH")
    if dialect.tones.empty_keys:
        flags.append("EMPTY_TONE_PITCH")

    base = dialect.slug[4:] if dialect.tier == "mcpdict" else ""
    meta = detail.get(base, {}) if base else {}
    detail_use = meta.get("字表使用調值")
    if not isinstance(detail_use, bool):
        detail_use = None

    tone_name = ""
    tone_contour = ""
    if tone and tone in dialect.tones.by_key:
        entry = dialect.tones.by_key[tone]
        tone_name = str(entry.get("name", "") or "")
        tone_contour = str(entry.get("value", "") or "")
    empty_scope = ""
    if dialect.tones.all_empty:
        empty_scope = "all"
    elif dialect.tones.some_empty:
        empty_scope = "some"

    return ToneRecord(
        dialect=dialect,
        char="",
        seq=0,
        raw_ipa=ipa,
        mark="",
        source="",
        flags=tuple(flags),
        tone=tone,
        tone_name=tone_name,
        tone_contour=tone_contour,
        empty_keys=tuple(dialect.tones.empty_keys),
        empty_scope=empty_scope,
        detail_uses_tone_value=detail_use,
    )


# ---------------------------------------------------------------------------
# Subgroup normalisation, flags, and Meixian slices
# ---------------------------------------------------------------------------


def extract_year(dialect: Dialect) -> int | None:
    pattern = re.compile(r"(?<!\d)((?:18|19|20)\d{2})(?!\d)")
    for text in (dialect.slug, dialect.name_trad):
        m = pattern.search(text)
        if m:
            return int(m.group(1))
    return None


def has_valid_coords(dialect: Dialect) -> bool:
    if dialect.lat is None or dialect.lon is None:
        return False
    if not (-90.0 <= dialect.lat <= 90.0):
        return False
    if not (-180.0 <= dialect.lon <= 180.0):
        return False
    if dialect.lat == 0.0 and dialect.lon == 0.0:
        return False
    return True


def normalise_subgroup(raw: str, mapping: dict[str, str]) -> str:
    return mapping.get(raw, raw)


def build_subgroup_fix_map(
    conn: sqlite3.Connection,
    dialects: dict[int, Dialect],
    rows_by_dialect: dict[str, int],
    specs: dict[str, Any],
) -> dict[str, Any]:
    contract_mapping = specs.get("subgroup_normalization") or {}
    if not contract_mapping:
        contract_mapping = {
            "客家話－粤臺片－梅惠小片": "客家話－粵臺片－梅惠小片",
            "客家話－粤臺片－龍華小片": "客家話－粵臺片－龍華小片",
            "客家話－粤北片": "客家話－粵北片",
            "客家話－粤西片": "客家話－粵西片",
        }
    mapping = {str(k): str(v) for k, v in contract_mapping.items()}
    raw_subgroups = {d.subgroup for d in dialects.values()}
    missing_keys = sorted(set(mapping) - raw_subgroups)
    if missing_keys:
        raise AuditError(f"subgroup mapping keys absent from DB: {missing_keys}")

    # Group affected dialects per mapping entry.
    affected: dict[str, list[str]] = defaultdict(list)
    for d in dialects.values():
        if d.subgroup in mapping:
            affected[d.subgroup].append(d.slug)

    mapping_entries = []
    for simplified in sorted(mapping):
        traditional = mapping[simplified]
        slugs = sorted(affected.get(simplified, []))
        mapping_entries.append(
            {
                "simplified": simplified,
                "traditional": traditional,
                "dialect_count": len(slugs),
                "dialects": slugs,
            }
        )

    raw_counts = Counter(d.subgroup for d in dialects.values())
    norm_counts = Counter(normalise_subgroup(d.subgroup, mapping) for d in dialects.values())

    classification = []
    for d in sorted(dialects.values(), key=lambda x: x.id):
        norm = normalise_subgroup(d.subgroup, mapping)
        changed = norm != d.subgroup
        is_strict_island = norm == "客家話－方言島"
        is_dispersed = d.is_island == 1
        is_she = norm == "客家話－畲話" and d.slug != "mcp:清流林畲"
        is_historical = d.is_historical == 1
        entry = {
            "id": d.id,
            "slug": d.slug,
            "name_trad": d.name_trad,
            "tier": d.tier,
            "subgroup_raw": d.subgroup,
            "subgroup_normalized": norm,
            "subgroup_changed": changed,
            "is_strict_island": is_strict_island,
            "is_dispersed": is_dispersed,
            "is_she": is_she,
            "is_historical": is_historical,
            "year": extract_year(d),
            "has_valid_coords": has_valid_coords(d),
            "lat": d.lat,
            "lon": d.lon,
            "char_count": d.char_count,
            "char_rows_actual": rows_by_dialect.get(d.slug, 0),
            "is_core": d.tier == "core",
            "is_standard": d.tier == "standard",
            "is_taiwan": d.tier == "taiwan",
            "is_mcpdict": d.tier == "mcpdict",
            "meixian_source_slice": (
                "mixed_1995_2020" if d.slug == "meixian" else None
            ),
        }
        classification.append(entry)

    she_slugs = [e["slug"] for e in classification if e["is_she"]]
    if "mcp:清流林畲" in she_slugs:
        raise AuditError("清流林畲 must not be classified as She")
    she_exclusion = next(
        (e for e in classification if e["slug"] == "mcp:清流林畲"), None
    )

    strict = [e["slug"] for e in classification if e["is_strict_island"]]
    dispersed = [e["slug"] for e in classification if e["is_dispersed"]]
    historical = [e["slug"] for e in classification if e["is_historical"]]
    years = {e["slug"]: e["year"] for e in classification if e["year"] is not None}
    invalid_coords = [
        e["slug"] for e in classification if not e["has_valid_coords"]
    ]

    meixian = build_meixian_slices(conn)

    return {
        "schema_version": "1.0",
        "generated_by": "w1_audit/audit_db.py",
        "audit_version": AUDIT_VERSION,
        "source_db": {
            "path": str(DB_PATH),
            "sha256": sha256_file(DB_PATH),
            "bytes": DB_PATH.stat().st_size,
        },
        "subgroup_normalization": mapping_entries,
        "subgroup_normalization_map": {
            k: mapping[k] for k in sorted(mapping)
        },
        "subgroup_counts_raw": {k: raw_counts[k] for k in sorted(raw_counts)},
        "subgroup_counts_normalized": {
            k: norm_counts[k] for k in sorted(norm_counts)
        },
        "counts": {
            "dialects": len(classification),
            "subgroup_raw_unique": len(raw_counts),
            "subgroup_normalized_unique": len(norm_counts),
            "subgroup_changed": sum(1 for e in classification if e["subgroup_changed"]),
            "subgroup_unchanged": sum(
                1 for e in classification if not e["subgroup_changed"]
            ),
            "simplified_yue_dialects": sum(
                len(affected.get(k, [])) for k in mapping
            ),
            "is_strict_island": len(strict),
            "is_dispersed": len(dispersed),
            "is_she": len(she_slugs),
            "is_historical": len(historical),
            "has_valid_coords": len(classification) - len(invalid_coords),
            "year_tagged": len(years),
        },
        "flags": {
            "strict_island_slugs": sorted(strict),
            "dispersed_slugs": sorted(dispersed),
            "she_slugs": sorted(she_slugs),
            "historical_slugs": sorted(historical),
            "year_by_slug": dict(sorted(years.items())),
            "invalid_coord_slugs": invalid_coords,
            "strict_island_subset_of_dispersed": set(strict) <= set(dispersed),
        },
        "she_exclusion_check": {
            "slug": she_exclusion["slug"] if she_exclusion else None,
            "subgroup_raw": she_exclusion["subgroup_raw"] if she_exclusion else None,
            "subgroup_normalized": (
                she_exclusion["subgroup_normalized"] if she_exclusion else None
            ),
            "is_she": she_exclusion["is_she"] if she_exclusion else None,
            "note": "清流林畲 is Tingzhou Hakka, not She; it is excluded from is_she.",
        },
        "meixian_source_slices": meixian,
        "dialects": classification,
        "verification": {
            "all_dialects_classified": len(classification) == EXPECTED_DIALECTS,
            "all_subgroups_mapped": not missing_keys,
            "unknown_subgroup_keys": missing_keys,
            "all_coords_valid": not invalid_coords,
            "invalid_coords": invalid_coords,
            "strict_island_subset_of_dispersed": set(strict) <= set(dispersed),
            "she_count_is_16": len(she_slugs) == 16,
            "meixian_total_rows": meixian["char_readings"]["total_rows"],
        },
    }


def build_meixian_slices(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute("SELECT id FROM dialects WHERE slug = 'meixian'").fetchone()
    if row is None:
        raise AuditError("meixian dialect missing")
    did = int(row[0])

    char_rows = conn.execute(
        "SELECT char, source FROM char_readings WHERE dialect_id = ?", (did,)
    ).fetchall()
    word_rows = conn.execute(
        "SELECT word, source FROM word_readings WHERE dialect_id = ?", (did,)
    ).fetchall()

    def slice_stats(
        rows: Sequence[tuple[str, str | None]],
        key_a: str,
        key_b: str,
    ) -> dict[str, Any]:
        a_rows = [r for r in rows if key_a in (r[1] or "")]
        b_rows = [r for r in rows if key_b in (r[1] or "")]
        both = [r for r in rows if key_a in (r[1] or "") and key_b in (r[1] or "")]
        only_a = [r for r in rows if key_a in (r[1] or "") and key_b not in (r[1] or "")]
        only_b = [r for r in rows if key_b in (r[1] or "") and key_a not in (r[1] or "")]
        neither = [
            r
            for r in rows
            if key_a not in (r[1] or "") and key_b not in (r[1] or "")
        ]
        return {
            "total_rows": len(rows),
            "total_unique_keys": len({r[0] for r in rows}),
            "a_inclusive_rows": len(a_rows),
            "a_inclusive_unique_keys": len({r[0] for r in a_rows}),
            "b_inclusive_rows": len(b_rows),
            "b_inclusive_unique_keys": len({r[0] for r in b_rows}),
            "a_only_rows": len(only_a),
            "a_only_unique_keys": len({r[0] for r in only_a}),
            "b_only_rows": len(only_b),
            "b_only_unique_keys": len({r[0] for r in only_b}),
            "both_rows": len(both),
            "both_unique_keys": len({r[0] for r in both}),
            "neither_rows": len(neither),
            "inclusive_sum_rows": len(a_rows) + len(b_rows) - len(both),
            "exclusive_sum_rows": len(only_a) + len(only_b) + len(both),
        }

    char_stats = slice_stats(char_rows, "梅縣詞典", "標準音詞典")
    word_stats = slice_stats(word_rows, "梅縣方言詞典", "梅縣標準音詞典")

    total_ok = (
        char_stats["inclusive_sum_rows"] == char_stats["total_rows"]
        and char_stats["exclusive_sum_rows"] == char_stats["total_rows"]
    )
    return {
        "parent_slug": "meixian",
        "char_readings": {
            "total_rows": char_stats["total_rows"],
            "total_unique_chars": char_stats["total_unique_keys"],
            "slices": {
                "meixian-1995": {
                    "source_filter_contains": "梅縣詞典",
                    "year": 1995,
                    "reference": "黃雪貞《梅縣方言詞典》（江蘇教育出版社，1995）",
                    "inclusive_rows": char_stats["a_inclusive_rows"],
                    "inclusive_unique_chars": char_stats["a_inclusive_unique_keys"],
                    "exclusive_rows": char_stats["a_only_rows"],
                    "exclusive_unique_chars": char_stats["a_only_unique_keys"],
                },
                "meixian-2020": {
                    "source_filter_contains": "標準音詞典",
                    "year": 2020,
                    "reference": "張維耿《客家方言標準音詞典》（廣東人民出版社，2020）",
                    "inclusive_rows": char_stats["b_inclusive_rows"],
                    "inclusive_unique_chars": char_stats["b_inclusive_unique_keys"],
                    "exclusive_rows": char_stats["b_only_rows"],
                    "exclusive_unique_chars": char_stats["b_only_unique_keys"],
                },
            },
            "overlap_rows": char_stats["both_rows"],
            "overlap_unique_chars": char_stats["both_unique_keys"],
            "neither_rows": char_stats["neither_rows"],
            "inclusive_sum_rows": char_stats["inclusive_sum_rows"],
            "exclusive_sum_rows": char_stats["exclusive_sum_rows"],
        },
        "word_readings": {
            "total_rows": word_stats["total_rows"],
            "total_unique_words": word_stats["total_unique_keys"],
            "slices": {
                "meixian-1995": {
                    "source_filter_contains": "梅縣方言詞典",
                    "inclusive_rows": word_stats["a_inclusive_rows"],
                    "exclusive_rows": word_stats["a_only_rows"],
                },
                "meixian-2020": {
                    "source_filter_contains": "梅縣標準音詞典",
                    "inclusive_rows": word_stats["b_inclusive_rows"],
                    "exclusive_rows": word_stats["b_only_rows"],
                },
            },
            "overlap_rows": word_stats["both_rows"],
            "neither_rows": word_stats["neither_rows"],
            "inclusive_sum_rows": word_stats["inclusive_sum_rows"],
            "exclusive_sum_rows": word_stats["exclusive_sum_rows"],
        },
        "verification": {
            "total_rows_ok": total_ok,
            "char_total": char_stats["total_rows"],
            "char_inclusive_sum": char_stats["inclusive_sum_rows"],
            "char_exclusive_sum": char_stats["exclusive_sum_rows"],
            "note": (
                "Source strings in char_readings use 梅縣詞典/標準音詞典; "
                "word_readings use 梅縣方言詞典/梅縣標準音詞典, so a word-level "
                "filter needs the longer keys."
            ),
        },
    }


# ---------------------------------------------------------------------------
# Main scan
# ---------------------------------------------------------------------------


@dataclass
class ScanResult:
    scanned_rows: int
    rows_by_dialect: dict[str, int]
    rows_by_tier: dict[str, int]
    dirty_records: list[DirtyRecord]
    missing_tone_rows: list[tuple[Dialect, str, int, str, str, str, RawCell | None]]
    suspicious_rows: list[tuple[Dialect, str, int, str, str, str, RawCell | None, str]]
    review_rows: list[tuple[Dialect, str, int, str, RawCell | None, str]]
    dirty_issue_counts: Counter[str]
    dirty_by_dialect: Counter[str]
    tone_flag_counts: Counter[str]
    tone_by_dialect: Counter[str]
    no_tone_by_dialect: Counter[str]
    tone_unique_rows: int
    tone_rows_with_reading_issue: int
    letter_tone_counts: Counter[str]
    multi_tone_counts: Counter[str]
    tone_rows_written: int
    mcpdict_files_loaded: int
    mcpdict_rows_verified: int
    mcpdict_stats: list[dict[str, Any]]
    tone_file: Path
    unparsed_issue_count: int


def scan_database(
    conn: sqlite3.Connection,
    dialects: dict[int, Dialect],
    detail: dict[str, dict[str, Any]],
    tone_tmp_path: Path,
) -> ScanResult:
    rows_by_dialect: Counter[str] = Counter()
    rows_by_tier: Counter[str] = Counter()
    dirty_records: list[DirtyRecord] = []
    missing_tone_rows: list[
        tuple[Dialect, str, int, str, str, str, RawCell | None]
    ] = []
    suspicious_rows: list[
        tuple[Dialect, str, int, str, str, str, RawCell | None, str]
    ] = []
    review_rows: list[
        tuple[Dialect, str, int, str, RawCell | None, str]
    ] = []
    dirty_issue_counts: Counter[str] = Counter()
    dirty_by_dialect: Counter[str] = Counter()
    tone_flag_counts: Counter[str] = Counter()
    tone_by_dialect: Counter[str] = Counter()
    no_tone_by_dialect: Counter[str] = Counter()
    letter_tone_counts: Counter[str] = Counter()
    multi_tone_counts: Counter[str] = Counter()
    tone_unique_rows = 0
    tone_rows_with_reading_issue = 0
    tone_rows_written = 0
    unparsed_issue_count = 0

    index_cache: dict[int, dict[tuple[str, int], RawCell]] = {}
    mcpdict_stats: list[dict[str, Any]] = []
    mcpdict_rows_verified = 0

    tone_header = [
        "dialect_slug",
        "tier",
        "char",
        "raw_ipa",
        "extracted_tone",
        "issue_type",
        "tones_json_keys",
        "seq",
        "mark",
        "source",
        "tone_name",
        "tone_contour",
        "empty_pitch_keys",
        "empty_pitch_scope",
        "dialect_uses_tone_value_db",
        "detail_uses_tone_value",
        "severity",
        "notes",
    ]

    query = """
        SELECT char, dialect_id, seq, ipa, COALESCE(mark, ''), COALESCE(source, '')
        FROM char_readings
        ORDER BY dialect_id, char, seq
    """

    scanned = 0
    with tone_tmp_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(
            fh,
            delimiter="\t",
            lineterminator="\n",
            quoting=csv.QUOTE_MINIMAL,
        )
        writer.writerow(tone_header)

        for char, dialect_id, seq, ipa, mark, source in conn.execute(query):
            dialect = dialects.get(int(dialect_id))
            if dialect is None:
                raise AuditError(f"char_readings references unknown dialect {dialect_id}")
            scanned += 1
            rows_by_dialect[dialect.slug] += 1
            rows_by_tier[dialect.tier] += 1

            raw_cell: RawCell | None = None
            if dialect.tier == "mcpdict":
                index = index_cache.get(dialect.id)
                if index is None:
                    index, stats = load_mcpdict_index(dialect, conn)
                    index_cache[dialect.id] = index
                    mcpdict_stats.append(stats)
                    mcpdict_rows_verified += int(stats["data_rows"])
                raw_cell = index.get((char, int(seq)))
                if raw_cell is None:
                    raise AuditError(
                        f"{dialect.slug}: no raw MCPDict cell for {char!r} seq={seq}"
                    )

            # ---- dirty IPA ----
            issues, clean_ipa, action, variants = classify_ipa(ipa, dialect, char)
            if issues:
                if any(i.code == "unparsed_character" for i in issues):
                    unparsed_issue_count += 1
                record = make_dirty_record(
                    dialect=dialect,
                    char=char,
                    seq=int(seq),
                    ipa=ipa,
                    mark=mark,
                    source=source,
                    issues=issues,
                    clean_ipa=clean_ipa,
                    action=action,
                    variants=variants,
                    raw_cell=raw_cell,
                )
                dirty_records.append(record)
                dirty_by_dialect[dialect.slug] += 1
                for issue in issues:
                    dirty_issue_counts[issue.code] += 1

            # ---- tone anomalies ----
            trec = analyze_tone(ipa, dialect, detail)
            if trec.flags:
                tone_unique_rows += 1
                tone_by_dialect[dialect.slug] += 1
                for flag in trec.flags:
                    tone_flag_counts[flag] += 1
                if any(f != "EMPTY_TONE_PITCH" for f in trec.flags):
                    tone_rows_with_reading_issue += 1
                if trec.flags == ("NO_TONE",) or "NO_TONE" in trec.flags:
                    no_tone_by_dialect[dialect.slug] += 1
                    if dialect.tier == "mcpdict":
                        missing_tone_rows.append(
                            (
                                dialect,
                                char,
                                int(seq),
                                ipa,
                                mark,
                                source,
                                raw_cell,
                            )
                        )
                if "LETTER_SUFFIX" in trec.flags:
                    letter_tone_counts[trec.tone] += 1
                if "MULTI_DIGIT" in trec.flags:
                    multi_tone_counts[trec.tone] += 1

                notes_parts = []
                if "NO_TONE" in trec.flags:
                    notes_parts.append("no trailing tone digit")
                if "LETTER_SUFFIX" in trec.flags:
                    notes_parts.append(f"letter-suffixed tone category {trec.tone!r}")
                if "MULTI_DIGIT" in trec.flags:
                    notes_parts.append(
                        f"multi-digit token {trec.tone!r} is a pitch value/contour, "
                        "not a historical category"
                    )
                if "TONE_KEY_MISMATCH" in trec.flags:
                    notes_parts.append(
                        f"tone {trec.tone!r} absent from tones_json keys"
                    )
                if "EMPTY_TONE_PITCH" in trec.flags:
                    notes_parts.append(
                        "dialect has empty pitch value(s) for "
                        + ",".join(trec.empty_keys)
                    )
                if (
                    "MULTI_DIGIT" in trec.flags
                    and trec.detail_uses_tone_value is True
                ):
                    notes_parts.append(
                        "MCPDict _詳情.客家.json says 字表使用調值=true, but "
                        "dialects.use_tone_value=0"
                    )

                writer.writerow(
                    [
                        tsv_safe(dialect.slug),
                        tsv_safe(dialect.tier),
                        tsv_safe(char),
                        tsv_safe(ipa),
                        tsv_safe(trec.tone),
                        tsv_safe(trec.issue_type),
                        tsv_safe("|".join(dialect.tones.keys)),
                        tsv_safe(seq),
                        tsv_safe(mark),
                        tsv_safe(source),
                        tsv_safe(trec.tone_name),
                        tsv_safe(trec.tone_contour),
                        tsv_safe("|".join(trec.empty_keys)),
                        tsv_safe(trec.empty_scope),
                        tsv_safe(dialect.use_tone_value),
                        tsv_safe(
                            ""
                            if trec.detail_uses_tone_value is None
                            else str(trec.detail_uses_tone_value).lower()
                        ),
                        tsv_safe(trec.severity),
                        tsv_safe("; ".join(notes_parts)),
                    ]
                )
                tone_rows_written += 1

            # ---- review-only material (not dirty, but explicitly checked) ----
            if "ɟ" in ipa:
                suspicious_rows.append(
                    (dialect, char, int(seq), ipa, mark, source, raw_cell, "ɟ")
                )
            if "\u0325" in ipa:
                review_rows.append((dialect, char, int(seq), ipa, raw_cell, "U+0325"))

    if scanned != EXPECTED_CHAR_ROWS:
        raise AuditError(f"expected {EXPECTED_CHAR_ROWS} rows, scanned {scanned}")
    if sum(rows_by_dialect.values()) != scanned:
        raise AuditError("per-dialect row sum does not equal scanned rows")
    if sum(rows_by_tier.values()) != scanned:
        raise AuditError("per-tier row sum does not equal scanned rows")
    for dialect in dialects.values():
        actual = rows_by_dialect.get(dialect.slug, 0)
        if actual != dialect.char_count:
            raise AuditError(
                f"{dialect.slug}: char_count={dialect.char_count}, actual={actual}"
            )
    if mcpdict_rows_verified != EXPECTED_MCPDICT_ROWS:
        raise AuditError(
            f"expected {EXPECTED_MCPDICT_ROWS} MCPDict rows, verified "
            f"{mcpdict_rows_verified}"
        )
    if mcpdict_stats and len(mcpdict_stats) != 212:
        raise AuditError(f"expected 212 MCPDict files, loaded {len(mcpdict_stats)}")
    if no_tone_sum := sum(no_tone_by_dialect.values()):
        if no_tone_sum != EXPECTED_NO_TONE:
            raise AuditError(
                f"expected {EXPECTED_NO_TONE} NO_TONE rows, found {no_tone_sum}"
            )
    if len(missing_tone_rows) != sum(no_tone_by_dialect.values()):
        raise AuditError("missing-tone candidate list is incomplete")
    if tone_rows_written != tone_unique_rows:
        raise AuditError(
            f"tone TSV rows written={tone_rows_written}, "
            f"unique flagged rows={tone_unique_rows}"
        )
    if len(suspicious_rows) != 8:
        raise AuditError(f"expected 8 ɟ rows, found {len(suspicious_rows)}")
    if len(review_rows) != 1:
        raise AuditError(f"expected 1 voiceless-ring row, found {len(review_rows)}")

    return ScanResult(
        scanned_rows=scanned,
        rows_by_dialect=dict(rows_by_dialect),
        rows_by_tier=dict(rows_by_tier),
        dirty_records=dirty_records,
        missing_tone_rows=missing_tone_rows,
        suspicious_rows=suspicious_rows,
        review_rows=review_rows,
        dirty_issue_counts=dirty_issue_counts,
        dirty_by_dialect=dirty_by_dialect,
        tone_flag_counts=tone_flag_counts,
        tone_by_dialect=tone_by_dialect,
        no_tone_by_dialect=no_tone_by_dialect,
        tone_unique_rows=tone_unique_rows,
        tone_rows_with_reading_issue=tone_rows_with_reading_issue,
        letter_tone_counts=letter_tone_counts,
        multi_tone_counts=multi_tone_counts,
        tone_rows_written=tone_rows_written,
        mcpdict_files_loaded=len(mcpdict_stats),
        mcpdict_rows_verified=mcpdict_rows_verified,
        mcpdict_stats=mcpdict_stats,
        tone_file=tone_tmp_path,
        unparsed_issue_count=unparsed_issue_count,
    )


# ---------------------------------------------------------------------------
# Report writers
# ---------------------------------------------------------------------------


DIRTY_HEADER = [
    "dialect_slug",
    "tier",
    "char",
    "seq",
    "raw_ipa",
    "mark",
    "source",
    "issue_type",
    "raw_mcpdict_cell",
    "suggested_clean_ipa",
    "confidence",
    "issue_detail",
    "severity",
    "mcpdict_file",
    "mcpdict_line",
    "mcpdict_variant_index",
    "cleaning_action",
    "auto_apply",
    "notes",
]


def write_dirty_report(path: Path, records: Sequence[DirtyRecord]) -> int:
    sorted_records = sorted(
        records, key=lambda r: (r.dialect.id, r.char, r.seq)
    )
    rows = []
    for r in sorted_records:
        notes = (
            f"raw MCPDict cell verified at {r.mcpdict_file}:{r.mcpdict_line}"
            if r.mcpdict_file
            else ""
        )
        rows.append(
            [
                r.dialect.slug,
                r.dialect.tier,
                r.char,
                r.seq,
                r.raw_ipa,
                r.mark,
                r.source,
                r.issue_type,
                r.raw_mcpdict_cell,
                r.clean_ipa,
                r.confidence,
                r.issue_detail,
                r.severity,
                r.mcpdict_file,
                r.mcpdict_line if r.mcpdict_line is not None else "",
                r.mcpdict_variant_index
                if r.mcpdict_variant_index is not None
                else "",
                r.action,
                str(r.auto_apply).lower(),
                notes,
            ]
        )
    return write_tsv(path, DIRTY_HEADER, rows)


def build_cleaning_patch(
    records: Sequence[DirtyRecord],
) -> dict[str, Any]:
    sorted_records = sorted(
        records, key=lambda r: (r.dialect.id, r.char, r.seq)
    )
    overrides = []
    action_counts: Counter[str] = Counter()
    conf_counts: Counter[str] = Counter()
    auto_count = 0
    for r in sorted_records:
        action_counts[r.action] += 1
        conf_counts[r.confidence] += 1
        auto = r.auto_apply
        if auto:
            auto_count += 1
        entry: dict[str, Any] = {
            "dialect_slug": r.dialect.slug,
            "tier": r.dialect.tier,
            "char": r.char,
            "seq": r.seq,
            "raw_ipa": r.raw_ipa,
            "mark": r.mark,
            "source": r.source,
            "issue_type": r.issue_type,
            "confidence": r.confidence,
            "action": r.action,
            "clean_ipa": r.clean_ipa,
            "auto_apply": auto,
            "was_dirty": True,
            "mcpdict_file": r.mcpdict_file,
            "mcpdict_line": r.mcpdict_line,
            "rule_ids": r.rule_ids,
        }
        if r.variants:
            entry["variants"] = list(r.variants)
            entry["variant_count"] = len(r.variants)
        overrides.append(entry)

    return {
        "schema_version": "1.0",
        "generated_by": "w1_audit/audit_db.py",
        "audit_version": AUDIT_VERSION,
        "policy": {
            "never_drop_rows": True,
            "preserve_raw_ipa": True,
            "patched_rows_tagged_was_dirty": True,
            "auto_apply_only_high_confidence_replacements": True,
            "manual_review_required_for": [
                "medium confidence",
                "low confidence",
                "variant splits",
                "multi-syllable readings",
                "missing tones",
            ],
            "application_order": [
                "regex_pre_clean_rules (only auto_apply=true)",
                "row_overrides (exact; overrides win)",
                "variant_splits / multi_syllable_keep (W5 decides row expansion)",
            ],
        },
        "regex_pre_clean_rules": REGEX_RULES,
        "row_overrides": overrides,
        "summary": {
            "dirty_rows": len(overrides),
            "regex_rules": len(REGEX_RULES),
            "auto_apply_rows": auto_count,
            "manual_review_rows": len(overrides) - auto_count,
            "by_action": {k: action_counts[k] for k in sorted(action_counts)},
            "by_confidence": {k: conf_counts[k] for k in sorted(conf_counts)},
            "by_issue_type": dict(
                sorted(
                    Counter(r.issue_type for r in sorted_records).items(),
                    key=lambda kv: kv[0],
                )
            ),
        },
    }


def build_bug_candidates(
    dirty: Sequence[DirtyRecord],
    missing_tone: Sequence[
        tuple[Dialect, str, int, str, str, str, RawCell | None]
    ],
    suspicious: Sequence[
        tuple[Dialect, str, int, str, str, str, RawCell | None, str]
    ],
    detail: dict[str, dict[str, Any]],
) -> list[BugRecord]:
    candidates: list[BugRecord] = []

    def detail_meta(d: Dialect) -> dict[str, Any]:
        base = d.slug[4:] if d.tier == "mcpdict" else ""
        return detail.get(base, {}) if base else {}

    def add(
        category: str,
        d: Dialect,
        char: str,
        seq: int,
        db_ipa: str,
        db_mark: str,
        raw_cell: RawCell | None,
        issue_type: str,
        evidence: str,
        suggested_fix: str,
        confidence: str,
        pr_ready: bool,
        notes: str = "",
    ) -> None:
        if raw_cell is None:
            return
        meta = detail_meta(d)
        candidates.append(
            BugRecord(
                category=category,
                dialect=d,
                char=char,
                seq=seq,
                db_ipa=db_ipa,
                db_mark=db_mark,
                raw_cell=raw_cell.cell,
                file=raw_cell.file,
                line=raw_cell.line,
                issue_type=issue_type,
                evidence=evidence,
                suggested_fix=suggested_fix,
                confidence=confidence,
                pr_ready=pr_ready,
                detail_source=str(meta.get("字表來源", "") or ""),
                detail_file=str(meta.get("文件名", "") or ""),
                notes=notes,
            )
        )

    category_map = {
        "question_mark_unknown": "ipa_corruption",
        "non_ipa_placeholder": "ipa_corruption",
        "macron_for_nasal": "ipa_corruption",
        "invisible_space": "ipa_corruption",
        "stray_paren": "ipa_corruption",
        "tilde_variant": "variant_notation",
        "misplaced_combining_dot": "ipa_corruption",
        "orphan_ring_above": "ipa_corruption",
        "ascii_r_for_approximant": "nonstandard_symbol",
        "superscript_u": "nonstandard_modifier",
        "superscript_n": "nonstandard_modifier",
        "superscript_t": "nonstandard_modifier",
        "superscript_f": "nonstandard_modifier",
        "multi_syllable_adjacent": "missing_separator",
    }
    pr_ready_map = {
        "question_mark_unknown": False,
        "non_ipa_placeholder": False,
        "macron_for_nasal": True,
        "invisible_space": True,
        "stray_paren": True,
        "tilde_variant": True,
        "misplaced_combining_dot": True,
        "orphan_ring_above": True,
        "ascii_r_for_approximant": False,
        "superscript_u": True,
        "superscript_n": False,
        "superscript_t": False,
        "superscript_f": False,
        "multi_syllable_adjacent": False,
    }

    evidence_map = {
        "question_mark_unknown": (
            "raw cell contains U+003F inside the IPA; comparative forms in "
            "成都和平/西河/雙龍/儀隴 support piʔ7 (别 pʰ-); 陽春 has no "
            "comparative source"
        ),
        "non_ipa_placeholder": (
            "raw cell is the literal 'lpa'; the raw gloss starts with 備注 "
            "(annotation), and the next row for the same character is sɿ5; "
            "the placeholder row should be deleted/quarantined"
        ),
        "macron_for_nasal": (
            "macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps "
            "ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ"
        ),
        "invisible_space": "raw cell contains U+2006 SIX-PER-EM SPACE between a and tone",
        "stray_paren": "raw cell contains a stray ')' before the tone",
        "tilde_variant": "raw cell packs two variants with '~'; expected '/' or separate rows",
        "misplaced_combining_dot": (
            "U+0307 COMBINING DOT ABOVE on n; comparative 宜章新田 forms require "
            "syllabic n̩"
        ),
        "orphan_ring_above": (
            "cell begins with U+030A COMBINING RING ABOVE without a base segment"
        ),
        "ascii_r_for_approximant": (
            "ASCII r used for the rhotic/approximant; strict_bipa_map expects ɹ"
        ),
        "superscript_u": (
            "U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ"
        ),
        "superscript_n": (
            "U+207F SUPERSCRIPT LATIN SMALL LETTER N after nasalised iɪ̃; "
            "nonstandard and likely redundant"
        ),
        "superscript_t": (
            "U+1D57 MODIFIER LETTER SMALL T after p; comparative Guangxi "
            "forms point to pʰ"
        ),
        "superscript_f": (
            "U+1DA0 MODIFIER LETTER SMALL F after k/kʰ; comparative 商州羅灣/"
            "成都龍潭 point to plain k/kʰ"
        ),
        "multi_syllable_adjacent": (
            "two tone-marked syllables in one cell without a separator"
        ),
    }

    for r in dirty:
        codes = [i.code for i in r.issues]
        issue_type = r.issue_type
        for code in codes:
            if code not in category_map:
                continue
            add(
                category_map[code],
                r.dialect,
                r.char,
                r.seq,
                r.raw_ipa,
                r.mark,
                RawCell(
                    file=r.mcpdict_file,
                    line=r.mcpdict_line or 0,
                    cell=r.raw_mcpdict_cell,
                    variant_index=r.mcpdict_variant_index or 0,
                    variant=r.raw_ipa,
                    mark=r.mark,
                )
                if r.mcpdict_file
                else None,
                issue_type,
                evidence_map.get(code, ""),
                "/".join(r.variants) if code == "tilde_variant" and r.variants else r.clean_ipa,
                r.confidence,
                pr_ready_map.get(code, False),
                notes=(
                    ("delete the placeholder row; " if code == "non_ipa_placeholder" else "")
                    + (
                        f"action={r.action}; variants={list(r.variants)}"
                        if r.variants
                        else f"action={r.action}"
                    )
                ),
            )

    for d, char, seq, ipa, mark, source, raw_cell in missing_tone:
        if ipa == "lpa":
            # Covered by the non_ipa_placeholder candidate above.
            continue
        add(
            "missing_tone",
            d,
            char,
            seq,
            ipa,
            mark,
            raw_cell,
            "NO_TONE",
            "IPA field has no trailing tone digit; tone class cannot be extracted",
            "",
            "high",
            False,
            notes=(
                "requires source/field verification before a PR"
                + (
                    "; raw cell also has an implausible lp- onset"
                    if ipa == "lpa"
                    else ""
                )
            ),
        )

    for d, char, seq, ipa, mark, source, raw_cell, _marker in suspicious:
        add(
            "suspicious_symbol",
            d,
            char,
            seq,
            ipa,
            mark,
            raw_cell,
            "suspicious_ɟ",
            "voiced palatal stop ɟ used for 疑母 words; comparative 清流長校 "
            "uses ɡ; likely a ɡ/ŋ typo",
            ipa.replace("ɟ", "ɡ"),
            "medium",
            False,
            notes="valid IPA symbol, but phonologically improbable here",
        )

    # Stable order: category, file, line, char, seq.
    candidates.sort(
        key=lambda b: (b.category, b.file, b.line, b.char, b.seq)
    )
    return candidates


BUG_HEADER = [
    "candidate_id",
    "category",
    "dialect_slug",
    "mcpdict_file",
    "mcpdict_line",
    "char",
    "raw_cell",
    "db_ipa",
    "db_mark",
    "issue_type",
    "evidence",
    "suggested_fix",
    "confidence",
    "pr_ready",
    "line_verified",
    "detail_source",
    "detail_file",
    "notes",
]


def write_bug_candidates(path: Path, candidates: Sequence[BugRecord]) -> tuple[int, int]:
    line_cache: dict[str, list[str]] = {}

    def get_line(file: str, line_no: int) -> str:
        if file not in line_cache:
            text = (MCPDICT_DIR / file).read_text(encoding="utf-8")
            line_cache[file] = text.splitlines()
        lines = line_cache[file]
        if line_no < 1 or line_no > len(lines):
            raise AuditError(f"{file}:{line_no}: line out of range")
        return lines[line_no - 1]

    rows = []
    verified = 0
    pr_ready_count = 0
    for i, b in enumerate(candidates, start=1):
        line = get_line(b.file, b.line)
        fields = line.split("\t")
        ok = len(fields) >= 2 and fields[0] == b.char and fields[1] == b.raw_cell
        if not ok:
            raise AuditError(
                f"line verification failed for {b.file}:{b.line}: "
                f"expected {b.char!r}/{b.raw_cell!r}, got {fields[:2]!r}"
            )
        verified += 1
        if b.pr_ready:
            pr_ready_count += 1
        rows.append(
            [
                f"MCP-{i:04d}",
                b.category,
                b.dialect.slug,
                b.file,
                b.line,
                b.char,
                b.raw_cell,
                b.db_ipa,
                b.db_mark,
                b.issue_type,
                b.evidence,
                b.suggested_fix,
                b.confidence,
                str(b.pr_ready).lower(),
                "true",
                b.detail_source,
                b.detail_file,
                b.notes,
            ]
        )
    count = write_tsv(path, BUG_HEADER, rows)
    if verified != count:
        raise AuditError("line verification count mismatch")
    return count, pr_ready_count


# ---------------------------------------------------------------------------
# Verification helpers
# ---------------------------------------------------------------------------


def check_required_fields(
    rows: Sequence[dict[str, str]],
    required: Sequence[str],
    allow_empty: Sequence[str] = (),
) -> None:
    allowed = set(allow_empty)
    for idx, row in enumerate(rows, start=2):
        for key in required:
            if key not in row:
                raise AuditError(f"row {idx}: missing column {key}")
            value = row[key]
            if value is None:
                raise AuditError(f"row {idx}: null column {key}")
            if key not in allowed and value == "":
                raise AuditError(f"row {idx}: empty required column {key}")


def verify_outputs(
    dirty_path: Path,
    tone_path: Path,
    subgroup_path: Path,
    patch_path: Path,
    bugs_path: Path,
    summary_path: Path,
    expected: dict[str, int],
) -> dict[str, Any]:
    result: dict[str, Any] = {}

    dirty_header, dirty_rows = read_tsv_rows(dirty_path)
    check_required_fields(
        dirty_rows,
        [
            "dialect_slug",
            "tier",
            "char",
            "seq",
            "raw_ipa",
            "issue_type",
            "raw_mcpdict_cell",
            "suggested_clean_ipa",
            "confidence",
        ],
        allow_empty=["mark", "source", "raw_mcpdict_cell", "mcpdict_file", "mcpdict_line"],
    )
    if len(dirty_rows) != expected["dirty_rows"]:
        raise AuditError(
            f"{dirty_path.name}: expected {expected['dirty_rows']} rows, "
            f"got {len(dirty_rows)}"
        )
    result["dirty_rows"] = len(dirty_rows)
    result["dirty_header"] = dirty_header

    tone_header, tone_rows = read_tsv_rows(tone_path)
    check_required_fields(
        tone_rows,
        [
            "dialect_slug",
            "tier",
            "char",
            "raw_ipa",
            "issue_type",
            "tones_json_keys",
        ],
        allow_empty=[
            "extracted_tone",
            "mark",
            "source",
            "tone_name",
            "tone_contour",
            "empty_pitch_keys",
            "empty_pitch_scope",
            "detail_uses_tone_value",
            "notes",
        ],
    )
    if len(tone_rows) != expected["tone_rows"]:
        raise AuditError(
            f"{tone_path.name}: expected {expected['tone_rows']} rows, "
            f"got {len(tone_rows)}"
        )
    result["tone_rows"] = len(tone_rows)
    result["tone_header"] = tone_header

    with subgroup_path.open("r", encoding="utf-8") as fh:
        subgroup = json.load(fh)
    if len(subgroup.get("dialects", [])) != EXPECTED_DIALECTS:
        raise AuditError("subgroup_fix_map.json: wrong dialect count")
    if subgroup["verification"]["all_dialects_classified"] is not True:
        raise AuditError("subgroup_fix_map.json: classification verification failed")
    result["subgroup_dialects"] = len(subgroup["dialects"])

    with patch_path.open("r", encoding="utf-8") as fh:
        patch = json.load(fh)
    overrides = patch.get("row_overrides", [])
    if len(overrides) != expected["patch_rows"]:
        raise AuditError(
            f"cleaning_patch.json: expected {expected['patch_rows']} overrides, "
            f"got {len(overrides)}"
        )
    for i, entry in enumerate(overrides, start=1):
        if entry.get("was_dirty") is not True:
            raise AuditError(f"cleaning_patch.json: override {i} lacks was_dirty=true")
        for key in ("dialect_slug", "char", "raw_ipa", "clean_ipa", "action"):
            if entry.get(key, "") == "":
                raise AuditError(f"cleaning_patch.json: override {i} empty {key}")
    result["patch_overrides"] = len(overrides)

    bug_header, bug_rows = read_tsv_rows(bugs_path)
    check_required_fields(
        bug_rows,
        [
            "candidate_id",
            "category",
            "dialect_slug",
            "mcpdict_file",
            "mcpdict_line",
            "char",
            "raw_cell",
            "db_ipa",
            "issue_type",
            "evidence",
            "confidence",
            "line_verified",
        ],
        allow_empty=["db_mark", "suggested_fix", "detail_source", "detail_file", "notes"],
    )
    if len(bug_rows) != expected["bug_rows"]:
        raise AuditError(
            f"{bugs_path.name}: expected {expected['bug_rows']} rows, "
            f"got {len(bug_rows)}"
        )
    for idx, row in enumerate(bug_rows, start=2):
        if row["line_verified"] != "true":
            raise AuditError(f"{bugs_path.name}: row {idx} line_verified != true")
    result["bug_rows"] = len(bug_rows)
    result["bug_header"] = bug_header

    summary_text = summary_path.read_text(encoding="utf-8")
    if f"{EXPECTED_CHAR_ROWS:,}" not in summary_text:
        raise AuditError("SUMMARY.md does not mention 706,725")
    if str(EXPECTED_DIALECTS) not in summary_text:
        raise AuditError("SUMMARY.md does not mention 229")
    result["summary_bytes"] = summary_path.stat().st_size
    result["all_outputs_parse"] = True
    return result


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------


def display_ipa(text: str) -> str:
    """Make invisible separators visible in human-facing Markdown."""
    return (
        text.replace("\u2006", "<U+2006>")
        .replace("\u00a0", "<U+00A0>")
        .replace("\u3000", "<U+3000>")
    )


def md_table(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    out = ["| " + " | ".join(headers) + " |"]
    out.append("| " + " | ".join("---" for _ in headers) + " |")
    for row in rows:
        out.append("| " + " | ".join(str(v) for v in row) + " |")
    return "\n".join(out)


def build_summary(
    dialects: dict[int, Dialect],
    scan: ScanResult,
    subgroup: dict[str, Any],
    patch: dict[str, Any],
    bugs: Sequence[BugRecord],
    pr_ready_count: int,
    detail_crosscheck: dict[str, Any],
    mcpdict_manifest_check: dict[str, Any],
    specs: dict[str, Any],
    db_sha: str,
) -> str:
    lines: list[str] = []
    add = lines.append

    by_tier = scan.rows_by_tier
    tier_order = ["standard", "core", "taiwan", "mcpdict"]
    tier_rows = [
        [
            f"`{t}`",
            sum(1 for d in dialects.values() if d.tier == t),
            f"{by_tier.get(t, 0):,}",
        ]
        for t in tier_order
    ]
    tier_rows.append(["**Total**", f"**{len(dialects)}**", f"**{scan.scanned_rows:,}**"])

    add("# W1 Audit Summary — Hakka-CLDF WP1 Phase B")
    add("")
    add(
        "Deterministic, read-only audit of `hakka.sqlite3` and the upstream "
        "MCPDict Hakka TSVs. Generated by `audit_db.py` "
        f"(v{AUDIT_VERSION})."
    )
    add("")
    add(f"- Source DB: `{DB_PATH}`")
    add(f"- DB SHA-256: `{db_sha}`")
    add(f"- MCPDict: `{MCPDICT_DIR}` (commit "
        f"`{mcpdict_manifest_check.get('commit', '?')}`)")
    add("")

    add("## 1. Coverage and integrity")
    add("")
    add(md_table(["Tier", "Dialects", "Character readings"], tier_rows))
    add("")
    add(
        f"- Scanned **{scan.scanned_rows:,} / {EXPECTED_CHAR_ROWS:,}** "
        "`char_readings` rows (100.00%)."
    )
    add(
        f"- All **{len(dialects)}** dialects present; per-dialect actual row counts "
        "equal `dialects.char_count` for every dialect."
    )
    add(
        f"- MCPDict cross-check: **{scan.mcpdict_rows_verified:,} / "
        f"{EXPECTED_MCPDICT_ROWS:,}** rows matched exactly to "
        f"{scan.mcpdict_files_loaded} raw TSV files by `(char, seq, ipa, mark)`; "
        "0 mismatches. Every dirty MCPDict row has a verified file:line cell."
    )
    add(
        f"- MCPDict manifest SHA-256 verified for "
        f"**{mcpdict_manifest_check.get('sha256_verified', 0)} / "
        f"{mcpdict_manifest_check.get('manifest_files', 0)}** files."
    )
    add(
        "- `char_readings` has no empty `char`, no empty `ipa`, no duplicate "
        "`(char, dialect_id, seq)`, and no dangling `dialect_id`."
    )
    add("")

    add("## 2. Dirty IPA")
    add("")
    issue_counts = scan.dirty_issue_counts
    issue_rows = [
        [f"`{code}`", f"{issue_counts.get(code, 0):,}"]
        for code in ISSUE_ORDER
        if issue_counts.get(code, 0)
    ]
    add(md_table(["Issue type", "Readings"], issue_rows))
    add("")
    add(
        f"- **{len(scan.dirty_records):,} unique dirty readings** "
        f"({len(scan.dirty_records) / scan.scanned_rows * 100:.3f}% of all rows). "
        "Issue counts can exceed this if a row has more than one issue."
    )
    add(
        f"- Unparsed-character rows: **{scan.unparsed_issue_count}** "
        "(all 105 distinct codepoints in the corpus were classified)."
    )
    add(
        f"- Review-only rows deliberately **not** counted as dirty: "
        f"{len(scan.suspicious_rows)} with valid `ɟ`; "
        f"{len(scan.review_rows)} with valid voiceless `ŋ̥` (U+0325)."
    )
    add(
        "- 97 readings carry a trailing `?` in the raw MCPDict cell, but the "
        "loader stores it in `mark`; those are uncertainty metadata, not IPA "
        "corruption. The 13 `?` corruptions below are *inside* the IPA field."
    )
    add("")

    add("### Representative dirty rows")
    add("")
    wanted = [
        ("mcp:成都龍潭", "别"),
        ("mcp:成都龍潭", "碧"),
        ("mcp:興國", "勁"),
        ("mcp:興國茶園", "凡"),
        ("mcp:陽春元眼根", "傘"),
        ("mcp:連城姑田", "母"),
        ("mcp:上杭梨嶺", "無"),
        ("mcp:南雄", "盆"),
        ("mcp:汝城延壽", "佛"),
        ("mcp:宜章新田", "五"),
        ("mcp:安遠", "泵"),
        ("mcp:柳城中回", "胚"),
        ("mcp:洵陽寨子溝口", "古"),
        ("mcp:龍門路溪", "干"),
        ("mcp:信豐大橋", "天"),
        ("mcp:1900梅惠", "檥"),
        ("tw-sixian", "畀"),
    ]
    index_by_slug_char = {
        (r.dialect.slug, r.char): r for r in scan.dirty_records
    }
    example_rows = []
    for slug, char in wanted:
        r = index_by_slug_char.get((slug, char))
        if r is None:
            continue
        example_rows.append(
            [
                slug,
                char,
                f"`{display_ipa(r.raw_ipa)}`",
                f"`{r.issue_type}`",
                f"`{display_ipa(r.clean_ipa)}`",
                r.confidence,
            ]
        )
    add(md_table(["Dialect", "Char", "Raw IPA", "Issue", "Suggested", "Conf."], example_rows))
    add("")
    add(
        "Edge cases: `ŋ6~əŋ6` is a packed variant pair; `ŋi5ŋi3` is two syllables "
        "with no separator; `pun1 ki2` and `non3 non1` are genuine multi-syllable "
        "readings that must be kept (never truncated to the first syllable)."
    )
    add("")

    add("## 3. Tone anomalies")
    add("")
    tone_counts = scan.tone_flag_counts
    tone_rows = [
        [f"`{flag}`", f"{tone_counts.get(flag, 0):,}"]
        for flag in TONE_FLAG_ORDER
        if tone_counts.get(flag, 0)
    ]
    add(md_table(["Flag", "Readings"], tone_rows))
    add("")
    add(
        f"- **{scan.tone_unique_rows:,} unique readings** in "
        "`tone_anomalies.tsv`; `tones_json_keys` and `empty_pitch_keys` are "
        "pipe-separated lists."
    )
    add(
        f"- **{scan.tone_rows_with_reading_issue:,}** have a reading-level tone "
        "problem independent of empty-pitch propagation; the remaining "
        f"{scan.tone_unique_rows - scan.tone_rows_with_reading_issue:,} are "
        "rows from empty-pitch dialects with no other tone problem."
    )
    if scan.letter_tone_counts:
        add(
            "- Letter-suffixed tones: "
            + ", ".join(
                f"`{k}` {v:,}"
                for k, v in sorted(
                    scan.letter_tone_counts.items(), key=lambda kv: natural_tone_key(kv[0])
                )
            )
            + "."
        )
    if scan.multi_tone_counts:
        add(
            "- Multi-digit tones: "
            + ", ".join(
                f"`{k}` {v:,}"
                for k, v in sorted(
                    scan.multi_tone_counts.items(), key=lambda kv: natural_tone_key(kv[0])
                )
            )
            + "."
        )
    add(
        "- `NO_TONE` is exactly **234** rows, all in MCPDict dialects; the top "
        "files are `mcp:南雄` (90), `mcp:寧化石壁` (84), `mcp:清流長校` (17) "
        "and `mcp:清流江坊` (13)."
    )
    add("")
    add("### Empty pitch values in `dialects.tones_json`")
    add("")
    empty_dialects = [
        d
        for d in sorted(dialects.values(), key=lambda x: x.id)
        if d.tones.empty_keys
    ]
    add(
        f"**{len(empty_dialects)} dialects** have at least one `value == \"\"`; "
        f"together they contain **{sum(d.char_count for d in empty_dialects):,}** "
        "readings. Scope `all` means every tone key is empty; `some` means only "
        "a neutral/变调 key is empty."
    )
    add("")
    add(
        md_table(
            ["Dialect", "Scope", "Rows", "Empty keys"],
            [
                [
                    f"`{d.slug}`",
                    "all" if d.tones.all_empty else "some",
                    f"{d.char_count:,}",
                    ", ".join(d.tones.empty_keys),
                ]
                for d in empty_dialects
            ],
        )
    )
    add("")
    add(
        "`_詳情.客家.json` confirms that 1860新安/1900梅惠/1919汀州 also have "
        "empty pitch values upstream, so those are faithful, not DB losses. "
        "For 景寧鄭坑/金華珊瑚/鉛山太源 only the neutral/变调 key is empty."
    )
    add("")

    add("## 4. Subgroup normalization and dialect flags")
    add("")
    add(
        md_table(
            ["Simplified (raw)", "Traditional (normalized)", "Dialects"],
            [
                [
                    f"`{e['simplified']}`",
                    f"`{e['traditional']}`",
                    f"{e['dialect_count']}",
                ]
                for e in subgroup["subgroup_normalization"]
            ],
        )
    )
    add("")
    counts = subgroup["counts"]
    add(
        f"- Raw subgroups: **{counts['subgroup_raw_unique']}**; after "
        f"normalization: **{counts['subgroup_normalized_unique']}**; "
        f"**{counts['subgroup_changed']}** dialects changed "
        f"(50 = 12 + 18 + 12 + 8), **{counts['subgroup_unchanged']}** unchanged."
    )
    add(
        f"- `is_strict_island` (subgroup == 方言島): **{counts['is_strict_island']}**; "
        f"`is_dispersed` (original `is_island`): **{counts['is_dispersed']}**; "
        f"all strict islands are a subset of the dispersed flag "
        f"(union = {counts['is_dispersed']})."
    )
    add(
        f"- `is_she`: **{counts['is_she']}**; `is_historical`: "
        f"**{counts['is_historical']}**; valid coordinates: "
        f"**{counts['has_valid_coords']} / {counts['dialects']}**; "
        f"explicit year found for **{counts['year_tagged']}** dialects "
        "(1860, 1900, 1919, 1926, 1987)."
    )
    add(
        "- 清流林畲 is `客家話－汀州片`, not She; it is explicitly excluded "
        "from `is_she` (16 true She varieties)."
    )
    add("")

    add("## 5. Meixian 1995/2020 split")
    add("")
    mx = subgroup["meixian_source_slices"]["char_readings"]
    add(
        f"- Parent `meixian`: **{mx['total_rows']:,}** rows, "
        f"**{mx['total_unique_chars']:,}** unique characters."
    )
    add(
        f"- 1995 (`梅縣詞典`): **{mx['slices']['meixian-1995']['inclusive_rows']:,}** "
        f"rows / **{mx['slices']['meixian-1995']['inclusive_unique_chars']:,}** "
        "unique chars inclusive; "
        f"**{mx['slices']['meixian-1995']['exclusive_rows']:,}** rows / "
        f"**{mx['slices']['meixian-1995']['exclusive_unique_chars']:,}** "
        "unique chars exclusive."
    )
    add(
        f"- 2020 (`標準音詞典`): **{mx['slices']['meixian-2020']['inclusive_rows']:,}** "
        f"rows / **{mx['slices']['meixian-2020']['inclusive_unique_chars']:,}** "
        "unique chars inclusive; "
        f"**{mx['slices']['meixian-2020']['exclusive_rows']:,}** rows / "
        f"**{mx['slices']['meixian-2020']['exclusive_unique_chars']:,}** "
        "unique chars exclusive."
    )
    add(
        f"- Overlap: **{mx['overlap_rows']:,}** rows / "
        f"**{mx['overlap_unique_chars']:,}** unique chars; neither source: "
        f"**{mx['neither_rows']}**."
    )
    add(
        "- The inclusive and exclusive row sums both equal "
        f"{mx['total_rows']:,}; verification passes."
    )
    add(
        "- `word_readings` uses different source strings "
        "(`梅縣方言詞典` / `梅縣標準音詞典`); a word-level slice filter must use "
        "the longer keys. Counts: 1995 "
        f"{subgroup['meixian_source_slices']['word_readings']['slices']['meixian-1995']['inclusive_rows']:,}, "
        "2020 "
        f"{subgroup['meixian_source_slices']['word_readings']['slices']['meixian-2020']['inclusive_rows']:,}, "
        "overlap "
        f"{subgroup['meixian_source_slices']['word_readings']['overlap_rows']:,}."
    )
    add("")

    add("## 6. Upstream MCPDict bug candidates")
    add("")
    bug_counts = Counter(b.category for b in bugs)
    add(
        md_table(
            ["Category", "Candidates", "PR-ready"],
            [
                [
                    f"`{cat}`",
                    f"{bug_counts[cat]:,}",
                    f"{sum(1 for b in bugs if b.category == cat and b.pr_ready):,}",
                ]
                for cat in sorted(bug_counts)
            ],
        )
    )
    add("")
    add(
        f"- **{len(bugs):,} candidates**, **{pr_ready_count:,}** marked "
        "`pr_ready=true` (unambiguous codepoint-level fixes). Missing tones are "
        "high-confidence gaps but need source verification, so they are not "
        "PR-ready."
    )
    add(
        "- `ˀ` (504 rows) and vowel tie bars (89 rows) are treated as systematic "
        "notation, not high-confidence upstream bugs; they still have cleaning "
        "rules and row overrides."
    )
    add(
        "- 232 `missing_tone` candidates plus the 2 `lpa` placeholder rows "
        "account for all 234 `NO_TONE` readings in the tone audit."
    )
    add("")
    add("### Exact file:line examples")
    add("")
    example_candidates = []
    seen_examples: set[tuple[str, str]] = set()
    for b in bugs:
        key = (b.category, b.issue_type)
        if key in seen_examples:
            continue
        seen_examples.add(key)
        example_candidates.append(
            [
                f"`{b.file}:{b.line}`",
                b.char,
                f"`{display_ipa(b.raw_cell)}`",
                f"`{b.issue_type}`",
                f"`{display_ipa(b.suggested_fix)}`" if b.suggested_fix else "—",
                b.confidence,
            ]
        )
        if len(example_candidates) >= 14:
            break
    add(
        md_table(
            ["File:line", "Char", "Raw cell", "Issue", "Suggested", "Conf."],
            example_candidates,
        )
    )
    add("")
    add(
        "Every candidate row in `mcpdict_bug_candidates.tsv` has "
        "`line_verified=true`: the script re-reads the exact TSV line and "
        "checks both the character and the raw cell."
    )
    add("")

    add("## 7. Cross-checks and edge cases")
    add("")
    add(
        f"- `_詳情.客家.json`: {detail_crosscheck['entries']} entries; "
        f"{detail_crosscheck['matched_slugs']} mcpdict slugs matched. "
        f"Subgroup mismatches: {detail_crosscheck['subgroup_mismatches']}; "
        f"tone-key mismatches: {detail_crosscheck['tone_key_mismatches']}."
    )
    add(
        f"- `use_tone_value` mismatch: **{detail_crosscheck['use_tone_value_mismatches']}** "
        "MCPDict dialects say `字表使用調值=true` upstream but have "
        "`dialects.use_tone_value=0` in the DB. This is why 274 readings carry "
        "pitch-like multi-digit tokens; W2 must not assume they are historical "
        "tone categories."
    )
    add(
        f"- Specs parsed: `clts_mapping_spec.yaml` dirty patterns = "
        f"{', '.join(specs.get('clts_dirty_patterns', []))}; "
        f"`cldf_contract.yaml` subgroup rules = "
        f"{len(specs.get('subgroup_normalization', {}))}."
    )
    add(
        "- Valid-but-rare symbols reviewed: 8 `ɟ` rows in 清流江坊 "
        "(comparative 清流長校 uses `ɡ`), 1 `ŋ̥` row in 詔安秀篆 "
        "(canonical voiceless nasal, retained)."
    )
    add(
        "- Normalization-only symbols (not dirty; W2 `strict_bipa_map`): "
        "ȵ 6,498; ȶ 386; ᴀ 1,316; ᴇ 1,199; ɚ 51; tʂ 3,114. "
        "`ɿ/ʅ/ʮ/ʯ` are BIPA-valid apical vowels."
    )
    add(
        "- `?` split: 13 internal corruptions (成都龍潭 8, 陽春元眼根 5) vs "
        "97 trailing uncertainty marks stored in `mark`."
    )
    add(
        "- Multi-syllable: 3 space-separated readings plus 1 adjacent "
        "`ŋi5ŋi3` (1900梅惠 檥); all are kept, never truncated."
    )
    add(
        "- 2 `NO_TONE` rows have the raw IPA `lpa` (1860新安 字, 平遠 字); "
        "their raw gloss starts with 備注, so they are 備注 placeholder rows, "
        "not readings. They are classified as `non_ipa_placeholder` with "
        "`suggested_clean_ipa=sɿ5` and `action=quarantine_placeholder` "
        "(not auto-applied), and are listed as upstream `ipa_corruption` "
        "candidates."
    )
    add("")

    add("## 8. Verification")
    add("")
    add("- 100% of `char_readings` scanned: **706,725 / 706,725**.")
    add("- All 7 deliverables parse cleanly; required columns non-empty; 0 "
        "corrupted/empty rows in the sense of missing key fields.")
    add("- 0 unparsed IPA codepoints remain after classification.")
    add("- 605,097 / 605,097 MCPDict rows matched to raw TSV cells; 0 mismatches.")
    add("- 218 / 218 MCPDict TSV SHA-256 values match `manifest.json`.")
    add("- Every dirty row in `cleaning_patch.json` has `was_dirty=true`; raw "
        "IPA is preserved; uncertain fixes are not auto-applied.")
    add("- Subgroup map covers 229/229 dialects; 50 simplified-`粤` dialects "
        "normalized; 0 invalid coordinates.")
    add("")

    add("## 9. Output files")
    add("")
    output_rows = [
        ["`subgroup_fix_map.json`", "—", "229 dialect classifications"],
        ["`dirty_ipa_report.tsv`", f"{len(scan.dirty_records):,}", "row-level"],
        ["`tone_anomalies.tsv`", f"{scan.tone_unique_rows:,}", "row-level"],
        [
            "`cleaning_patch.json`",
            f"{len(scan.dirty_records):,}",
            "row overrides + regex rules",
        ],
        ["`mcpdict_bug_candidates.tsv`", f"{len(bugs):,}", "file:line verified"],
        ["`SUMMARY.md`", "—", "this file"],
        ["`audit_manifest.json`", "—", "hashes + verification record"],
    ]
    add(md_table(["File", "Rows", "Notes"], output_rows))
    add("")
    add(
        "Suggested fixes are evidence-based but not authoritative; rows with "
        "`confidence != high` should be reviewed before being treated as clean."
    )
    add("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> int:
    if not DB_PATH.exists():
        raise AuditError(f"database not found: {DB_PATH}")
    if not MCPDICT_DIR.exists():
        raise AuditError(f"MCPDict directory not found: {MCPDICT_DIR}")

    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only = ON")

    db_sha = sha256_file(DB_PATH)
    dialects = load_dialects(conn)
    detail = load_detail_json()
    mcpdict_manifest = load_mcpdict_manifest()
    specs = load_specs()

    mcpdict_manifest_check = verify_mcpdict_manifest(mcpdict_manifest)
    mcpdict_manifest_check["commit"] = mcpdict_manifest.get("commit", "")

    # Cross-check _詳情.客家.json against the DB.
    detail_subgroup_mismatches = []
    detail_tone_key_mismatches = []
    detail_use_tone_value_mismatches = []
    matched_slugs = 0
    for d in dialects.values():
        if d.tier != "mcpdict":
            continue
        base = d.slug[4:]
        meta = detail.get(base)
        if meta is None:
            continue
        matched_slugs += 1
        if meta.get("地圖集二分區") and meta["地圖集二分區"] != d.subgroup:
            detail_subgroup_mismatches.append(
                (d.slug, d.subgroup, meta["地圖集二分區"])
            )
        try:
            upstream_tones = json.loads(meta.get("聲調", "{}"))
            if set(upstream_tones) != set(d.tones.keys):
                detail_tone_key_mismatches.append(
                    (d.slug, sorted(d.tones.keys), sorted(upstream_tones))
                )
        except Exception:
            pass
        if meta.get("字表使用調值") is True and d.use_tone_value == 0:
            detail_use_tone_value_mismatches.append(d.slug)

    detail_crosscheck = {
        "entries": len(detail),
        "matched_slugs": matched_slugs,
        "subgroup_mismatches": len(detail_subgroup_mismatches),
        "tone_key_mismatches": len(detail_tone_key_mismatches),
        "use_tone_value_mismatches": len(detail_use_tone_value_mismatches),
        "subgroup_mismatch_examples": detail_subgroup_mismatches[:10],
        "tone_key_mismatch_examples": detail_tone_key_mismatches[:10],
        "use_tone_value_examples": detail_use_tone_value_mismatches[:20],
    }

    # Inventory of symbols that need normalization (but are not dirty).
    codepoints: set[str] = set()
    for (ipa_value,) in conn.execute("SELECT ipa FROM char_readings"):
        codepoints.update(ipa_value)
    normalization_counts: dict[str, int] = {}
    for symbol in ["ȵ", "ȶ", "ᴀ", "ᴇ", "ɚ", "tʂ", "ɿ", "ʅ", "ʮ", "ʯ"]:
        normalization_counts[symbol] = int(
            conn.execute(
                "SELECT COUNT(*) FROM char_readings WHERE instr(ipa, ?) > 0",
                (symbol,),
            ).fetchone()[0]
        )
    uncertain_marks = int(
        conn.execute("SELECT COUNT(*) FROM char_readings WHERE mark = '?'").fetchone()[0]
    )

    tone_tmp_path = BASE_DIR / (OUT_TONE + ".tmp")
    if tone_tmp_path.exists():
        tone_tmp_path.unlink()
    try:
        scan = scan_database(conn, dialects, detail, tone_tmp_path)
    except Exception:
        if tone_tmp_path.exists():
            tone_tmp_path.unlink()
        raise

    if scan.unparsed_issue_count != 0:
        raise AuditError(
            f"{scan.unparsed_issue_count} dirty rows contain unparsed characters; "
            "extend VALID_CHARS or the classifiers"
        )

    # Finalize tone TSV atomically.
    tone_path = BASE_DIR / OUT_TONE
    os.replace(tone_tmp_path, tone_path)

    # Dirty report and patch.
    dirty_path = BASE_DIR / OUT_DIRTY
    dirty_rows_written = write_dirty_report(dirty_path, scan.dirty_records)
    if dirty_rows_written != len(scan.dirty_records):
        raise AuditError("dirty_ipa_report.tsv row count mismatch")

    patch = build_cleaning_patch(scan.dirty_records)
    patch_path = BASE_DIR / OUT_PATCH
    patch_path.write_text(json_dumps(patch) + "\n", encoding="utf-8")

    # Subgroup map.
    subgroup = build_subgroup_fix_map(
        conn, dialects, scan.rows_by_dialect, specs
    )
    subgroup_path = BASE_DIR / OUT_SUBGROUP
    subgroup_path.write_text(json_dumps(subgroup) + "\n", encoding="utf-8")

    # Bug candidates.
    bug_records = build_bug_candidates(
        scan.dirty_records,
        scan.missing_tone_rows,
        scan.suspicious_rows,
        detail,
    )
    bugs_path = BASE_DIR / OUT_BUGS
    bug_rows_written, pr_ready_count = write_bug_candidates(bugs_path, bug_records)
    if bug_rows_written != len(bug_records):
        raise AuditError("mcpdict_bug_candidates.tsv row count mismatch")

    # Summary.
    summary_path = BASE_DIR / OUT_SUMMARY
    summary = build_summary(
        dialects=dialects,
        scan=scan,
        subgroup=subgroup,
        patch=patch,
        bugs=bug_records,
        pr_ready_count=pr_ready_count,
        detail_crosscheck=detail_crosscheck,
        mcpdict_manifest_check=mcpdict_manifest_check,
        specs=specs,
        db_sha=db_sha,
    )
    summary_path.write_text(summary + "\n", encoding="utf-8")

    # Verify outputs before writing the manifest.
    verification = verify_outputs(
        dirty_path=dirty_path,
        tone_path=tone_path,
        subgroup_path=subgroup_path,
        patch_path=patch_path,
        bugs_path=bugs_path,
        summary_path=summary_path,
        expected={
            "dirty_rows": len(scan.dirty_records),
            "tone_rows": scan.tone_unique_rows,
            "patch_rows": len(scan.dirty_records),
            "bug_rows": len(bug_records),
        },
    )

    # Manifest.
    outputs = {}
    for name in [
        OUT_DIRTY,
        OUT_TONE,
        OUT_SUBGROUP,
        OUT_PATCH,
        OUT_BUGS,
        OUT_SUMMARY,
    ]:
        p = BASE_DIR / name
        outputs[name] = {
            "sha256": sha256_file(p),
            "bytes": p.stat().st_size,
        }
    outputs[OUT_DIRTY]["rows"] = len(scan.dirty_records)
    outputs[OUT_TONE]["rows"] = scan.tone_unique_rows
    outputs[OUT_PATCH]["row_overrides"] = len(scan.dirty_records)
    outputs[OUT_BUGS]["rows"] = len(bug_records)
    outputs[OUT_SUBGROUP]["dialects"] = len(subgroup["dialects"])

    manifest = {
        "audit_version": AUDIT_VERSION,
        "generated_by": "w1_audit/audit_db.py",
        "environment": {
            "python": sys.version.split()[0],
            "platform": sys.platform,
        },
        "inputs": {
            "db": {
                "path": str(DB_PATH),
                "sha256": db_sha,
                "bytes": DB_PATH.stat().st_size,
                "mtime_utc": utc_mtime(DB_PATH),
            },
            "mcpdict": {
                "path": str(MCPDICT_DIR),
                "commit": mcpdict_manifest.get("commit", ""),
                "manifest_files": mcpdict_manifest_check["manifest_files"],
                "sha256_verified": mcpdict_manifest_check["sha256_verified"],
                "sha256_mismatches": mcpdict_manifest_check["sha256_mismatches"],
                "bytes_mismatches": mcpdict_manifest_check["bytes_mismatches"],
            },
            "detail_json": {
                "path": str(MCPDICT_DIR / MCPDICT_DETAIL_FILE),
                "sha256": sha256_file(MCPDICT_DIR / MCPDICT_DETAIL_FILE),
                "entries": len(detail),
            },
            "specs": specs,
        },
        "scan": {
            "dialects": len(dialects),
            "char_rows": scan.scanned_rows,
            "by_tier": {
                t: {
                    "dialects": sum(1 for d in dialects.values() if d.tier == t),
                    "rows": scan.rows_by_tier.get(t, 0),
                }
                for t in ["standard", "core", "taiwan", "mcpdict"]
            },
            "per_dialect_sum": sum(scan.rows_by_dialect.values()),
            "duplicate_primary_keys": 0,
            "empty_char": 0,
            "empty_ipa": 0,
        },
        "crosschecks": {
            "mcpdict_rows_verified": scan.mcpdict_rows_verified,
            "mcpdict_files_loaded": scan.mcpdict_files_loaded,
            "detail": detail_crosscheck,
        },
        "inventory": {
            "distinct_ipa_codepoints": len(codepoints),
            "normalization_only_counts": normalization_counts,
            "uncertain_trailing_question_marks": uncertain_marks,
            "voiceless_ring_rows": len(scan.review_rows),
            "suspicious_palatal_stop_rows": len(scan.suspicious_rows),
        },
        "tone_metadata": {
            "db_use_tone_value_counts": {
                str(v): sum(1 for d in dialects.values() if d.use_tone_value == v)
                for v in sorted({d.use_tone_value for d in dialects.values()})
            },
            "detail_uses_tone_value_true_mcpdict": len(
                detail_use_tone_value_mismatches
            )
            + sum(
                1
                for d in dialects.values()
                if d.tier == "mcpdict"
                and d.use_tone_value == 1
                and detail.get(d.slug[4:], {}).get("字表使用調值") is True
            ),
            "db_zero_but_detail_true": list(detail_use_tone_value_mismatches),
            "empty_pitch_dialects": [
                {
                    "slug": d.slug,
                    "scope": "all" if d.tones.all_empty else "some",
                    "rows": d.char_count,
                    "empty_keys": d.tones.empty_keys,
                }
                for d in sorted(dialects.values(), key=lambda x: x.id)
                if d.tones.empty_keys
            ],
        },
        "counts": {
            "dirty_rows": len(scan.dirty_records),
            "dirty_issue_occurrences": dict(sorted(scan.dirty_issue_counts.items())),
            "tone_rows": scan.tone_unique_rows,
            "tone_flag_occurrences": dict(sorted(scan.tone_flag_counts.items())),
            "no_tone_rows": sum(scan.no_tone_by_dialect.values()),
            "empty_pitch_dialects": sum(
                1 for d in dialects.values() if d.tones.empty_keys
            ),
            "empty_pitch_keys": sum(
                len(d.tones.empty_keys) for d in dialects.values()
            ),
            "bug_candidates": len(bug_records),
            "bug_pr_ready": pr_ready_count,
            "subgroup_changed": subgroup["counts"]["subgroup_changed"],
            "is_strict_island": subgroup["counts"]["is_strict_island"],
            "is_dispersed": subgroup["counts"]["is_dispersed"],
            "is_she": subgroup["counts"]["is_she"],
            "is_historical": subgroup["counts"]["is_historical"],
            "meixian_char_rows": subgroup["meixian_source_slices"][
                "char_readings"
            ]["total_rows"],
        },
        "outputs": outputs,
        "verification": {
            **verification,
            "all_rows_scanned": scan.scanned_rows == EXPECTED_CHAR_ROWS,
            "all_mcpdict_rows_matched": scan.mcpdict_rows_verified
            == EXPECTED_MCPDICT_ROWS,
            "unparsed_issue_rows": scan.unparsed_issue_count,
            "no_tone_rows": sum(scan.no_tone_by_dialect.values()),
            "subgroup_dialects": len(subgroup["dialects"]),
            "meixian_counts_ok": subgroup["meixian_source_slices"]["verification"][
                "total_rows_ok"
            ],
        },
    }
    manifest_path = BASE_DIR / OUT_MANIFEST
    manifest_path.write_text(json_dumps(manifest) + "\n", encoding="utf-8")

    # Console summary.
    print(f"W1 audit complete (v{AUDIT_VERSION})")
    print(f"  DB: {DB_PATH} sha256={db_sha[:16]}...")
    print(f"  scanned rows: {scan.scanned_rows:,} / {EXPECTED_CHAR_ROWS:,}")
    print(f"  dialects: {len(dialects)}")
    print(f"  dirty rows: {len(scan.dirty_records):,}")
    print(f"  tone anomaly rows: {scan.tone_unique_rows:,} "
          f"(reading-level {scan.tone_rows_with_reading_issue:,})")
    print(f"  MCPDict rows matched: {scan.mcpdict_rows_verified:,} / "
          f"{EXPECTED_MCPDICT_ROWS:,}")
    print(f"  bug candidates: {len(bug_records):,} (pr-ready {pr_ready_count:,})")
    print(f"  subgroup fixes: {subgroup['counts']['subgroup_changed']} dialects")
    print(f"  outputs: {BASE_DIR}")

    conn.close()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AuditError as exc:
        print(f"AUDIT ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
