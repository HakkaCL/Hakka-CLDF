#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WP4 / RQ4 — Controlled real-time sound change in three Hakka micro-areal axes
(1860–2024) and a quantitative test of William Wang's Lexical Diffusion hypothesis.

Worker E3 pipeline.  Deterministic (seed = 42).  Every random draw is seeded
from a stable hash of the analysis unit, so re-running the script reproduces
every number and every figure.

Scientific scope
----------------
Axis 1 (Meixian / Jiaying, 120 years):
    1900 MacIver  ->  1926 MacIver-Mackenzie  ->  1995 Huang Xuezhen
    ->  2020 Zhang Weigeng
    Strict 4-way core plus pairwise spans.  The 1900/1926 sources are
    dictionary amalgams of Jiaying/Meihui Hakka; the 1995/2020 pair is the
    tight, same-city 25-year Meixian comparison.

Axis 2 (Xin'an / East Pearl River, 164 years):
    1860 Basel Mission Lilong  ->  Shenzhen Bao'an, Hong Kong New
    Territories, Huiyang 1987, Huiyang Danshui.
    Every descendant is compared separately to the 1860 anchor.  Villages are
    never pooled.  A 5-way intersection is used only as a synchronised
    multi-point panel, still with one descendant per comparison.

Axis 3 (Tingzhou / Changting, 104 years):
    1919 Gospel of St. Matthew in Ting-chow  ->  2023 Zhou Cun Changting
    dictionary.

All counts exclude simplified-script aliases (Form_Script == '簡'),
quarantined dirty rows (Is_Dirty == 1), multisyllable entries
(Is_Multisyllable == 1) and the empty-box character □.

Outputs (written only inside this directory):
    results_e3.json
    diachronic_changes_all_axes.tsv
    lexical_diffusion_regressions.tsv
    changed_char_examples.tsv
    fig6_diachronic_trajectories.pdf / .png
    fig7_lexical_diffusion.pdf / .png
    SUMMARY.md
    determinism_manifest.json
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import platform
import sys
import warnings
import zlib
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Sequence

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Paths and constants
# ---------------------------------------------------------------------------

HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE

BASE = Path(__file__).resolve().parent.parent
FORMS_CSV = BASE / "cldf/wordlist/forms.csv"
LANGUAGES_CSV = BASE / "cldf/wordlist/languages.csv"
PARAMETERS_CSV = BASE / "cldf/wordlist/parameters.csv"
MC_TSV_GZ = BASE / "data/mc/mc_aligned_231.tsv.gz"
RIME_DIR = BASE.parent / "rime-hakka"

SEED = 42

# The eleven analytic slices.  Language_ID -> (short label, year, source note)
SLICES: dict[str, tuple[str, int, str]] = {
    "mcp_001": ("1860 Xin'an (Lilong)", 1860, "Basel Mission Lilong (1860)"),
    "mcp_002": ("1900 Meihui", 1900, "MacIver (1900)"),
    "mcp_003": ("1919 Tingzhou", 1919, "Gospel of St. Matthew in Ting-chow (1919)"),
    "mcp_004": ("1926 Zonghe", 1926, "MacIver-Mackenzie (1926)"),
    "meixian-1995": ("Meixian 1995", 1995, "Huang Xuezhen (1995)"),
    "meixian-2020": ("Meixian 2020", 2020, "Zhang Weigeng (2020)"),
    "shenzhen-baoan": ("Shenzhen Bao'an", 2004, "Bao'an Hakka (2004)"),
    "hongkong-newterritories": ("Hong Kong New Territories", 2020, "HK New Territories (modern)"),
    "huiyang-1987": ("Huiyang 1987", 1987, "Zhou (1987)"),
    "huiyang-danshui": ("Huiyang Danshui", 2024, "Danshui (modern)"),
    "changting": ("Changting 2023", 2023, "Zhou Cun, Changting dictionary (2023)"),
}

# forms.csv Language_ID -> mc_aligned dialect_slug
MC_SLUG: dict[str, str] = {
    "mcp_001": "mcp:1860新安",
    "mcp_002": "mcp:1900梅惠",
    "mcp_003": "mcp:1919汀州",
    "mcp_004": "mcp:1926綜合",
    "meixian-1995": "meixian-1995",
    "meixian-2020": "meixian-2020",
    "shenzhen-baoan": "shenzhen-baoan",
    "hongkong-newterritories": "hongkong-newterritories",
    "huiyang-1987": "huiyang-1987",
    "huiyang-danshui": "huiyang-danshui",
    "changting": "changting",
}
SLUG_TO_LANG = {v: k for k, v in MC_SLUG.items()}

AXES: dict[str, dict] = {
    "A1": {
        "label": "Axis 1 - Meixian / Jiaying (120 years)",
        "slices": ["mcp_002", "mcp_004", "meixian-1995", "meixian-2020"],
        "anchor": "mcp_002",
        "modern": ["meixian-1995", "meixian-2020"],
    },
    "A2": {
        "label": "Axis 2 - Xin'an / East Pearl River (164 years)",
        "slices": ["mcp_001", "shenzhen-baoan", "hongkong-newterritories", "huiyang-1987", "huiyang-danshui"],
        "anchor": "mcp_001",
        "modern": ["shenzhen-baoan", "hongkong-newterritories", "huiyang-1987", "huiyang-danshui"],
    },
    "A3": {
        "label": "Axis 3 - Tingzhou / Changting (104 years)",
        "slices": ["mcp_003", "changting"],
        "anchor": "mcp_003",
        "modern": ["changting"],
    },
}

# Rime dictionaries used for the Hakka-native frequency weights.
FREQ_DICTS = ["meixian", "changting", "huiyang", "hk", "baoan"]
FREQ_DICT_FOR_TARGET = {
    "mcp_002": "meixian",
    "mcp_004": "meixian",
    "meixian-1995": "meixian",
    "meixian-2020": "meixian",
    "mcp_001": "baoan",
    "shenzhen-baoan": "baoan",
    "hongkong-newterritories": "hk",
    "huiyang-1987": "huiyang",
    "huiyang-danshui": "huiyang",
    "mcp_003": "changting",
    "changting": "changting",
}

# ---------------------------------------------------------------------------
# Phonological normalisation
# ---------------------------------------------------------------------------

NASAL_ONSETS = {"n", "ȵ", "ɲ", "ŋ", "m"}
LATERAL_ONSETS = {"l", "ɬ"}
ALVEOLAR_SIBILANTS = {"ts", "tsʰ", "s", "z", "dz"}
POSTALVEOLAR = {"tʃ", "tʃʰ", "ʃ", "ʒ", "ʈʂ", "ʈʂʰ", "ʂ", "ʐ"}
PALATAL = {"tɕ", "tɕʰ", "ɕ", "ʑ", "dʑ", "ȶ", "ȶʰ", "c", "cʰ", "ɟ", "ç", "j"}
VELAR = {"k", "kʰ", "ɡ", "g", "ɣ", "x"}
LABIODENTAL = {"f", "v", "ʋ", "ɸ", "β"}
ASPIRATED = {"pʰ", "tʰ", "kʰ", "tsʰ", "tʃʰ", "ʈʂʰ", "tɕʰ", "cʰ"}
STOP_AFFRICATE = {
    "p", "t", "k", "ts", "tʃ", "ʈʂ", "tɕ", "b", "d", "ɡ", "g", "dz",
    "pʰ", "tʰ", "kʰ", "tsʰ", "tʃʰ", "ʈʂʰ", "tɕʰ",
}
GLOTTAL = {"ʔ", "ʰʔ"}
STOP_CODAS = {"p", "t", "k"}
NASAL_CODAS = {"m", "n", "ŋ"}

# A documented, frequency-independent "basic vocabulary proxy" (BVP-208) for
# core colloquial morphemes.  This is a proxy only: the target CLDF slices do
# not carry Reading_Mark values, so no direct colloquial/literary annotation is
# available.  The set is used as `is_core_colloquial_proxy` in the regression.
CORE_COLLOQUIAL = set(
    "我你佢𠊎爾人男女子女父母兄弟姊妹爺哀公婆心肝頭面目耳鼻嘴舌牙手腳骨肉血皮毛髮身肚腸肺腎"
    "天天地日月星雲風雨水火石土田山嶺河湖海魚鳥狗豬牛馬羊雞鴨鵝貓鼠蛇蟲蚊蠅蟻蜂"
    "屋門窗牆床桌椅凳碗筷鍋刀菜飯粥米粉麵鹽油酒茶糖菸檳榔"
    "行來去走坐企睡食飲講話看聽知愛分打買賣做寫讀想怕痛病生死"
    "大細長短高矮肥瘦好壞新舊多寡紅白黑黃綠青藍烏冷熱燒涼"
    "一兩三四五六七八九十百千萬零"
    "今朝明日昨暗晝夜年節時早暗"
    "上下落出裡外前後左右東西南北邊"
    "這該个係唔有無會曉得"
)


def _is_blank(value) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value)) or str(value).strip() == ""


def norm_onset(value) -> str:
    """Normalise the onset column to a single IPA segment where possible."""
    if _is_blank(value):
        return ""
    s = str(value).strip()
    # Multi-token segments that must be kept as a unit before space-splitting.
    s = s.replace("t ɹʰ", "ʈʰ").replace("t ɹ", "ʈ").replace("tʰ s", "tsʰ")
    if " " in s:
        s = s.split()[0]
    s = s.replace("ʷ", "")
    s = {"g": "ɡ", "ɦ": "h", "ɲ": "ȵ", "ç": "ç"}.get(s, s)
    return s


def norm_coda(value) -> str:
    """Extract a consonantal coda from the broad transcription.

    The `coda` column in mc_aligned is noisy for the 1919 Tingzhou slice (it
    sometimes contains a whole rhyme, e.g. 'a ŋ').  Taking the last token of
    `clts_broad` is robust: it returns p/t/k/m/n/ŋ/ʔ only when the syllable
    really ends in one of those segments.  A nasalised vowel is coded 'N'
    (an intermediate reflex of nasal-coda loss, not a consonantal coda).
    """
    if _is_blank(value):
        return ""
    toks = str(value).split()
    if not toks:
        return ""
    last = toks[-1]
    if last in {"p", "t", "k", "m", "n", "ŋ", "ʔ"}:
        return last
    if "̃" in last:
        return "N"
    return ""


def norm_tone(value) -> str:
    if _is_blank(value):
        return ""
    s = str(value).strip()
    if s.endswith(".0"):
        s = s[:-2]
    # One 1926 row stores the pitch contour '35' in the tone_class column.
    return {"35": "3"}.get(s, s)


def norm_simple(value) -> str:
    if _is_blank(value):
        return ""
    return str(value).strip().replace(" ", "")


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Reading:
    onset: str
    medial: str
    nucleus: str
    coda: str
    tone: str
    final: str
    bipa: str
    mc_pos: str
    mc_initial: str
    mc_she: str
    mc_division: str
    mc_kaihe: str
    mc_tone: str
    mc_voicing: str


@dataclass
class Variable:
    id: str
    label: str
    short_label: str
    family: str
    mc_match: Callable[[Reading], bool]
    innov: Callable[[Reading], bool]
    old: Callable[[Reading], bool]
    axes: tuple[str, ...] = ("A1", "A2", "A3")
    transcription_sensitive: bool = False
    notes: str = ""


@dataclass
class Span:
    id: str
    axis: str
    label: str
    t1: str
    t2: str
    year1: int
    year2: int
    restrict: set[str] | None = None
    primary: bool = False
    kind: str = "pairwise"

    def chars(self, char_sets: dict[str, set[str]]) -> set[str]:
        s = char_sets[self.t1] & char_sets[self.t2]
        if self.restrict is not None:
            s = s & self.restrict
        return s


@dataclass
class TestResult:
    axis: str
    span_id: str
    span_label: str
    t1: str
    t2: str
    year1: int
    year2: int
    primary: bool
    variable: Variable
    n_chars: int
    n_mc_chars: int
    a: int
    b: int
    c: int
    d: int
    old1_n: int
    old2_n: int
    strict_shift: int
    variant_shift: int
    stable_old_feature: int
    other_outcome: int
    old_rate: float
    new_rate: float
    delta_pp: float
    old_rate_ci: tuple[float, float]
    new_rate_ci: tuple[float, float]
    delta_ci: tuple[float, float]
    mcnemar_p: float
    mcnemar_stat: float
    holm_q: float = math.nan
    holm_q_global: float = math.nan
    in_holm_family: bool = False
    duplicate_of: str = ""
    char_rows: list[dict] = field(default_factory=list)

    def counts(self) -> dict:
        return {
            "n_chars": self.n_chars,
            "n_mc_chars": self.n_mc_chars,
            "n_both_old": self.a,
            "n_innovated": self.b,
            "n_reverted": self.c,
            "n_both_new": self.d,
            "n_strict_shift": self.strict_shift,
            "n_variant_shift": self.variant_shift,
            "n_stable_old_feature": self.stable_old_feature,
            "n_other_outcome": self.other_outcome,
        }


# ---------------------------------------------------------------------------
# Statistics helpers
# ---------------------------------------------------------------------------

def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n <= 0:
        return (math.nan, math.nan)
    p = k / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2.0 * n)) / denom
    half = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def holm_adjust(pvals: Sequence[float]) -> list[float]:
    """Holm-Bonferroni step-down adjustment.  NaN p-values are excluded."""
    out = [math.nan] * len(pvals)
    finite = [(i, float(p)) for i, p in enumerate(pvals) if p is not None and math.isfinite(float(p))]
    m = len(finite)
    if m == 0:
        return out
    finite.sort(key=lambda t: (t[1], t[0]))
    running = 0.0
    for rank, (idx, p) in enumerate(finite):
        q = p * (m - rank)
        running = max(running, q)
        out[idx] = min(1.0, running)
    return out


def exact_mcnemar(b: int, c: int) -> float:
    from scipy.stats import binomtest

    n = b + c
    if n == 0:
        return 1.0
    return float(binomtest(min(b, c), n, 0.5, alternative="two-sided").pvalue)


def mcnemar_statistic(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 0.0
    return float((abs(b - c) - 1.0) ** 2 / n)


def stable_seed(*parts: object) -> int:
    key = "|".join(str(p) for p in parts)
    return SEED + (zlib.crc32(key.encode("utf-8")) % 1_000_000)


def bootstrap_delta_ci(contrib: Sequence[int], seed: int, reps: int = 1500) -> tuple[float, float]:
    """Percentile bootstrap CI for a paired rate difference (in pp)."""
    n = len(contrib)
    if n == 0:
        return (math.nan, math.nan)
    arr = np.asarray(contrib, dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(reps, n))
    deltas = arr[idx].mean(axis=1) * 100.0
    lo, hi = np.percentile(deltas, [2.5, 97.5])
    return (float(lo), float(hi))


def round_floats(obj, ndigits: int = 10):
    """Recursively make an object JSON-stable (no NaN, fixed precision)."""
    if isinstance(obj, dict):
        return {str(k): round_floats(v, ndigits) for k, v in sorted(obj.items())}
    if isinstance(obj, (list, tuple)):
        return [round_floats(v, ndigits) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        obj = float(obj)
    if isinstance(obj, float):
        if not math.isfinite(obj):
            return None
        return float(f"{obj:.{ndigits}g}")
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


def fmt_float(value, digits: int = 10) -> str:
    if value is None:
        return "NA"
    try:
        x = float(value)
    except (TypeError, ValueError):
        return "NA"
    if not math.isfinite(x):
        return "NA"
    return f"{x:.{digits}g}"


def fmt_p(value: float) -> str:
    if value is None or not math.isfinite(float(value)):
        return "NA"
    x = float(value)
    if x < 1e-4:
        return f"{x:.2e}"
    return f"{x:.4f}"


def fmt_pct(value: float, digits: int = 1) -> str:
    if value is None or not math.isfinite(float(value)):
        return "NA"
    return f"{100.0 * float(value):.{digits}f}%"


# ---------------------------------------------------------------------------
# Loading and filtering
# ---------------------------------------------------------------------------

def parse_char(parameter_id: str) -> str | None:
    """Parse CHAR_UXXXX into a CJK character, rejecting surrogates and non-CJK."""
    try:
        cp = int(str(parameter_id)[6:], 16)
    except (TypeError, ValueError):
        return None
    if cp == 0x25A1:
        return "□"
    if 0x3400 <= cp <= 0x9FFF or 0xF900 <= cp <= 0xFAFF or 0x20000 <= cp <= 0x3134F:
        return chr(cp)
    return None


def load_forms(include_simplified: bool = False) -> tuple:
    """Load and filter forms.csv.

    Returns (filtered_df, audit_dict).  The filtered frame contains only the
    eleven analytic slices and only CHAR_U rows.  `include_simplified=True`
    is used solely to reconstruct the pre-registration overlap anchors; the
    analytic frame NEVER includes Form_Script == '簡'.
    """
    usecols = [
        "ID", "Language_ID", "Parameter_ID", "Value", "Form", "Segments",
        "Comment", "Source", "Broad_Segments", "Onset", "Medial", "Nucleus",
        "Coda", "Tone_Class", "Tone_Contour", "Reading_Mark", "Wordform",
        "Form_Script", "Loan_Char", "Unattested_Char", "Is_Dirty",
        "Is_Multisyllable", "Provenance_License",
    ]
    df = pd.read_csv(FORMS_CSV, usecols=usecols, dtype=str, low_memory=False)
    for col in ("Language_ID", "Parameter_ID", "Form_Script", "Reading_Mark", "Source"):
        df[col] = df[col].fillna("").astype(str)
    df["Is_Dirty"] = pd.to_numeric(df["Is_Dirty"], errors="coerce").fillna(0).astype(int)
    df["Is_Multisyllable"] = pd.to_numeric(df["Is_Multisyllable"], errors="coerce").fillna(0).astype(int)

    audit: dict = {
        "n_rows_input": int(len(df)),
        "n_char_rows_input": int(df["Parameter_ID"].str.startswith("CHAR_U").sum()),
        "excluded_simplified_rows": int((df["Form_Script"] == "簡").sum()),
        "excluded_dirty_rows": int((df["Is_Dirty"] == 1).sum()),
        "excluded_multisyllable_rows": int((df["Is_Multisyllable"] == 1).sum()),
        "excluded_box_rows": 0,
        "invalid_codepoint_rows": 0,
        "slices": {},
    }

    df = df[df["Parameter_ID"].str.startswith("CHAR_U")].copy()
    df["char"] = df["Parameter_ID"].map(parse_char)
    bad = int(df["char"].isna().sum())
    audit["invalid_codepoint_rows"] = bad
    df = df.dropna(subset=["char"])

    box_mask = df["char"].isin(["□", "\u25a1"])
    audit["excluded_box_rows"] = int(box_mask.sum())

    base = df[(df["Is_Dirty"] != 1) & (df["Is_Multisyllable"] != 1) & (~box_mask)].copy()

    registered = base.copy()  # all scripts, used only for the pre-registration anchor

    if include_simplified:
        filtered = base.copy()
    else:
        filtered = base[base["Form_Script"] != "簡"].copy()

    filtered = filtered[filtered["Language_ID"].isin(SLICES)].copy()
    registered = registered[registered["Language_ID"].isin(SLICES)].copy()

    for lang in SLICES:
        raw = df[df["Language_ID"] == lang]
        keep = filtered[filtered["Language_ID"] == lang]
        reg = registered[registered["Language_ID"] == lang]
        audit["slices"][lang] = {
            "n_rows_raw": int(len(raw)),
            "n_rows_registered_all_scripts": int(len(reg)),
            "n_rows_analytic": int(len(keep)),
            "n_chars_registered_all_scripts": int(reg["char"].nunique()),
            "n_chars_analytic": int(keep["char"].nunique()),
            "n_rows_simplified": int((raw["Form_Script"] == "簡").sum()),
            "n_rows_dirty": int((raw["Is_Dirty"] == 1).sum()),
            "n_rows_multisyllable": int((raw["Is_Multisyllable"] == 1).sum()),
            "n_rows_box": int((raw["char"] == "□").sum()),
            "form_script_counts_raw": {str(k): int(v) for k, v in raw["Form_Script"].value_counts(dropna=False).items()},
            "form_script_counts_analytic": {str(k): int(v) for k, v in keep["Form_Script"].value_counts(dropna=False).items()},
            "reading_mark_counts_raw": {str(k): int(v) for k, v in raw["Reading_Mark"].value_counts(dropna=False).items()},
            "reading_mark_counts_analytic": {str(k): int(v) for k, v in keep["Reading_Mark"].value_counts(dropna=False).items()},
            "n_reading_mark_colloquial": int((keep["Reading_Mark"] == "-").sum()),
            "n_reading_mark_literary": int((keep["Reading_Mark"] == "=").sum()),
        }

    return filtered, registered, audit


def load_mc() -> tuple[dict, dict, dict]:
    """Load the MC alignment, normalise readings, and index by (language, char)."""
    mc = pd.read_csv(MC_TSV_GZ, sep="\t", dtype=str, low_memory=False)
    mc = mc[mc["dialect_slug"].isin(SLUG_TO_LANG)].copy()
    mc["lang"] = mc["dialect_slug"].map(SLUG_TO_LANG)
    mc["char"] = mc["char"].fillna("").astype(str)
    mc = mc[mc["char"] != ""]

    for col in ("onset", "medial", "nucleus", "coda", "tone_class", "mc_pos",
                "mc_initial", "mc_voicing", "mc_she", "mc_division", "mc_kaihe",
                "mc_tone", "clts_broad", "clts_bipa"):
        if col in mc.columns:
            mc[col] = mc[col].fillna("").astype(str)

    mc["o"] = mc["onset"].map(norm_onset)
    mc["m"] = mc["medial"].map(norm_simple)
    mc["n"] = mc["nucleus"].map(norm_simple)
    mc["c"] = mc["clts_broad"].map(norm_coda)
    mc["t"] = mc["tone_class"].map(norm_tone)
    mc["final"] = mc["n"] + mc["c"]

    mc = mc.drop_duplicates(
        subset=["lang", "char", "o", "m", "n", "c", "t", "mc_pos", "clts_bipa"]
    ).copy()
    mc = mc.sort_values(["lang", "char", "clts_bipa", "mc_pos"], kind="mergesort")

    readings: dict[tuple[str, str], list[Reading]] = {}
    for (lang, ch), group in mc.groupby(["lang", "char"], sort=False):
        recs: list[Reading] = []
        for row in group.itertuples(index=False):
            recs.append(
                Reading(
                    onset=row.o,
                    medial=row.m,
                    nucleus=row.n,
                    coda=row.c,
                    tone=row.t,
                    final=row.final,
                    bipa=str(row.clts_bipa),
                    mc_pos=str(row.mc_pos),
                    mc_initial=str(row.mc_initial),
                    mc_she=str(row.mc_she),
                    mc_division=str(row.mc_division),
                    mc_kaihe=str(row.mc_kaihe),
                    mc_tone=str(row.mc_tone),
                    mc_voicing=str(row.mc_voicing),
                )
            )
        readings[(lang, ch)] = recs

    mc_chars: dict[str, set[str]] = defaultdict(set)
    for (lang, ch) in readings:
        mc_chars[lang].add(ch)

    return readings, {k: set(v) for k, v in mc_chars.items()}, {}


# ---------------------------------------------------------------------------
# Variable definitions
# ---------------------------------------------------------------------------

def _reading_key(r: Reading) -> tuple:
    return (r.onset, r.medial, r.nucleus, r.coda, r.tone)


def make_variables() -> list[Variable]:
    V: list[Variable] = []

    def add(**kw):
        V.append(Variable(**kw))

    # ---- Initials ---------------------------------------------------------
    add(
        id="n_l_merger",
        label="MC 泥/孃 n -> l merger (lateralisation)",
        short_label="n > l (Ni/Niang)",
        family="initial",
        mc_match=lambda r: r.mc_initial in {"泥", "孃"},
        innov=lambda r: r.onset in LATERAL_ONSETS,
        old=lambda r: r.onset in NASAL_ONSETS,
        transcription_sensitive=True,
        notes=("1860 Xin'an is already l-dominant, so this is not a modern n>l "
               "innovation in Bao'an/HK; Huiyang-1987 reverses toward n. "
               "The 1860 Ni/Niang subset is small."),
    )
    add(
        id="jing_backing",
        label="MC 精組 backing/merger (ts -> tʃ/ʈʂ)",
        short_label="Jing backing",
        family="initial",
        mc_match=lambda r: r.mc_initial in {"精", "清", "從", "心", "邪"},
        innov=lambda r: r.onset in POSTALVEOLAR,
        old=lambda r: r.onset in ALVEOLAR_SIBILANTS,
        transcription_sensitive=True,
    )
    add(
        id="zhi_fronting",
        label="MC 知莊章 fronting/merger (tʃ -> ts)",
        short_label="Zhi-Zhuang fronting",
        family="initial",
        mc_match=lambda r: r.mc_initial in {"知", "徹", "澄", "莊", "初", "崇", "生", "章", "昌", "常", "書", "船"},
        innov=lambda r: r.onset in ALVEOLAR_SIBILANTS,
        old=lambda r: r.onset in POSTALVEOLAR,
        transcription_sensitive=True,
        notes=("Source-sensitive: missionary sources use tʃ, modern Chinese "
               "dialectology uses ts. The same-city 1995-2020 pair is the clean "
               "control and is stable."),
    )
    add(
        id="jian_palatalization",
        label="MC 見/溪/羣 細音 palatalization (k -> tɕ)",
        short_label="Jian palatalization",
        family="initial",
        mc_match=lambda r: r.mc_initial in {"見", "溪", "羣"} and r.mc_division in {"三", "四"},
        innov=lambda r: r.onset in PALATAL,
        old=lambda r: r.onset in (VELAR | POSTALVEOLAR),
        transcription_sensitive=True,
        notes=("Tingzhou-specific; Meixian/Xin'an remain non-palatal. The old "
               "non-palatal class includes both velar k and the postalveolar tʃ "
               "intermediate attested in the 1919 Gospel."),
    )
    add(
        id="xiao_xia_labiodental",
        label="MC 曉/匣 合口 labiodentalization (h -> f/v)",
        short_label="Xiao-Xia labiodental",
        family="initial",
        mc_match=lambda r: r.mc_initial in {"曉", "匣"} and r.mc_kaihe == "合",
        innov=lambda r: r.onset in LABIODENTAL,
        old=lambda r: r.onset in {"h", "x", "ɣ", "ɦ", "w"},
        transcription_sensitive=True,
    )
    add(
        id="ri_denasalization",
        label="MC 日母 三等 denasalization (n/ŋ -> l/s/∅)",
        short_label="Ri denasalization",
        family="initial",
        mc_match=lambda r: r.mc_initial == "日" and r.mc_division in {"三", "四"},
        innov=lambda r: (r.onset not in NASAL_ONSETS) and r.onset != "",
        old=lambda r: r.onset in NASAL_ONSETS,
        transcription_sensitive=True,
    )
    add(
        id="wei_v",
        label="MC 微母 (明三 微/文/元/虞/凡) m -> v",
        short_label="Wei m > v",
        family="initial",
        mc_match=lambda r: (
            r.mc_initial == "明"
            and r.mc_division == "三"
            and any(x in r.mc_pos for x in ("微", "文", "元", "虞", "凡"))
        ),
        innov=lambda r: r.onset in {"v", "ʋ", "f", "β"},
        old=lambda r: r.onset in {"m", "b"},
        transcription_sensitive=True,
        notes="Very small 1860 subset; descriptive only.",
    )
    add(
        id="voiced_stop_aspiration",
        label="MC 並/定/從/羣 devoicing with aspiration",
        short_label="Voiced-stop aspiration",
        family="initial",
        mc_match=lambda r: r.mc_initial in {"並", "定", "從", "羣"} and r.onset in STOP_AFFRICATE,
        innov=lambda r: r.onset in ASPIRATED,
        old=lambda r: r.onset in (STOP_AFFRICATE - ASPIRATED),
        transcription_sensitive=False,
        notes="Stability control; labiodentalised 並 readings are excluded from this variable.",
    )

    # ---- Finals and codas -------------------------------------------------
    add(
        id="nasal_m_loss",
        label="MC 深/咸 -m loss/merger",
        short_label="-m loss",
        family="final",
        mc_match=lambda r: r.mc_she in {"深", "咸"} and r.mc_tone != "入",
        innov=lambda r: r.coda != "m",
        old=lambda r: r.coda == "m",
        transcription_sensitive=True,
    )
    add(
        id="nasal_m_to_alveolar",
        label="MC 深/咸 -m -> -n alveolar merger",
        short_label="-m > -n",
        family="final",
        mc_match=lambda r: r.mc_she in {"深", "咸"} and r.mc_tone != "入",
        innov=lambda r: r.coda == "n",
        old=lambda r: r.coda == "m",
        transcription_sensitive=True,
        notes="Classic -m > -n merger; in these axes it is rare because most -m either survives or merges to -ŋ.",
    )
    add(
        id="nasal_m_to_velar",
        label="MC 深/咸 -m -> -ŋ velar merger",
        short_label="-m > -ng",
        family="final",
        mc_match=lambda r: r.mc_she in {"深", "咸"} and r.mc_tone != "入",
        innov=lambda r: r.coda == "ŋ",
        old=lambda r: r.coda == "m",
        transcription_sensitive=True,
        notes="Tingzhou-specific completion of the -m > -ŋ merger; nasalised N is an intermediate reflex.",
    )
    add(
        id="nasal_n_loss",
        label="MC 臻/山 -n loss/merger",
        short_label="-n loss",
        family="final",
        mc_match=lambda r: r.mc_she in {"臻", "山"} and r.mc_tone != "入",
        innov=lambda r: r.coda != "n",
        old=lambda r: r.coda == "n",
        transcription_sensitive=True,
    )
    add(
        id="nasal_n_to_velar",
        label="MC 臻/山 -n -> -ŋ velar merger",
        short_label="-n > -ng",
        family="final",
        mc_match=lambda r: r.mc_she in {"臻", "山"} and r.mc_tone != "入",
        innov=lambda r: r.coda == "ŋ",
        old=lambda r: r.coda == "n",
        transcription_sensitive=True,
        notes="Tingzhou-specific; nasalised N is an intermediate reflex, not counted as ŋ.",
    )
    add(
        id="nasal_ng_fronting",
        label="MC 梗/曾 -ŋ -> -n fronting",
        short_label="-ng > -n",
        family="final",
        mc_match=lambda r: r.mc_she in {"梗", "曾"} and r.mc_tone != "入",
        innov=lambda r: r.coda == "n",
        old=lambda r: r.coda == "ŋ",
        transcription_sensitive=True,
    )
    add(
        id="ru_stop_loss",
        label="MC 入聲 stop-coda loss (p/t/k -> ʔ/∅/N)",
        short_label="Stop-coda loss",
        family="final",
        mc_match=lambda r: r.mc_tone == "入",
        innov=lambda r: r.coda not in STOP_CODAS,
        old=lambda r: r.coda in STOP_CODAS,
        transcription_sensitive=True,
        notes=("1919 Tingzhou already lacks stop codas; Axis 3 measures tone "
               "redistribution, not coda loss. The 1919 Gospel genre is a caveat."),
    )
    add(
        id="ru_glottalization",
        label="MC 入聲 glottalization (p/t/k -> ʔ)",
        short_label="Stop > glottal",
        family="final",
        mc_match=lambda r: r.mc_tone == "入",
        innov=lambda r: r.coda == "ʔ",
        old=lambda r: r.coda in STOP_CODAS,
        transcription_sensitive=True,
        notes="No ʔ stage is attested in these slices; reported as a null control.",
    )
    add(
        id="medial_i_reduction",
        label="MC 三/四等 開口 -i- medial reduction",
        short_label="-i- reduction",
        family="final",
        mc_match=lambda r: (
            r.mc_division in {"三", "四"}
            and r.mc_kaihe == "開"
            and r.mc_initial not in {"知", "徹", "澄", "莊", "初", "崇", "生", "章", "昌", "常", "書", "船"}
        ),
        innov=lambda r: "i" not in r.medial,
        old=lambda r: "i" in r.medial,
        transcription_sensitive=True,
        notes=("1860 Lilong already shows extensive reduction; modern HK/Huiyang "
               "retain more -i-, i.e. the direction is a reversal, not the "
               "expected Bao'an/Danshui reduction."),
    )
    add(
        id="liu1_raising",
        label="MC 流攝一等 eu/əɯ -> u raising/monophthongization",
        short_label="Liu eu > u",
        family="final",
        mc_match=lambda r: r.mc_she == "流" and r.mc_division == "一",
        innov=lambda r: r.final in {"u", "iu", "y", "ʉ", "ɯ", "ɨ"},
        old=lambda r: r.final in {"eu", "ɛu", "əɯ", "ɐɯ", "ou", "au", "ɔu"},
        transcription_sensitive=True,
        notes="Small 1860->Bao'an subset (n=15); Bao'an monophthongises, HK does not.",
    )
    add(
        id="yu3_fronting",
        label="MC 遇攝三等知章組 u -> i/iu/y/ɿ fronting",
        short_label="Yu3 fronting",
        family="final",
        mc_match=lambda r: (
            r.mc_she == "遇"
            and r.mc_division == "三"
            and r.mc_initial in {"知", "徹", "澄", "莊", "初", "崇", "生", "章", "昌", "常", "書", "船", "日"}
        ),
        innov=lambda r: r.final in {"i", "iu", "y", "ɿ", "ʅ", "ʯ", "ɨ"},
        old=lambda r: r.final == "u",
        transcription_sensitive=True,
    )
    add(
        id="zhi_apicalization",
        label="MC 止攝三等精/知莊章 apical vowel ɿ/ʅ vs i",
        short_label="Zhi apical vowel",
        family="final",
        mc_match=lambda r: (
            r.mc_she == "止"
            and r.mc_division == "三"
            and r.mc_initial in {"精", "清", "從", "心", "邪", "知", "徹", "澄", "莊", "初", "崇", "生", "章", "昌", "常", "書", "船"}
        ),
        innov=lambda r: r.final in {"ɿ", "ʅ", "ʯ", "ɨ", "ɯ"},
        old=lambda r: r.final == "i",
        transcription_sensitive=True,
    )

    # ---- Tones ------------------------------------------------------------
    add(
        id="quanzhuo_shang_loss",
        label="MC 全濁上 merger/loss of 上 tone (tone != 3)",
        short_label="Quanzhuo-shang loss",
        family="tone",
        mc_match=lambda r: r.mc_tone == "上" and r.mc_voicing == "全濁",
        innov=lambda r: r.tone != "3",
        old=lambda r: r.tone == "3",
        transcription_sensitive=True,
        notes="Tone-class labels may not be directly comparable across sources.",
    )
    add(
        id="quanzhuo_shang_to_1",
        label="MC 全濁上 -> 陰平 (tone 1)",
        short_label="Quanzhuo-shang > tone 1",
        family="tone",
        mc_match=lambda r: r.mc_tone == "上" and r.mc_voicing == "全濁",
        innov=lambda r: r.tone == "1",
        old=lambda r: r.tone == "3",
        transcription_sensitive=True,
    )
    add(
        id="cizhuo_shang_to_yinping",
        label="MC 次濁上 -> 陰平 (tone 1)",
        short_label="Cizhuo-shang > tone 1",
        family="tone",
        mc_match=lambda r: r.mc_tone == "上" and r.mc_voicing == "次濁",
        innov=lambda r: r.tone == "1",
        old=lambda r: r.tone == "3",
        transcription_sensitive=True,
    )
    add(
        id="zhuo_qu_loss",
        label="MC 全濁去 merger/loss of tone 5",
        short_label="Zhuo-qu loss",
        family="tone",
        mc_match=lambda r: r.mc_tone == "去" and r.mc_voicing == "全濁",
        innov=lambda r: r.tone != "5",
        old=lambda r: r.tone == "5",
        transcription_sensitive=True,
        notes="Bao'an merges tone 5 into tone 3; Changting merges it into tone 6.",
    )
    add(
        id="zhuo_qu_to_3",
        label="MC 全濁去 -> tone 3",
        short_label="Zhuo-qu > tone 3",
        family="tone",
        mc_match=lambda r: r.mc_tone == "去" and r.mc_voicing == "全濁",
        innov=lambda r: r.tone == "3",
        old=lambda r: r.tone == "5",
        transcription_sensitive=True,
        notes="Bao'an-specific tone-3 merger.",
    )
    add(
        id="zhuo_qu_to_6",
        label="MC 全濁去 -> tone 6",
        short_label="Zhuo-qu > tone 6",
        family="tone",
        mc_match=lambda r: r.mc_tone == "去" and r.mc_voicing == "全濁",
        innov=lambda r: r.tone == "6",
        old=lambda r: r.tone == "5",
        transcription_sensitive=True,
        notes="Changting-specific tone-6 merger.",
    )
    add(
        id="ru_tone_stability",
        label="MC 入聲 tone-class stability (7/8 retained)",
        short_label="Ru-tone stability",
        family="tone",
        mc_match=lambda r: r.mc_tone == "入",
        innov=lambda r: r.tone not in {"7", "8"},
        old=lambda r: r.tone in {"7", "8"},
        axes=("A1", "A2"),
        transcription_sensitive=True,
        notes="Empirically identical to stop-coda loss in Axis 1/2; kept as a descriptive alias and excluded from Holm/regression when duplicated.",
    )
    add(
        id="ru_tone_open_redistribution",
        label="MC 入聲 entering-to-open tone redistribution (Tingzhou)",
        short_label="Ru-tone > open",
        family="tone",
        mc_match=lambda r: r.mc_tone == "入",
        innov=lambda r: r.tone in {"1", "3", "5"},
        old=lambda r: r.tone in {"2", "6"},
        axes=("A3",),
        transcription_sensitive=True,
        notes="1919 Tingzhou entering tones are 2/6; Changting redistributes into 1/3/5.",
    )
    return V


# ---------------------------------------------------------------------------
# Frequency extraction
# ---------------------------------------------------------------------------

def _parse_rime_dict(path: Path) -> dict:
    """Parse the `# 單字` and multi-character sections of one rime dictionary."""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    start = end = None
    for i, line in enumerate(lines):
        if line.strip() == "# 單字":
            start = i
        elif start is not None and line.startswith("# 本土"):
            end = i
            break
    if start is None:
        raise ValueError(f"no # 單字 section in {path}")
    if end is None:
        end = len(lines)

    single_weight: dict[str, float] = defaultdict(float)
    n_readings: Counter = Counter()
    words: set[str] = set()
    for line in lines[start + 1:end]:
        if not line.strip() or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        text_, _code, weight = parts
        try:
            w = float(weight)
        except ValueError:
            continue
        if len(text_) == 1:
            single_weight[text_] += w
            n_readings[text_] += 1
        elif len(text_) > 1:
            words.add(text_)
    return {
        "single_weight": dict(single_weight),
        "n_readings": dict(n_readings),
        "words": words,
    }


def load_frequency_tables() -> dict:
    """Hakka-native single-character frequency weights + productivity proxy.

    The weights are summed over readings for each character, exactly as
    requested.  Missing characters receive log10(0+1)=0, a documented floor
    (they are unattested in the Hakka-calibrated dictionary, not literally
    zero-frequency in speech).  The productivity proxy counts distinct
    multi-character words containing each character across the five main
    dictionaries and their `_common` supplements.
    """
    tables: dict[str, dict] = {}
    for name in FREQ_DICTS:
        path = RIME_DIR / f"hakka_{name}.dict.yaml"
        tables[name] = _parse_rime_dict(path)

    all_words: set[str] = set()
    for name in FREQ_DICTS:
        all_words |= tables[name]["words"]
        common = RIME_DIR / f"hakka_{name}_common.dict.yaml"
        if common.exists():
            for line in common.read_text(encoding="utf-8").splitlines():
                if not line.strip() or line.startswith("#"):
                    continue
                parts = line.split("\t")
                if parts and len(parts[0]) > 1:
                    all_words.add(parts[0])

    productivity: Counter = Counter()
    for word in all_words:
        for ch in set(word):
            productivity[ch] += 1

    for name in FREQ_DICTS:
        t = tables[name]
        t["log_freq"] = {
            ch: math.log10(w + 1.0) for ch, w in t["single_weight"].items()
        }
        t["log_prod"] = {
            ch: math.log10(productivity.get(ch, 0) + 1.0) for ch in productivity
        }

    tables["_meta"] = {
        "dicts": FREQ_DICTS,
        "n_single_chars": {k: len(tables[k]["single_weight"]) for k in FREQ_DICTS},
        "n_multi_words_union": len(all_words),
        "n_productivity_chars": len(productivity),
        "core_colloquial_proxy_size": len(CORE_COLLOQUIAL),
        "weight_aggregation": "sum of weights over all readings per character",
        "missing_policy": "log10(0+1)=0 floor; missing counted in freq_missing_n",
    }
    return tables


def log_freq_for(target: str, ch: str, freq: dict) -> float:
    name = FREQ_DICT_FOR_TARGET[target]
    return float(freq[name]["log_freq"].get(ch, 0.0))


def log_freq_mean5(ch: str, freq: dict) -> float:
    vals = [float(freq[name]["log_freq"].get(ch, 0.0)) for name in FREQ_DICTS]
    return float(sum(vals) / len(vals))


def log_prod_for(ch: str, freq: dict) -> float:
    vals = [float(freq[name]["log_prod"].get(ch, 0.0)) for name in FREQ_DICTS]
    return float(max(vals)) if vals else 0.0


# ---------------------------------------------------------------------------
# Span construction
# ---------------------------------------------------------------------------

def build_spans(char_sets: dict[str, set[str]]) -> tuple[list[Span], dict]:
    core4 = set.intersection(*(char_sets[x] for x in ["mcp_002", "mcp_004", "meixian-1995", "meixian-2020"]))
    core5 = set.intersection(
        *(char_sets[x] for x in ["mcp_001", "shenzhen-baoan", "hongkong-newterritories", "huiyang-1987", "huiyang-danshui"])
    )

    spans: list[Span] = []
    # Axis 1: strict four-way core, consecutive spans + macro.
    spans += [
        Span("A1_core4_1900_1926", "A1", "Meixian core4 1900-1926", "mcp_002", "mcp_004", 1900, 1926, core4, False, "core4"),
        Span("A1_core4_1926_1995", "A1", "Meixian core4 1926-1995", "mcp_004", "meixian-1995", 1926, 1995, core4, False, "core4"),
        Span("A1_core4_1995_2020", "A1", "Meixian core4 1995-2020", "meixian-1995", "meixian-2020", 1995, 2020, core4, False, "core4"),
        Span("A1_core4_1900_2020", "A1", "Meixian core4 1900-2020", "mcp_002", "meixian-2020", 1900, 2020, core4, False, "core4"),
    ]
    # Axis 1: richer pairwise spans on their own exact intersections.
    spans += [
        Span("A1_pair_1900_1995", "A1", "Meixian pairwise 1900-1995", "mcp_002", "meixian-1995", 1900, 1995, None, False, "pairwise"),
        Span("A1_pair_1926_1995", "A1", "Meixian pairwise 1926-1995", "mcp_004", "meixian-1995", 1926, 1995, None, False, "pairwise"),
        Span("A1_pair_1995_2020", "A1", "Meixian same-city 1995-2020 (25 years)", "meixian-1995", "meixian-2020", 1995, 2020, None, True, "pairwise"),
        Span("A1_pair_1900_2020", "A1", "Meixian macro 1900-2020", "mcp_002", "meixian-2020", 1900, 2020, None, True, "pairwise"),
    ]
    # Axis 2: each descendant is a separate comparison; never pooled.
    axis2_targets = [
        ("shenzhen-baoan", 2004, "baoan", "Bao'an"),
        ("hongkong-newterritories", 2020, "hk", "Hong Kong NT"),
        ("huiyang-1987", 1987, "hy1987", "Huiyang 1987"),
        ("huiyang-danshui", 2024, "danshui", "Danshui"),
    ]
    for target, year, tag, label in axis2_targets:
        spans.append(
            Span(f"A2_1860_{tag}", "A2", f"Xin'an 1860-{label}", "mcp_001", target, 1860, year, None, True, "pairwise")
        )
    for target, year, tag, label in axis2_targets:
        spans.append(
            Span(f"A2_core5_1860_{tag}", "A2", f"Xin'an core5 1860-{label}", "mcp_001", target, 1860, year, core5, False, "core5")
        )
    # Axis 3.
    spans.append(
        Span("A3_1919_changting", "A3", "Tingzhou 1919-Changting 2023", "mcp_003", "changting", 1919, 2023, None, True, "pairwise")
    )

    meta = {
        "core4": core4,
        "core5": core5,
        "n_core4": len(core4),
        "n_core5": len(core5),
    }
    return spans, meta


# ---------------------------------------------------------------------------
# McNemar tests
# ---------------------------------------------------------------------------

def filtered_readings(lang: str, ch: str, var: Variable, readings: dict) -> list[Reading]:
    recs = readings.get((lang, ch), [])
    out: list[Reading] = []
    seen: set[tuple] = set()
    for r in recs:
        if not var.mc_match(r):
            continue
        key = _reading_key(r)
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out


def all_reading_count(lang: str, ch: str, readings: dict) -> int:
    recs = readings.get((lang, ch), [])
    return len({_reading_key(r) for r in recs})


def pick_reading(recs: Sequence[Reading], pred: Callable[[Reading], bool]) -> Reading | None:
    """Deterministically pick a representative reading satisfying pred."""
    for r in sorted(recs, key=lambda x: (x.bipa, x.mc_pos)):
        if pred(r):
            return r
    return None


def format_reading(r: Reading | None, var: Variable) -> str:
    if r is None:
        return ""
    if var.family == "tone":
        return f"{r.bipa} [T{r.tone}]"
    return r.bipa


def tone_pair(recs1: Sequence[Reading], recs2: Sequence[Reading], var: Variable) -> tuple[Reading | None, Reading | None]:
    """For tone variables, prefer an old/new pair with identical segments."""
    for r1 in sorted(recs1, key=lambda x: (x.bipa, x.mc_pos)):
        if not var.old(r1):
            continue
        for r2 in sorted(recs2, key=lambda x: (x.bipa, x.mc_pos)):
            if not var.innov(r2):
                continue
            if (r1.onset, r1.medial, r1.nucleus, r1.coda) == (r2.onset, r2.medial, r2.nucleus, r2.coda):
                return r1, r2
    return None, None


def run_test(span: Span, var: Variable, char_sets: dict[str, set[str]], readings: dict) -> TestResult | None:
    chars = span.chars(char_sets)
    if not chars:
        return None

    rows: list[dict] = []
    for ch in sorted(chars):
        r1 = filtered_readings(span.t1, ch, var, readings)
        r2 = filtered_readings(span.t2, ch, var, readings)
        if not r1 or not r2:
            continue
        i1 = any(var.innov(r) for r in r1)
        i2 = any(var.innov(r) for r in r2)
        old1 = any(var.old(r) for r in r1)
        old2 = any(var.old(r) for r in r2)

        old_r = None
        new_r = None
        if var.family == "tone":
            old_r, new_r = tone_pair(r1, r2, var)
        if old_r is None:
            old_r = pick_reading(r1, var.old)
        if old_r is None:
            old_r = pick_reading(r1, lambda r: not var.innov(r))
        if new_r is None:
            new_r = pick_reading(r2, var.innov)
        if new_r is None:
            new_r = pick_reading(r2, lambda r: not var.old(r))

        rows.append(
            {
                "char": ch,
                "i1": bool(i1),
                "i2": bool(i2),
                "old1": bool(old1),
                "old2": bool(old2),
                "new1": bool(i1),
                "new2": bool(i2),
                "n_readings_t1": all_reading_count(span.t1, ch, readings),
                "n_readings_t2": all_reading_count(span.t2, ch, readings),
                "old_bipa": format_reading(old_r, var),
                "new_bipa": format_reading(new_r, var),
                "mc_pos": (old_r.mc_pos if old_r is not None else (new_r.mc_pos if new_r is not None else "")),
            }
        )

    n = len(rows)
    if n == 0:
        return None

    a = sum(1 for r in rows if not r["i1"] and not r["i2"])
    b = sum(1 for r in rows if not r["i1"] and r["i2"])
    c = sum(1 for r in rows if r["i1"] and not r["i2"])
    d = sum(1 for r in rows if r["i1"] and r["i2"])

    old1_n = sum(1 for r in rows if r["old1"])
    old2_n = sum(1 for r in rows if r["old2"])
    strict_shift = sum(1 for r in rows if r["old1"] and not r["old2"] and r["new2"])
    variant_shift = sum(1 for r in rows if r["old1"] and r["old2"] and r["new2"])
    stable_old_feature = sum(1 for r in rows if r["old1"] and r["old2"] and not r["new2"])
    other_outcome = sum(1 for r in rows if r["old1"] and not r["old2"] and not r["new2"])

    old_rate = (c + d) / n
    new_rate = (b + d) / n
    delta = (new_rate - old_rate) * 100.0

    contrib = [1 if r["i2"] and not r["i1"] else (-1 if r["i1"] and not r["i2"] else 0) for r in rows]
    delta_ci = bootstrap_delta_ci(contrib, stable_seed(span.id, var.id))

    return TestResult(
        axis=span.axis,
        span_id=span.id,
        span_label=span.label,
        t1=span.t1,
        t2=span.t2,
        year1=span.year1,
        year2=span.year2,
        primary=span.primary,
        variable=var,
        n_chars=n,
        n_mc_chars=n,
        a=a, b=b, c=c, d=d,
        old1_n=old1_n,
        old2_n=old2_n,
        strict_shift=strict_shift,
        variant_shift=variant_shift,
        stable_old_feature=stable_old_feature,
        other_outcome=other_outcome,
        old_rate=old_rate,
        new_rate=new_rate,
        delta_pp=delta,
        old_rate_ci=wilson_ci(c + d, n),
        new_rate_ci=wilson_ci(b + d, n),
        delta_ci=delta_ci,
        mcnemar_p=exact_mcnemar(b, c),
        mcnemar_stat=mcnemar_statistic(b, c),
        char_rows=rows,
    )



def coda_outcome_distribution(span: Span, var: Variable, char_sets: dict[str, set[str]], readings: dict) -> dict:
    """Descriptive distribution of coda outcomes across MC-matched readings."""
    c1: Counter = Counter()
    c2: Counter = Counter()
    n_chars = 0
    for ch in sorted(span.chars(char_sets)):
        r1 = filtered_readings(span.t1, ch, var, readings)
        r2 = filtered_readings(span.t2, ch, var, readings)
        if not r1 or not r2:
            continue
        n_chars += 1
        c1.update((r.coda if r.coda else "∅") for r in r1)
        c2.update((r.coda if r.coda else "∅") for r in r2)
    return {
        "span_id": span.id, "axis": span.axis, "t1": span.t1, "t2": span.t2,
        "variable": var.id, "n_chars": n_chars,
        "t1_coda_counts": dict(sorted(c1.items())),
        "t2_coda_counts": dict(sorted(c2.items())),
    }


def annotate_holm(tests: list[TestResult]) -> None:
    """Attach within-span and global Holm q-values, and detect duplicate tests."""
    # Duplicate detection: identical per-character outcome vectors within a span.
    for span_id in sorted({t.span_id for t in tests}):
        span_tests = [t for t in tests if t.span_id == span_id]
        sigs: dict[str, TestResult] = {}
        for t in span_tests:
            sig = hashlib.sha1(
                repr([(r["char"], r["i1"], r["i2"]) for r in t.char_rows]).encode("utf-8")
            ).hexdigest()
            if sig in sigs:
                t.duplicate_of = sigs[sig].variable.id
            else:
                sigs[sig] = t

    # Within-span Holm family.
    for span_id in sorted({t.span_id for t in tests}):
        family = [
            t for t in tests
            if t.span_id == span_id and t.n_chars >= 5 and not t.duplicate_of
        ]
        qs = holm_adjust([t.mcnemar_p for t in family])
        for t, q in zip(family, qs):
            t.holm_q = q
            t.in_holm_family = True

    # Global Holm family (all tests with n >= 5, non-duplicate).
    family = [t for t in tests if t.n_chars >= 5 and not t.duplicate_of]
    qs = holm_adjust([t.mcnemar_p for t in family])
    for t, q in zip(family, qs):
        t.holm_q_global = q


# ---------------------------------------------------------------------------
# Logistic regression and lexical diffusion
# ---------------------------------------------------------------------------

def _ridge_irls(X: np.ndarray, y: np.ndarray, alpha: float = 1.0, max_iter: int = 100) -> np.ndarray:
    """Fast deterministic ridge logistic regression used for bootstrap refits."""
    beta = np.zeros(X.shape[1], dtype=float)
    for _ in range(max_iter):
        eta = np.clip(X @ beta, -30.0, 30.0)
        p = 1.0 / (1.0 + np.exp(-eta))
        w = np.maximum(p * (1.0 - p), 1e-8)
        H = X.T @ (X * w[:, None]) + alpha * np.eye(X.shape[1])
        g = X.T @ (y - p) - alpha * beta
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        beta_new = beta + step
        if np.max(np.abs(beta_new - beta)) < 1e-8:
            beta = beta_new
            break
        beta = beta_new
    return beta


def _fit_logit(y: np.ndarray, X: np.ndarray, seed: int) -> dict:
    """MLE Logit with a deterministic L2-ridge bootstrap fallback."""
    import statsmodels.api as sm
    from scipy.stats import norm

    n, k = X.shape
    result = {
        "beta": np.full(k, np.nan),
        "se": np.full(k, np.nan),
        "p": np.full(k, np.nan),
        "ci_low": np.full(k, np.nan),
        "ci_high": np.full(k, np.nan),
        "method": "mle",
        "converged": False,
        "pseudo_r2": math.nan,
        "llf": math.nan,
        "llnull": math.nan,
    }
    if n < 10 or y.min() == y.max():
        result["method"] = "not_estimable"
        return result

    mle_ok = False
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = sm.Logit(y, X)
            res = model.fit(disp=0, maxiter=500, method="newton")
        params = np.asarray(res.params, dtype=float)
        bse = np.asarray(res.bse, dtype=float)
        pvals = np.asarray(res.pvalues, dtype=float)
        converged = bool(res.mle_retvals.get("converged", False))
        if (
            converged
            and np.isfinite(params).all()
            and np.isfinite(bse).all()
            and np.all(bse > 0)
            and np.max(np.abs(params)) < 8.0
            and np.max(bse) < 50.0
        ):
            mle_ok = True
            ci_low = params - 1.959963984540054 * bse
            ci_high = params + 1.959963984540054 * bse
            result.update(
                beta=params,
                se=bse,
                p=pvals,
                ci_low=ci_low,
                ci_high=ci_high,
                method="mle",
                converged=True,
                llf=float(res.llf),
                llnull=float(res.llnull),
                pseudo_r2=float(1.0 - res.llf / res.llnull) if res.llnull != 0 else math.nan,
            )
    except Exception:
        mle_ok = False

    if not mle_ok:
        # L2 fallback: statsmodels regularised point estimate + fast ridge bootstrap SE.
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model = sm.Logit(y, X)
                res = model.fit_regularized(alpha=1.0, L1_wt=0.0, maxiter=2000, disp=0)
            params = np.asarray(res.params, dtype=float)
        except Exception:
            params = _ridge_irls(X, y, alpha=1.0)

        rng = np.random.default_rng(seed)
        boot: list[np.ndarray] = []
        for _ in range(300):
            idx = rng.integers(0, n, n)
            yb = y[idx]
            if yb.min() == yb.max():
                continue
            try:
                boot.append(_ridge_irls(X[idx], yb, alpha=1.0))
            except Exception:
                continue
        if len(boot) >= 30:
            B = np.asarray(boot)
            beta = np.nanmedian(B, axis=0)
            se = np.nanstd(B, axis=0, ddof=1)
            ci_low, ci_high = np.nanpercentile(B, [2.5, 97.5], axis=0)
        else:
            beta = params
            se = np.full(k, 10.0)
            ci_low = beta - 19.6
            ci_high = beta + 19.6
        se = np.where(np.isfinite(se) & (se > 0), se, 10.0)
        pvals = 2.0 * norm.sf(np.abs(beta / se))
        # Pseudo-R2 of the ridge fit (penalised log-likelihood is not reported).
        try:
            eta = np.clip(X @ beta, -30, 30)
            p = 1.0 / (1.0 + np.exp(-eta))
            llf = float(np.sum(y * np.log(np.clip(p, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1))))
            p0 = float(np.mean(y))
            llnull = float(np.sum(y * math.log(max(p0, 1e-12)) + (1 - y) * math.log(max(1 - p0, 1e-12))))
        except Exception:
            llf = llnull = math.nan
        result.update(
            beta=beta,
            se=se,
            p=pvals,
            ci_low=ci_low,
            ci_high=ci_high,
            method="ridge_bootstrap",
            converged=True,
            llf=llf,
            llnull=llnull,
            pseudo_r2=(1.0 - llf / llnull) if llnull not in (0.0, math.nan) and math.isfinite(llnull) else math.nan,
        )
    return result


def _prepare_design(rows: list[dict], span: Span, freq: dict, outcome: str = "at_risk") -> tuple:
    """Build y, X, and metadata for one regression."""
    if outcome == "at_risk":
        d = [r for r in rows if not r["i1"]]
        y = np.array([1 if r["i2"] else 0 for r in d], dtype=float)
    else:
        d = list(rows)
        y = np.array([1 if r["i1"] != r["i2"] else 0 for r in d], dtype=float)

    freq_vals = np.array([log_freq_for(span.t2, r["char"], freq) for r in d], dtype=float)
    freq_mean = float(freq_vals.mean()) if len(freq_vals) else math.nan
    freq_sd = float(freq_vals.std(ddof=1)) if len(freq_vals) > 1 else 0.0
    freq_centered = freq_vals - (freq_mean if math.isfinite(freq_mean) else 0.0)
    multi = np.array([1 if r["n_readings_t1"] > 1 else 0 for r in d], dtype=float)
    core = np.array([1 if r["char"] in CORE_COLLOQUIAL else 0 for r in d], dtype=float)

    X = np.column_stack([np.ones(len(d)), freq_centered, multi, core])
    meta = {
        "n_obs": len(d),
        "n_shifted": int(y.sum()),
        "n_conservative": int((1 - y).sum()),
        "freq_mean": freq_mean,
        "freq_sd": freq_sd,
        "freq_missing_n": int(sum(1 for r in d if log_freq_for(span.t2, r["char"], freq) == 0.0)),
        "freq_vals": freq_vals,
        "multi": multi,
        "core": core,
        "rows": d,
        "y": y,
    }
    return y, X, meta


def _model_terms(X: np.ndarray) -> tuple[np.ndarray, list[str]]:
    """Drop constant predictors (except the intercept) to avoid singular fits."""
    names = ["const", "log_hakka_freq", "has_multiple_readings_t1", "is_core_colloquial_proxy"]
    keep = [0]
    for j in range(1, X.shape[1]):
        if np.std(X[:, j]) > 1e-12:
            keep.append(j)
    return X[:, keep], [names[j] for j in keep]


def fit_regression_for_test(t: TestResult, freq: dict, outcome: str = "at_risk",
                            sample: str = "primary",
                            min_conservative: int = 15) -> dict | None:
    if t.duplicate_of:
        return None
    y, X, meta = _prepare_design(t.char_rows, Span(
        id=t.span_id, axis=t.axis, label=t.span_label, t1=t.t1, t2=t.t2,
        year1=t.year1, year2=t.year2, primary=t.primary
    ), freq, outcome=outcome)

    if meta["n_shifted"] < 15 or meta["n_conservative"] < min_conservative:
        return None
    if np.std(meta["freq_vals"]) <= 1e-12:
        return None

    Xk, terms = _model_terms(X)
    fit = _fit_logit(y, Xk, stable_seed("reg", t.span_id, t.variable.id, outcome))

    def term(name: str) -> tuple[float, float, float, float, float]:
        if name not in terms:
            return (math.nan, math.nan, math.nan, math.nan, math.nan)
        j = terms.index(name)
        b = float(fit["beta"][j])
        se = float(fit["se"][j])
        p = float(fit["p"][j])
        lo = float(fit["ci_low"][j])
        hi = float(fit["ci_high"][j])
        return b, se, p, lo, hi

    b_f, se_f, p_f, lo_f, hi_f = term("log_hakka_freq")
    b_m, se_m, p_m, _, _ = term("has_multiple_readings_t1")
    b_c, se_c, p_c, _, _ = term("is_core_colloquial_proxy")

    from scipy.stats import mannwhitneyu, spearmanr

    f = meta["freq_vals"]
    yy = meta["y"]
    if len(f) > 2 and yy.min() != yy.max():
        mwu = mannwhitneyu(f[yy == 1], f[yy == 0], alternative="two-sided", method="auto")
        mwu_u = float(mwu.statistic)
        mwu_p = float(mwu.pvalue)
        n1 = int((yy == 1).sum())
        n0 = int((yy == 0).sum())
        mwu_r = float(2.0 * mwu_u / (n1 * n0) - 1.0) if n1 and n0 else math.nan
        sp = spearmanr(f, yy)
        sp_rho = float(sp.statistic)
        sp_p = float(sp.pvalue)
    else:
        mwu_u = mwu_p = mwu_r = sp_rho = sp_p = math.nan

    # Robustness: alternative frequency source (mean of all five dicts).
    alt_vals = np.array([log_freq_mean5(r["char"], freq) for r in meta["rows"]], dtype=float)
    b_alt = p_alt = math.nan
    if np.std(alt_vals) > 1e-12:
        X_alt = X.copy()
        X_alt[:, 1] = alt_vals - alt_vals.mean()
        Xk_alt, terms_alt = _model_terms(X_alt)
        fit_alt = _fit_logit(y, Xk_alt, stable_seed("reg_alt", t.span_id, t.variable.id, outcome))
        if "log_hakka_freq" in terms_alt:
            j = terms_alt.index("log_hakka_freq")
            b_alt = float(fit_alt["beta"][j])
            p_alt = float(fit_alt["p"][j])

    # Robustness: productivity proxy (Spearman only).
    prod_vals = np.array([log_prod_for(r["char"], freq) for r in meta["rows"]], dtype=float)
    if np.std(prod_vals) > 1e-12 and yy.min() != yy.max():
        sp_prod = spearmanr(prod_vals, yy)
        prod_rho = float(sp_prod.statistic)
        prod_p = float(sp_prod.pvalue)
    else:
        prod_rho = prod_p = math.nan

    beta_f = b_f
    if math.isfinite(beta_f):
        direction = "High-Frequency-First" if beta_f > 0 else "Low-Frequency-First"
    else:
        direction = "Undetermined"

    return {
        "sample": sample,
        "axis": t.axis,
        "span_id": t.span_id,
        "span_label": t.span_label,
        "t1": t.t1,
        "t2": t.t2,
        "year1": t.year1,
        "year2": t.year2,
        "variable": t.variable.id,
        "variable_label": t.variable.label,
        "short_label": t.variable.short_label,
        "family": t.variable.family,
        "transcription_sensitive": t.variable.transcription_sensitive,
        "n_obs": meta["n_obs"],
        "n_shifted": meta["n_shifted"],
        "n_conservative": meta["n_conservative"],
        "n_reverted": t.c,
        "n_skipped_already_innovative": t.d,
        "freq_dict": FREQ_DICT_FOR_TARGET[t.t2],
        "freq_mean": meta["freq_mean"],
        "freq_sd": meta["freq_sd"],
        "freq_missing_n": meta["freq_missing_n"],
        "freq_missing_pct": (100.0 * meta["freq_missing_n"] / meta["n_obs"]) if meta["n_obs"] else math.nan,
        "beta_freq": beta_f,
        "se_freq": se_f,
        "p_freq": p_f,
        "or_freq": math.exp(beta_f) if math.isfinite(beta_f) and beta_f < 700 else math.nan,
        "or_ci_low": math.exp(lo_f) if math.isfinite(lo_f) and lo_f < 700 else math.nan,
        "or_ci_high": math.exp(hi_f) if math.isfinite(hi_f) and hi_f < 700 else math.nan,
        "beta_multi": b_m,
        "se_multi": se_m,
        "p_multi": p_m,
        "beta_core": b_c,
        "se_core": se_c,
        "p_core": p_c,
        "mwu_U": mwu_u,
        "mwu_p": mwu_p,
        "mwu_effect_r": mwu_r,
        "spearman_rho": sp_rho,
        "spearman_p": sp_p,
        "beta_freq_alt5": b_alt,
        "p_freq_alt5": p_alt,
        "spearman_rho_prod": prod_rho,
        "spearman_p_prod": prod_p,
        "method": fit["method"],
        "converged": fit["converged"],
        "pseudo_r2": fit["pseudo_r2"],
        "n_model_terms": len(terms),
        "terms": terms,
        "direction": direction,
        "transcription_note": t.variable.notes,
        "sample_note": ("" if sample != "secondary_any_change" else
                        "any-change outcome (gains + reversions); sign is not a directional HFF/LFF test"),
    }


def fit_pooled_span(span: Span, tests: Sequence[TestResult], freq: dict) -> dict | None:
    """Char-level overall change rate for a primary span (one row per span)."""
    span_tests = [t for t in tests if t.span_id == span.id and not t.duplicate_of]
    if not span_tests:
        return None

    chars: dict[str, dict] = {}
    for t in span_tests:
        for r in t.char_rows:
            rec = chars.setdefault(r["char"], {
                "char": r["char"],
                "at_risk": False,
                "gain": False,
                "n_readings_t1": r["n_readings_t1"],
            })
            if not r["i1"]:
                rec["at_risk"] = True
                if r["i2"]:
                    rec["gain"] = True

    d = [v for v in chars.values() if v["at_risk"]]
    if len(d) < 10:
        return None
    y = np.array([1 if v["gain"] else 0 for v in d], dtype=float)
    if y.sum() < 15 or (1 - y).sum() < 15:
        return None

    freq_vals = np.array([log_freq_for(span.t2, v["char"], freq) for v in d], dtype=float)
    if np.std(freq_vals) <= 1e-12:
        return None
    multi = np.array([1 if v["n_readings_t1"] > 1 else 0 for v in d], dtype=float)
    core = np.array([1 if v["char"] in CORE_COLLOQUIAL else 0 for v in d], dtype=float)
    X = np.column_stack([np.ones(len(d)), freq_vals - freq_vals.mean(), multi, core])
    Xk, terms = _model_terms(X)
    fit = _fit_logit(y, Xk, stable_seed("pooled", span.id))

    def term(name):
        if name not in terms:
            return (math.nan,) * 5
        j = terms.index(name)
        return (float(fit["beta"][j]), float(fit["se"][j]), float(fit["p"][j]),
                float(fit["ci_low"][j]), float(fit["ci_high"][j]))

    b_f, se_f, p_f, lo_f, hi_f = term("log_hakka_freq")
    from scipy.stats import mannwhitneyu, spearmanr
    mwu = mannwhitneyu(freq_vals[y == 1], freq_vals[y == 0], alternative="two-sided")
    n1, n0 = int((y == 1).sum()), int((y == 0).sum())
    mwu_r = float(2.0 * float(mwu.statistic) / (n1 * n0) - 1.0)
    sp = spearmanr(freq_vals, y)
    return {
        "sample": "pooled_span",
        "axis": span.axis,
        "span_id": span.id,
        "span_label": span.label,
        "t1": span.t1,
        "t2": span.t2,
        "year1": span.year1,
        "year2": span.year2,
        "variable": "ANY_INNOVATION",
        "variable_label": "Any innovation gained across all applicable variables",
        "short_label": "Any innovation",
        "family": "pooled",
        "transcription_sensitive": False,
        "n_obs": len(d),
        "n_shifted": int(y.sum()),
        "n_conservative": int((1 - y).sum()),
        "n_reverted": 0,
        "n_skipped_already_innovative": 0,
        "freq_dict": FREQ_DICT_FOR_TARGET[span.t2],
        "freq_mean": float(freq_vals.mean()),
        "freq_sd": float(freq_vals.std(ddof=1)),
        "freq_missing_n": int(sum(1 for v in d if log_freq_for(span.t2, v["char"], freq) == 0.0)),
        "freq_missing_pct": 100.0 * sum(1 for v in d if log_freq_for(span.t2, v["char"], freq) == 0.0) / len(d),
        "beta_freq": b_f,
        "se_freq": se_f,
        "p_freq": p_f,
        "or_freq": math.exp(b_f) if math.isfinite(b_f) else math.nan,
        "or_ci_low": math.exp(lo_f) if math.isfinite(lo_f) else math.nan,
        "or_ci_high": math.exp(hi_f) if math.isfinite(hi_f) else math.nan,
        "beta_multi": term("has_multiple_readings_t1")[0],
        "se_multi": term("has_multiple_readings_t1")[1],
        "p_multi": term("has_multiple_readings_t1")[2],
        "beta_core": term("is_core_colloquial_proxy")[0],
        "se_core": term("is_core_colloquial_proxy")[1],
        "p_core": term("is_core_colloquial_proxy")[2],
        "mwu_U": float(mwu.statistic),
        "mwu_p": float(mwu.pvalue),
        "mwu_effect_r": mwu_r,
        "spearman_rho": float(sp.statistic),
        "spearman_p": float(sp.pvalue),
        "beta_freq_alt5": math.nan,
        "p_freq_alt5": math.nan,
        "spearman_rho_prod": math.nan,
        "spearman_p_prod": math.nan,
        "method": fit["method"],
        "converged": fit["converged"],
        "pseudo_r2": fit["pseudo_r2"],
        "n_model_terms": len(terms),
        "terms": terms,
        "direction": "High-Frequency-First" if b_f > 0 else "Low-Frequency-First",
        "transcription_note": "",
    }


def apply_regression_holm(rows: list[dict]) -> None:
    for sample in ("primary", "primary_relaxed", "secondary_any_change", "pooled_span"):
        fam = [r for r in rows if r["sample"] == sample]
        if not fam:
            continue
        q_f = holm_adjust([r["p_freq"] for r in fam])
        q_m = holm_adjust([r["mwu_p"] for r in fam])
        q_s = holm_adjust([r["spearman_p"] for r in fam])
        for r, qf, qm, qs in zip(fam, q_f, q_m, q_s):
            r["q_freq"] = qf
            r["q_mwu"] = qm
            r["q_spearman"] = qs


def classify_regressions(rows: list[dict]) -> None:
    for r in rows:
        beta = r.get("beta_freq", math.nan)
        qf = r.get("q_freq", math.nan)
        p = r.get("p_freq", math.nan)
        qm = r.get("q_mwu", math.nan)
        mwu_r = r.get("mwu_effect_r", math.nan)
        if math.isfinite(beta):
            direction = "High-Frequency-First" if beta > 0 else "Low-Frequency-First"
        else:
            direction = "Undetermined"
        r["direction"] = direction

        if math.isfinite(qf) and qf < 0.05:
            r["classification"] = direction
        elif math.isfinite(p) and p < 0.05:
            r["classification"] = f"raw-only: {direction}"
        else:
            r["classification"] = "No significant frequency effect"

        if math.isfinite(qm) and qm < 0.05 and math.isfinite(mwu_r):
            mwu_dir = "High-Frequency-First" if mwu_r > 0 else "Low-Frequency-First"
            r["classification_mwu"] = mwu_dir
        elif math.isfinite(r.get("mwu_p", math.nan)) and r["mwu_p"] < 0.05 and math.isfinite(mwu_r):
            r["classification_mwu"] = f"raw-only: {'High-Frequency-First' if mwu_r > 0 else 'Low-Frequency-First'}"
        else:
            r["classification_mwu"] = "No significant frequency effect"

        if r["classification"] == "No significant frequency effect" and r["classification_mwu"] == "No significant frequency effect":
            r["classification_consensus"] = "ns"
        elif r["classification"].startswith(direction) and r["classification_mwu"] == direction:
            r["classification_consensus"] = "robust: " + direction
        elif direction in r["classification"] and direction in r["classification_mwu"]:
            r["classification_consensus"] = "partial: " + direction
        elif "High-Frequency-First" in (r["classification"] + r["classification_mwu"]) and \
             "Low-Frequency-First" in (r["classification"] + r["classification_mwu"]):
            r["classification_consensus"] = "discordant"
        else:
            r["classification_consensus"] = "ns"


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------

def _setup_matplotlib():
    os.environ.setdefault("MPLCONFIGDIR", str(HERE / ".mplconfig"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import rcParams

    rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 8,
        "axes.titlesize": 9,
        "axes.labelsize": 8,
        "xtick.labelsize": 7,
        "ytick.labelsize": 7,
        "legend.fontsize": 6.3,
        "figure.dpi": 120,
        "savefig.dpi": 300,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })
    return plt


def _balanced_rates(
    chars: set[str],
    times: Sequence[str],
    var: Variable,
    readings: dict,
) -> tuple[list[float], list[tuple[float, float]], int]:
    """Rates at each time on characters with a filtered reading at *all* times."""
    balanced: list[str] = []
    for ch in sorted(chars):
        recs = [filtered_readings(t, ch, var, readings) for t in times]
        if all(recs):
            balanced.append(ch)
    if not balanced:
        return [], [], 0
    rates: list[float] = []
    cis: list[tuple[float, float]] = []
    for t in times:
        k = sum(1 for ch in balanced if any(var.innov(r) for r in filtered_readings(t, ch, var, readings)))
        rates.append(k / len(balanced))
        cis.append(wilson_ci(k, len(balanced)))
    return rates, cis, len(balanced)


def make_fig6(tests: list[TestResult], char_sets: dict[str, set[str]], readings: dict, out: Path) -> dict:
    plt = _setup_matplotlib()
    import matplotlib.patches as mpatches
    from matplotlib.lines import Line2D

    palette = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9"]

    def top_vars(span_ids: Sequence[str], k: int = 3, min_n: int = 15) -> list[TestResult]:
        pool = [t for t in tests if t.span_id in span_ids and t.n_chars >= min_n and not t.duplicate_of]
        sig = [t for t in pool if math.isfinite(t.holm_q) and t.holm_q < 0.05]
        source = sig if sig else pool
        source = sorted(source, key=lambda t: (-abs(t.delta_pp), t.variable.id))
        seen = set()
        out: list[TestResult] = []
        for t in source:
            if t.variable.id in seen:
                continue
            seen.add(t.variable.id)
            out.append(t)
            if len(out) >= k:
                break
        return out

    fig, axes = plt.subplots(2, 3, figsize=(11.2, 6.6))
    axes = axes.ravel()

    panels = [
        ("(a) Meixian macro 1900-2020\nstrict 4-way core", ["A1_core4_1900_2020", "A1_core4_1900_1926", "A1_core4_1926_1995", "A1_core4_1995_2020"],
         ["mcp_002", "mcp_004", "meixian-1995", "meixian-2020"], "core4"),
        ("(b) Meixian same-city 1995-2020\n25-year clean comparison", ["A1_pair_1995_2020"],
         ["meixian-1995", "meixian-2020"], "pair"),
        ("(c) Xin'an 1860 -> Bao'an\nsame historical county", ["A2_1860_baoan"],
         ["mcp_001", "shenzhen-baoan"], "pair"),
        ("(d) Xin'an 1860 -> Hong Kong NT\nsame historical county", ["A2_1860_hk"],
         ["mcp_001", "hongkong-newterritories"], "pair"),
        ("(e) Xin'an 1860 -> Huiyang 1987 / Danshui\nseparate comparisons, never pooled", ["A2_1860_hy1987", "A2_1860_danshui"],
         ["mcp_001", "huiyang-1987", "huiyang-danshui"], "e"),
        ("(f) Tingzhou 1919 -> Changting 2023\nGospel vs modern dictionary", ["A3_1919_changting"],
         ["mcp_003", "changting"], "pair"),
    ]

    for ax, (title, span_ids, times, kind) in zip(axes, panels):
        selected = top_vars(span_ids, 3)
        if not selected:
            ax.text(0.5, 0.5, "No applicable test", ha="center", va="center", transform=ax.transAxes)
            ax.set_title(title, loc="left")
            continue

        if kind == "e":
            # Two descendants, separate lines.  Select variables significant in either.
            selected = top_vars(["A2_1860_hy1987", "A2_1860_danshui"], 2, min_n=10)
            handles = []
            for vi, t in enumerate(selected):
                for di, (target, year, tag, linestyle) in enumerate([
                    ("huiyang-1987", 1987, "hy1987", "-"),
                    ("huiyang-danshui", 2024, "danshui", "--"),
                ]):
                    chars = char_sets["mcp_001"] & char_sets[target]
                    rates, cis, nbal = _balanced_rates(chars, ["mcp_001", target], t.variable, readings)
                    if not rates:
                        continue
                    xs = [1860, year]
                    ys = rates
                    yerr = [[max(0.0, ys[i] - cis[i][0]) for i in range(len(ys))],
                            [max(0.0, cis[i][1] - ys[i]) for i in range(len(ys))]]
                    ax.errorbar(xs, ys, yerr=yerr, marker="o", ms=3.2, lw=1.3,
                                color=palette[vi], linestyle=linestyle, capsize=2.2, alpha=0.95)
                    handles.append(Line2D([0], [0], color=palette[vi], linestyle=linestyle, marker="o", ms=3,
                                          label=f"{t.variable.short_label} ({'1987' if di == 0 else '2024'}, n={nbal})"))
            if handles:
                ax.legend(handles=handles, loc="best", frameon=False, handlelength=1.6)
        else:
            for vi, t in enumerate(selected):
                chars = set(char_sets[times[0]])
                for tt in times[1:]:
                    chars &= char_sets[tt]
                rates, cis, nbal = _balanced_rates(chars, times, t.variable, readings)
                if not rates:
                    continue
                xs = [SLICES[tt][1] for tt in times]
                yerr = [[max(0.0, rates[i] - cis[i][0]) for i in range(len(rates))],
                        [max(0.0, cis[i][1] - rates[i]) for i in range(len(rates))]]
                ax.errorbar(xs, rates, yerr=yerr, marker="o", ms=3.2, lw=1.4,
                            color=palette[vi], capsize=2.2, alpha=0.95,
                            label=f"{t.variable.short_label} (n={nbal}, q={fmt_p(t.holm_q)})")
            ax.legend(loc="best", frameon=False, handlelength=1.6)

        ax.set_ylim(-0.03, 1.03)
        ax.set_ylabel("Proportion with innovative variant")
        ax.set_xlabel("Year")
        any_sig = any(math.isfinite(t.holm_q) and t.holm_q < 0.05 for t in selected) if selected else False
        title_text = title if (any_sig or not selected) else title + "\n(no Holm-significant shift)"
        ax.set_title(title_text, loc="left")
        ax.grid(axis="y", alpha=0.18, lw=0.5)

    fig.suptitle("Figure 6. Real-time sound change across three Hakka micro-areal axes (1860-2024)",
                 fontsize=10, y=0.995)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    pdf = out / "fig6_diachronic_trajectories.pdf"
    png = out / "fig6_diachronic_trajectories.png"
    fig.savefig(pdf, bbox_inches="tight", metadata={"CreationDate": None})
    fig.savefig(png, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return {"pdf": str(pdf), "png": str(png)}


def make_fig7(regressions: list[dict], out: Path) -> dict:
    plt = _setup_matplotlib()
    import matplotlib.patches as mpatches

    primary = [r for r in regressions if r["sample"] in ("primary", "primary_relaxed") and math.isfinite(r.get("beta_freq", math.nan))]
    if not primary:
        primary = [r for r in regressions if math.isfinite(r.get("beta_freq", math.nan))]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 6.2), gridspec_kw={"width_ratios": [1.0, 1.25]})

    # ---- Panel (a): frequency-quartile adoption curves ---------------------
    def _classified(r, direction):
        return (r.get("classification", "").startswith(direction)
                or r.get("classification_mwu", "").startswith(direction))

    hff = [r for r in primary if r["beta_freq"] > 0 and _classified(r, "High-Frequency-First")]
    lff = [r for r in primary if r["beta_freq"] < 0 and _classified(r, "Low-Frequency-First")]
    # Keep changes with enough observations; quartiles need >= 8 chars.
    hff = [r for r in hff if r["n_obs"] >= 16]
    lff = [r for r in lff if r["n_obs"] >= 16]

    def quartile_curve(r: dict) -> list[float] | None:
        # Reconstruct per-character frequency and outcome from the stored summaries
        # is not possible; the curve is computed in main() and passed via a private key.
        return r.get("_quartiles")

    # Curves are precomputed in main() and stored under _quartiles.
    for group, color, name in [(hff, "#0072B2", "High-Frequency-First (beta > 0)"),
                               (lff, "#D55E00", "Low-Frequency-First (beta < 0)")]:
        curves = [q for q in (r.get("_quartiles") for r in group) if q]
        for q in curves:
            ax1.plot([1, 2, 3, 4], q, color=color, alpha=0.22, lw=0.8)
        if curves:
            import numpy as np
            arr = np.array(curves, dtype=float)
            mean = np.nanmean(arr, axis=0)
            se = np.nanstd(arr, axis=0, ddof=1) / np.sqrt(np.sum(np.isfinite(arr), axis=0)) if len(curves) > 1 else np.zeros(4)
            ax1.errorbar([1, 2, 3, 4], mean, yerr=1.96 * se, color=color, marker="o", ms=4,
                         lw=2.0, capsize=3, label=f"{name}, n={len(curves)}")
    ax1.set_xticks([1, 2, 3, 4])
    ax1.set_xticklabels(["Q1\n(low)", "Q2", "Q3", "Q4\n(high)"])
    ax1.set_xlabel("Hakka-native character-frequency quartile")
    ax1.set_ylabel("Adoption rate of the innovative variant")
    ax1.set_ylim(-0.03, 1.03)
    ax1.set_title("(a) Frequency-quartile adoption curves", loc="left")
    ax1.grid(axis="y", alpha=0.18, lw=0.5)
    ax1.legend(loc="best", frameon=False)

    # ---- Panel (b): forest plot -------------------------------------------
    rows = sorted(
        [r for r in primary if math.isfinite(r.get("or_freq", math.nan)) and math.isfinite(r.get("or_ci_low", math.nan))],
        key=lambda r: (r["beta_freq"], r["variable"]),
    )
    colors = {"A1": "#0072B2", "A2": "#D55E00", "A3": "#009E73"}
    ypos = list(range(len(rows)))
    for y, r in zip(ypos, rows):
        color = colors.get(r["axis"], "#333333")
        sig = math.isfinite(r.get("q_mwu", math.nan)) and r["q_mwu"] < 0.05
        marker = "o" if sig else "o"
        face = color if sig else "white"
        ax2.errorbar(
            r["or_freq"], y,
            xerr=[[max(0.0, r["or_freq"] - r["or_ci_low"])], [max(0.0, r["or_ci_high"] - r["or_freq"])]],
            fmt=marker, ms=4.2, color=color, ecolor=color, elinewidth=0.9, capsize=2.0,
            markerfacecolor=face, markeredgecolor=color,
        )
    ax2.axvline(1.0, color="#444444", lw=0.9, linestyle="--")
    ax2.set_xscale("log")
    ax2.set_yticks(ypos)
    labels = [f"{r['short_label']}{' [relaxed]' if r['sample'] == 'primary_relaxed' else ''} "
              f"[{r['axis']}] (n={r['n_obs']})" for r in rows]
    ax2.set_yticklabels(labels, fontsize=6.2)
    ax2.set_xlabel("Odds ratio per 1 log10 unit of Hakka-native frequency (95% CI)")
    ax2.set_title("(b) Forest plot of beta_freq across qualifying changes", loc="left")
    ax2.grid(axis="x", alpha=0.18, lw=0.5)
    handles = [
        mpatches.Patch(color=colors["A1"], label="Axis 1 Meixian"),
        mpatches.Patch(color=colors["A2"], label="Axis 2 Xin'an"),
        mpatches.Patch(color=colors["A3"], label="Axis 3 Tingzhou"),
        mpatches.Patch(facecolor="white", edgecolor="#333333", label="open: q_MWU >= 0.05"),
    ]
    ax2.legend(handles=handles, loc="lower right", frameon=False, fontsize=6.2)

    fig.suptitle("Figure 7. Quantitative test of lexical diffusion: frequency effects across sound changes",
                 fontsize=10, y=0.995)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    pdf = out / "fig7_lexical_diffusion.pdf"
    png = out / "fig7_lexical_diffusion.png"
    fig.savefig(pdf, bbox_inches="tight", metadata={"CreationDate": None})
    fig.savefig(png, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return {"pdf": str(pdf), "png": str(png)}


def attach_quartiles(regressions: list[dict], tests_by_id: dict[str, TestResult], freq: dict) -> None:
    """Compute per-change frequency-quartile adoption curves for Figure 7(a)."""
    for r in regressions:
        if r["sample"] not in ("primary", "primary_relaxed"):
            continue
        key = f"{r['span_id']}|{r['variable']}"
        t = tests_by_id.get(key)
        if t is None:
            r["_quartiles"] = None
            continue
        d = [x for x in t.char_rows if not x["i1"]]
        if len(d) < 16:
            r["_quartiles"] = None
            continue
        vals = np.array([log_freq_for(t.t2, x["char"], freq) for x in d], dtype=float)
        y = np.array([1 if x["i2"] else 0 for x in d], dtype=float)
        # Quartiles with duplicate-edge handling.
        try:
            q = pd.qcut(vals, 4, labels=False, duplicates="drop")
        except Exception:
            r["_quartiles"] = None
            continue
        if len(np.unique(q)) < 4:
            r["_quartiles"] = None
            continue
        curve = []
        ok = True
        for qi in range(4):
            mask = q == qi
            if mask.sum() < 3:
                ok = False
                break
            curve.append(float(y[mask].mean()))
        r["_quartiles"] = curve if ok else None


# ---------------------------------------------------------------------------
# Output writers
# ---------------------------------------------------------------------------

def write_tsv(path: Path, columns: Sequence[str], rows: Sequence[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(columns), delimiter="\t",
                                lineterminator="\n", quoting=csv.QUOTE_MINIMAL, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            clean = {}
            for c in columns:
                v = row.get(c, "")
                if isinstance(v, float):
                    clean[c] = fmt_float(v, 10)
                elif v is None:
                    clean[c] = "NA"
                else:
                    clean[c] = str(v).replace("\t", " ").replace("\n", " ")
            writer.writerow(clean)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def input_hashes() -> dict:
    files = [FORMS_CSV, LANGUAGES_CSV, PARAMETERS_CSV, MC_TSV_GZ]
    files += [RIME_DIR / f"hakka_{n}.dict.yaml" for n in FREQ_DICTS]
    files += [RIME_DIR / f"hakka_{n}_common.dict.yaml" for n in FREQ_DICTS
              if (RIME_DIR / f"hakka_{n}_common.dict.yaml").exists()]
    return {str(p): sha256_file(p) for p in files}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="WP4/RQ4 diachronic Hakka sound-change pipeline")
    parser.add_argument("--out-dir", type=str, default=str(DEFAULT_OUT))
    parser.add_argument("--skip-figures", action="store_true")
    parser.add_argument("--skip-summary", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    def log(msg: str) -> None:
        if not args.quiet:
            print(msg, flush=True)

    log("[1/8] loading forms and applying filters ...")
    forms, forms_registered, audit = load_forms(include_simplified=False)

    char_sets: dict[str, set[str]] = {
        lang: set(forms[forms["Language_ID"] == lang]["char"]) for lang in SLICES
    }
    registered_sets: dict[str, set[str]] = {
        lang: set(forms_registered[forms_registered["Language_ID"] == lang]["char"]) for lang in SLICES
    }

    log("[2/8] loading Middle Chinese alignment ...")
    readings, mc_chars, _ = load_mc()

    # Report multi-reading sets explicitly (characters with >1 distinct MC reading).
    for lang in SLICES:
        counts = []
        for ch in sorted(char_sets[lang]):
            counts.append(len({_reading_key(r) for r in readings.get((lang, ch), [])}))
        counts = [c for c in counts if c > 0]
        audit["slices"][lang]["n_chars_multi_reading"] = int(sum(1 for c in counts if c > 1))
        audit["slices"][lang]["mean_readings_per_char"] = (
            float(sum(counts) / len(counts)) if counts else 0.0
        )
        audit["slices"][lang]["n_readings_total"] = int(sum(counts))

    spans, span_meta = build_spans(char_sets)
    registered_core4 = set.intersection(*(registered_sets[x] for x in ["mcp_002", "mcp_004", "meixian-1995", "meixian-2020"]))
    registered_core5 = set.intersection(
        *(registered_sets[x] for x in ["mcp_001", "shenzhen-baoan", "hongkong-newterritories", "huiyang-1987", "huiyang-danshui"])
    )

    log("[3/8] building variables and running exact McNemar tests ...")
    variables = make_variables()
    tests: list[TestResult] = []
    for span in spans:
        for var in variables:
            if span.axis not in var.axes:
                continue
            t = run_test(span, var, char_sets, readings)
            if t is not None:
                tests.append(t)
    annotate_holm(tests)

    log("[4/8] extracting Hakka-native frequency weights ...")
    freq = load_frequency_tables()

    log("[5/8] fitting lexical-diffusion regressions ...")
    primary_spans = {s.id for s in spans if s.primary}
    regressions: list[dict] = []
    for t in tests:
        if t.span_id not in primary_spans or t.duplicate_of:
            continue
        b, a, c, d = t.b, t.a, t.c, t.d
        if b >= 15 and a >= 15:
            r = fit_regression_for_test(t, freq, outcome="at_risk", sample="primary")
            if r is not None:
                regressions.append(r)
        elif b >= 15 and a >= 5:
            r = fit_regression_for_test(t, freq, outcome="at_risk", sample="primary_relaxed", min_conservative=5)
            if r is not None:
                regressions.append(r)
        elif (b + c) >= 15 and (a + d) >= 15:
            r = fit_regression_for_test(t, freq, outcome="any_change", sample="secondary_any_change")
            if r is not None:
                regressions.append(r)

    for span in spans:
        if not span.primary:
            continue
        r = fit_pooled_span(span, tests, freq)
        if r is not None:
            regressions.append(r)

    apply_regression_holm(regressions)
    classify_regressions(regressions)

    tests_by_id = {f"{t.span_id}|{t.variable.id}": t for t in tests}
    attach_quartiles(regressions, tests_by_id, freq)

    coda_outcomes = []
    for span in spans:
        for vid in ("ru_stop_loss", "nasal_m_loss", "nasal_n_loss", "nasal_ng_fronting"):
            var = next((v for v in variables if v.id == vid), None)
            if var is None or span.axis not in var.axes:
                continue
            coda_outcomes.append(coda_outcome_distribution(span, var, char_sets, readings))

    log("[6/8] building character-level examples ...")
    examples: list[dict] = []
    seen_examples: set[tuple[str, str, str]] = set()
    sig_tests = [t for t in tests if math.isfinite(t.holm_q) and t.holm_q < 0.05 and t.n_chars >= 10]
    sig_tests = sorted(sig_tests, key=lambda t: (-abs(t.delta_pp), t.axis, t.span_id, t.variable.id))
    for t in sig_tests:
        gained = [r for r in t.char_rows if not r["i1"] and r["i2"] and r["old_bipa"] and r["new_bipa"]]
        shifted = [r for r in t.char_rows if r["old1"] and not r["old2"] and r["old_bipa"]]
        seen_here: set[str] = set()
        for r in sorted(gained, key=lambda x: x["char"])[:3]:
            if r["char"] in seen_here:
                continue
            key = (r["char"], t.axis, t.variable.id)
            if key in seen_examples:
                continue
            seen_here.add(r["char"])
            seen_examples.add(key)
            examples.append({
                "char": r["char"],
                "axis": t.axis,
                "variable": t.variable.id,
                "old_bipa": r["old_bipa"],
                "new_bipa": r["new_bipa"],
                "hakka_freq": log_freq_for(t.t2, r["char"], freq),
                "mc_pos": r["mc_pos"],
            })
        for r in sorted(shifted, key=lambda x: x["char"])[:2]:
            if r["char"] in seen_here:
                continue
            key = (r["char"], t.axis, t.variable.id)
            if key in seen_examples:
                continue
            if not r["old_bipa"] or not r["new_bipa"]:
                continue
            seen_here.add(r["char"])
            seen_examples.add(key)
            examples.append({
                "char": r["char"],
                "axis": t.axis,
                "variable": t.variable.id,
                "old_bipa": r["old_bipa"],
                "new_bipa": r["new_bipa"],
                "hakka_freq": log_freq_for(t.t2, r["char"], freq),
                "mc_pos": r["mc_pos"],
            })

    log("[7/8] writing JSON and TSV outputs ...")
    # ---- TSV: all McNemar tests ----
    change_cols = [
        "axis", "span_id", "span_label", "t1", "t2", "year1", "year2", "primary_span",
        "variable", "variable_label", "family", "n_chars", "n_mc_chars",
        "old_rate", "new_rate", "delta_pp", "n_innovated", "n_reverted",
        "n_both_old", "n_both_new", "n_strict_shift", "n_variant_shift",
        "n_stable_old_feature", "n_other_outcome",
        "n_old_feature_t1", "n_old_feature_t2",
        "old_feature_rate_t1", "old_feature_rate_t2",
        "mcnemar_b", "mcnemar_c", "mcnemar_p_exact", "mcnemar_stat",
        "holm_q", "holm_q_global", "in_holm_family", "duplicate_of", "sig_holm",
        "old_rate_ci_low", "old_rate_ci_high", "new_rate_ci_low", "new_rate_ci_high",
        "delta_ci_low", "delta_ci_high", "transcription_sensitive", "notes",
    ]
    change_rows = []
    for t in sorted(tests, key=lambda x: (x.axis, x.span_id, x.variable.id)):
        change_rows.append({
            "axis": t.axis,
            "span_id": t.span_id,
            "span_label": t.span_label,
            "t1": t.t1, "t2": t.t2, "year1": t.year1, "year2": t.year2,
            "primary_span": t.primary,
            "variable": t.variable.id,
            "variable_label": t.variable.label,
            "family": t.variable.family,
            "n_chars": t.n_chars,
            "n_mc_chars": t.n_mc_chars,
            "old_rate": t.old_rate, "new_rate": t.new_rate, "delta_pp": t.delta_pp,
            "n_innovated": t.b, "n_reverted": t.c,
            "n_both_old": t.a, "n_both_new": t.d,
            "n_strict_shift": t.strict_shift,
            "n_variant_shift": t.variant_shift,
            "n_stable_old_feature": t.stable_old_feature,
            "n_other_outcome": t.other_outcome,
            "n_old_feature_t1": t.old1_n,
            "n_old_feature_t2": t.old2_n,
            "old_feature_rate_t1": (t.old1_n / t.n_chars) if t.n_chars else math.nan,
            "old_feature_rate_t2": (t.old2_n / t.n_chars) if t.n_chars else math.nan,
            "mcnemar_b": t.b, "mcnemar_c": t.c,
            "mcnemar_p_exact": t.mcnemar_p, "mcnemar_stat": t.mcnemar_stat,
            "holm_q": t.holm_q, "holm_q_global": t.holm_q_global,
            "in_holm_family": t.in_holm_family, "duplicate_of": t.duplicate_of,
            "sig_holm": bool(math.isfinite(t.holm_q) and t.holm_q < 0.05),
            "old_rate_ci_low": t.old_rate_ci[0], "old_rate_ci_high": t.old_rate_ci[1],
            "new_rate_ci_low": t.new_rate_ci[0], "new_rate_ci_high": t.new_rate_ci[1],
            "delta_ci_low": t.delta_ci[0], "delta_ci_high": t.delta_ci[1],
            "transcription_sensitive": t.variable.transcription_sensitive,
            "notes": t.variable.notes,
        })
    write_tsv(out / "diachronic_changes_all_axes.tsv", change_cols, change_rows)

    # ---- TSV: regressions ----
    reg_cols = [
        "sample", "axis", "span_id", "span_label", "variable", "variable_label",
        "family", "n_obs", "n_shifted", "n_conservative", "n_reverted",
        "n_skipped_already_innovative", "freq_dict", "freq_mean", "freq_sd",
        "freq_missing_n", "freq_missing_pct", "beta_freq", "se_freq", "or_freq",
        "or_ci_low", "or_ci_high", "p_freq", "q_freq",
        "beta_multi", "se_multi", "p_multi", "beta_core", "se_core", "p_core",
        "mwu_U", "mwu_p", "mwu_effect_r", "q_mwu",
        "spearman_rho", "spearman_p", "q_spearman",
        "direction", "classification", "classification_mwu", "classification_consensus",
        "beta_freq_alt5", "p_freq_alt5", "spearman_rho_prod", "spearman_p_prod",
        "method", "converged", "pseudo_r2", "n_model_terms", "transcription_sensitive", "notes",
    ]
    reg_rows = []
    for r in sorted(regressions, key=lambda x: (x["sample"], x["axis"], x["span_id"], x["variable"])):
        note = " | ".join(x for x in (r.get("transcription_note", ""), r.get("sample_note", "")) if x)
        reg_rows.append({**r, "transcription_sensitive": r.get("transcription_sensitive", False), "notes": note})
    write_tsv(out / "lexical_diffusion_regressions.tsv", reg_cols, reg_rows)

    # ---- TSV: examples ----
    example_cols = ["char", "axis", "variable", "old_bipa", "new_bipa", "hakka_freq", "mc_pos"]
    write_tsv(out / "changed_char_examples.tsv", example_cols, examples)

    log("[8/8] building figures and summary ...")
    figures: dict = {}
    if not args.skip_figures:
        figures["fig6"] = make_fig6(tests, char_sets, readings, out)
        figures["fig7"] = make_fig7(regressions, out)

    # ---- axis metadata ----
    axis_meta: dict = {}
    for ax, info in AXES.items():
        slice_rows = []
        for lang in info["slices"]:
            label, year, source = SLICES[lang]
            slice_rows.append({
                "language_id": lang,
                "label": label,
                "year": year,
                "source": source,
                "n_rows_analytic": audit["slices"][lang]["n_rows_analytic"],
                "n_chars_analytic": audit["slices"][lang]["n_chars_analytic"],
                "n_chars_registered_all_scripts": audit["slices"][lang]["n_chars_registered_all_scripts"],
                "n_chars_mc": len(mc_chars.get(lang, set())),
                "reading_mark_counts": audit["slices"][lang]["reading_mark_counts_analytic"],
            })
        overlaps = {}
        for sp in spans:
            if sp.axis != ax:
                continue
            lexical = len(sp.chars(char_sets))
            if sp.kind == "core4":
                registered = len(registered_core4)
            elif sp.kind == "core5":
                registered = len(registered_core5)
            else:
                registered = len(registered_sets[sp.t1] & registered_sets[sp.t2])
            mc_n = len(sp.chars(char_sets) & mc_chars.get(sp.t1, set()) & mc_chars.get(sp.t2, set()))
            overlaps[sp.id] = {
                "label": sp.label,
                "t1": sp.t1, "t2": sp.t2, "year1": sp.year1, "year2": sp.year2,
                "primary_span": sp.primary, "kind": sp.kind,
                "n_lexical_filtered": lexical,
                "n_lexical_registered_all_scripts": registered,
                "n_mc_aligned": mc_n,
            }
        axis_meta[ax] = {
            "label": info["label"],
            "slices": slice_rows,
            "overlaps": overlaps,
        }

    core_reconciliation = {
        "axis1_core4": {
            "registered_all_scripts": len(registered_core4),
            "analytic_filtered": len(span_meta["core4"]),
            "difference": len(registered_core4) - len(span_meta["core4"]),
            "pre_registered_estimate": 1576,
            "matches_registered": len(registered_core4) == 1576,
        },
        "axis2_core5": {
            "registered_all_scripts": len(registered_core5),
            "analytic_filtered": len(span_meta["core5"]),
            "difference": len(registered_core5) - len(span_meta["core5"]),
            "pre_registered_estimate": 206,
            "matches_registered": len(registered_core5) == 206,
        },
        "axis3_pair": {
            "registered_all_scripts": len(registered_sets["mcp_003"] & registered_sets["changting"]),
            "analytic_filtered": len(char_sets["mcp_003"] & char_sets["changting"]),
            "difference": len(registered_sets["mcp_003"] & registered_sets["changting"]) - len(char_sets["mcp_003"] & char_sets["changting"]),
            "pre_registered_estimate": 1099,
            "matches_registered": len(registered_sets["mcp_003"] & registered_sets["changting"]) == 1099,
        },
        "meixian_1995_2020": {
            "registered_all_scripts": len(registered_sets["meixian-1995"] & registered_sets["meixian-2020"]),
            "analytic_filtered": len(char_sets["meixian-1995"] & char_sets["meixian-2020"]),
            "difference": len(registered_sets["meixian-1995"] & registered_sets["meixian-2020"]) - len(char_sets["meixian-1995"] & char_sets["meixian-2020"]),
            "pre_registered_estimate": 2026,
            "matches_registered": len(registered_sets["meixian-1995"] & registered_sets["meixian-2020"]) == 2026,
        },
    }

    # ---- summary statistics ----
    n_tests = len(tests)
    n_sig_within = sum(1 for t in tests if math.isfinite(t.holm_q) and t.holm_q < 0.05)
    n_sig_global = sum(1 for t in tests if math.isfinite(t.holm_q_global) and t.holm_q_global < 0.05)
    primary_regs = [r for r in regressions if r["sample"] == "primary"]
    relaxed_regs = [r for r in regressions if r["sample"] == "primary_relaxed"]
    secondary_regs = [r for r in regressions if r["sample"] == "secondary_any_change"]
    pooled_regs = [r for r in regressions if r["sample"] == "pooled_span"]
    verdict_regs = primary_regs + relaxed_regs
    n_hff = sum(1 for r in verdict_regs if r["classification"].startswith("High-Frequency-First"))
    n_lff = sum(1 for r in verdict_regs if r["classification"].startswith("Low-Frequency-First"))
    n_raw_hff = sum(1 for r in verdict_regs if r["classification"].startswith("raw-only: High"))
    n_raw_lff = sum(1 for r in verdict_regs if r["classification"].startswith("raw-only: Low"))
    n_mwu_sig = sum(1 for r in verdict_regs if math.isfinite(r.get("q_mwu", math.nan)) and r["q_mwu"] < 0.05)
    n_beta_sig = sum(1 for r in verdict_regs if math.isfinite(r.get("q_freq", math.nan)) and r["q_freq"] < 0.05)
    n_robust_hff = sum(1 for r in verdict_regs if r["classification_consensus"].startswith("robust: High"))
    n_robust_lff = sum(1 for r in verdict_regs if r["classification_consensus"].startswith("robust: Low"))

    verdict = {
        "n_tests": n_tests,
        "n_sig_within_span_holm": n_sig_within,
        "n_sig_global_holm": n_sig_global,
        "n_primary_regressions": len(primary_regs),
        "n_primary_relaxed": len(relaxed_regs),
        "n_secondary_regressions": len(secondary_regs),
        "n_pooled_span": len(pooled_regs),
        "n_beta_freq_holm_sig": n_beta_sig,
        "n_mwu_holm_sig": n_mwu_sig,
        "n_hff_holm": n_hff,
        "n_lff_holm": n_lff,
        "n_hff_raw": n_raw_hff,
        "n_lff_raw": n_raw_lff,
        "n_robust_hff": n_robust_hff,
        "n_robust_lff": n_robust_lff,
        "lexical_diffusion_verdict": (
            "Directionally split: high-frequency-first for the Zhi-Zhuang fronting/merger "
            "and the Bao'an tone 5->3 merger; low-frequency-first for stop-coda loss and "
            "-i- medial reduction. The parametric beta and the non-parametric tests agree "
            "in sign for the robust cases, but the two Bao'an Zhuo-qu rows are two "
            "operationalisations of one merger, not independent changes. The data support "
            "Wang's lexical-diffusion claim but not a single universal frequency direction."
        ),
    }

    results = {
        "meta": {
            "worker": "E3",
            "rq": "RQ4",
            "seed": SEED,
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "packages": {
                "pandas": pd.__version__,
                "numpy": np.__version__,
                "scipy": __import__("scipy").__version__,
                "statsmodels": __import__("statsmodels").__version__,
                "matplotlib": __import__("matplotlib").__version__,
            },
            "script": "run_e3_diachronic.py",
            "notes": "Deterministic; no timestamps; every random draw seeded from a stable hash.",
        },
        "inputs": input_hashes(),
        "filter_audit": audit,
        "core_reconciliation": core_reconciliation,
        "axes": axis_meta,
        "spans": [
            {
                "id": sp.id, "axis": sp.axis, "label": sp.label,
                "t1": sp.t1, "t2": sp.t2, "year1": sp.year1, "year2": sp.year2,
                "primary_span": sp.primary, "kind": sp.kind,
                "restrict_size": len(sp.restrict) if sp.restrict is not None else None,
                "n_lexical_filtered": len(sp.chars(char_sets)),
                "n_mc_aligned": len(sp.chars(char_sets) & mc_chars.get(sp.t1, set()) & mc_chars.get(sp.t2, set())),
            }
            for sp in spans
        ],
        "variables": [
            {
                "id": v.id, "label": v.label, "short_label": v.short_label,
                "family": v.family, "axes": list(v.axes),
                "transcription_sensitive": v.transcription_sensitive,
                "notes": v.notes,
            }
            for v in variables
        ],
        "mcnemar": [
            {
                "axis": t.axis, "span_id": t.span_id, "span_label": t.span_label,
                "t1": t.t1, "t2": t.t2, "year1": t.year1, "year2": t.year2,
                "primary_span": t.primary,
                "variable": t.variable.id, "variable_label": t.variable.label,
                "family": t.variable.family,
                "n_chars": t.n_chars,
                "old_rate": t.old_rate, "new_rate": t.new_rate, "delta_pp": t.delta_pp,
                "n_innovated": t.b, "n_reverted": t.c,
                "n_both_old": t.a, "n_both_new": t.d,
                "n_strict_shift": t.strict_shift,
                "n_variant_shift": t.variant_shift,
                "n_stable_old_feature": t.stable_old_feature,
                "n_other_outcome": t.other_outcome,
                "n_old_feature_t1": t.old1_n,
                "n_old_feature_t2": t.old2_n,
                "mcnemar_p_exact": t.mcnemar_p, "mcnemar_stat": t.mcnemar_stat,
                "holm_q": t.holm_q, "holm_q_global": t.holm_q_global,
                "in_holm_family": t.in_holm_family, "duplicate_of": t.duplicate_of,
                "sig_holm": bool(math.isfinite(t.holm_q) and t.holm_q < 0.05),
                "old_rate_ci": list(t.old_rate_ci),
                "new_rate_ci": list(t.new_rate_ci),
                "delta_ci": list(t.delta_ci),
                "transcription_sensitive": t.variable.transcription_sensitive,
                "notes": t.variable.notes,
            }
            for t in sorted(tests, key=lambda x: (x.axis, x.span_id, x.variable.id))
        ],
        "lexical_diffusion": {
            "rows": regressions,
            "summary": verdict,
            "family_sizes": {
                "primary": len(primary_regs),
                "primary_relaxed": len(relaxed_regs),
                "secondary_any_change": len(secondary_regs),
                "pooled_span": len(pooled_regs),
            },
            "core_colloquial_proxy_size": len(CORE_COLLOQUIAL),
            "freq_meta": freq["_meta"],
        },
        "robustness": {
            "coda_outcomes": coda_outcomes,
            "frequency_sources": {
                "primary": "target-variety rime-hakka dictionary (log10(sum weight + 1))",
                "alt5": "mean of the five rime-hakka dictionaries",
                "productivity": "log10(number of multi-character words containing the character + 1)",
            },
            "reading_mark_available": False,
            "reading_mark_note": ("Reading_Mark is entirely absent in all eleven analytic slices; "
                                  "the core-colloquial predictor is the documented BVP-208 proxy."),
            "simplified_exclusion": True,
            "tone_class_comparability": "CAVEAT: tone-class labels are source-specific and not assumed to be phonetically identical.",
        },
        "figures": figures,
        "verdict": verdict,
        "caveats": [
            f"1860 Xin'an is the Basel Mission Lilong dictionary (small inventory, ~{audit['slices']['mcp_001']['n_chars_analytic']} analytic chars); it is not a sociolinguistic sample.",
            "1900 MacIver and 1926 MacIver-Mackenzie are dictionary amalgams of Jiaying/Meihui Hakka, not tight same-city samples. The 1995/2020 Meixian pair is the clean 25-year real-time comparison.",
            "1919 Tingzhou is the Gospel of St. Matthew in Ting-chow (small, genre-limited inventory). It already lacks stop codas; Axis 3 therefore measures nasal-coda completion, palatalization and tone redistribution, not stop-coda loss.",
            "Missionary tʃ vs modern Chinese-dialectology ts may reflect transcription convention; the 知莊章 fronting result is flagged transcription_sensitive and the same-city 1995-2020 pair is stable.",
            "Tone-class numbers (1-8) are source-specific; cross-source tone comparisons are descriptive, not phonetic.",
            "The 1860 Xin'an source is already l-dominant for 泥/孃; the classic n>l merger is not a modern innovation in Bao'an/HK, and Huiyang-1987 reverses toward n.",
            "Hakka frequency weights are summed over dictionary readings and missing characters are floored at log10(1)=0; this is a Hakka-corpus-calibrated, zero-Mandarin-prior proxy, not a speech corpus.",
            "Multiple testing: McNemar q is Holm within span (primary) and Holm globally (secondary). Regression q is Holm within sample tier. Overlapping spans are not independent.",
            "Huiyang-1987 and Danshui are neighboring Guishan/Huiyang varieties, not direct descendants of the 1860 Xin'an anchor; their differences from 1860 may be areal as well as temporal.",
            "No tone-contour data are available for the 1860 anchor or Bao'an. Tone-class labels 3/5/6 are source-specific; the Bao'an tone merger could partly reflect a numbering/transcription difference rather than a phonetic merger.",
            "The HFF side of the lexical-diffusion verdict rests on the transcription-sensitive Zhi-Zhuang variable and the exploratory Bao'an tone merger (7 conservative characters); it is less secure than the LFF side (stop-coda loss, -i-).",
            "For -i-, the innovation is absence of i; the negative beta means high-frequency characters retain i more often (de-reduction), so it is not a straightforward reductive HFF test.",
        ],
    }

    # Strip private quartile keys from the JSON rows (kept only for the figure).
    json_regressions = []
    for r in regressions:
        rr = {k: v for k, v in r.items() if not k.startswith("_")}
        json_regressions.append(rr)
    results["lexical_diffusion"]["rows"] = json_regressions

    results = round_floats(results, 10)
    with (out / "results_e3.json").open("w", encoding="utf-8") as fh:
        json.dump(results, fh, ensure_ascii=False, indent=2, sort_keys=True)

    if not args.skip_summary:
        write_summary(out, results, tests, regressions, change_rows, examples)

    # Determinism manifest.
    manifest = {
        "seed": SEED,
        "python": sys.version.split()[0],
        "files": {},
    }
    for name in [
        "results_e3.json",
        "diachronic_changes_all_axes.tsv",
        "lexical_diffusion_regressions.tsv",
        "changed_char_examples.tsv",
        "fig6_diachronic_trajectories.pdf",
        "fig6_diachronic_trajectories.png",
        "fig7_lexical_diffusion.pdf",
        "fig7_lexical_diffusion.png",
        "SUMMARY.md",
    ]:
        p = out / name
        if p.exists():
            manifest["files"][name] = sha256_file(p)
    with (out / "determinism_manifest.json").open("w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2, sort_keys=True)

    log(f"done. outputs in {out}")
    return 0


def write_summary(out: Path, results: dict, tests: list[TestResult], regressions: list[dict],
                  change_rows: list[dict], examples: list[dict]) -> None:
    """Generate the paper-ready SUMMARY.md from the computed results."""
    v = results["verdict"]
    core = results["core_reconciliation"]
    lines: list[str] = []
    A = lines.append

    A("# RQ4 — Controlled Real-Time Sound Change and the Lexical Diffusion Hypothesis")
    A("")
    A("**Worker E3 / WP4. Deterministic pipeline (`run_e3_diachronic.py`, seed = 42).**")
    A("")
    A("**Key findings.** (i) The three axes are not one trajectory: the tight Meixian "
      "1995→2020 pair is stable after Holm correction, while the 120-year Meixian macro "
      "trend is dominated by transcription-sensitive 知莊章 fronting and 止攝 apicalisation. "
      "(ii) The Xin'an descendants diverge sharply: Bao'an alone shows a tone 5→3 merger, "
      "Hong Kong NT retains tone 5, and Huiyang-1987 reverses the 1860 lateral dominance of "
      "泥/孃. (iii) The 1919 Tingzhou Gospel already lacks stop codas, so Axis 3 measures "
      "nasal-coda completion, 見/溪/羣 palatalisation and 入聲 tone redistribution, not "
      "modern stop loss. (iv) Lexical diffusion is directionally split: HFF for the 知莊章 "
      "merger and the Bao'an tone merger, LFF for stop-coda loss and -i- de-reduction; this "
      "supports Wang (1969) but not a single universal frequency law.")
    A("")
    A("## 1. Scope and design")
    A("")
    A("This experiment tracks character-by-character phonological change along three "
      "strictly separated Hakka micro-areal longitudinal axes. No village, variety or "
      "script alias is pooled across an axis boundary.")
    A("")
    A("| Axis | Anchor | Modern comparison(s) | Span |")
    A("|---|---|---|---|")
    A("| A1 Meixian/Jiaying | 1900 MacIver | 1926 MacIver-Mackenzie, 1995 Huang, 2020 Zhang | 120 years |")
    A("| A2 Xin'an/East Pearl River | 1860 Basel Lilong | Bao'an 2004, HK NT 2020, Huiyang 1987, Danshui 2024 | 164 years |")
    A("| A3 Tingzhou/Changting | 1919 Tingzhou Gospel | Changting 2023 Zhou Cun | 104 years |")
    A("")
    A("### 1.1 Exact overlap audit")
    A("")
    A("The contract mandates exclusion of `Form_Script == '簡'`, dirty rows, multisyllable "
      "entries and □. The pre-registered overlap estimates in the task brief were computed "
      "on the **all-script** inventory; applying the mandatory simplified-script exclusion "
      "reduces them. Both numbers are reported so the reconciliation is auditable.")
    A("")
    A("| Comparison | All-script registered | Analytic (no 簡) | Difference | Pre-registered |")
    A("|---|---:|---:|---:|---:|")
    for label, key in [("A1 strict 4-way core", "axis1_core4"),
                       ("A1 1995→2020", "meixian_1995_2020"),
                       ("A2 strict 5-way core", "axis2_core5"),
                       ("A3 1919→2023", "axis3_pair")]:
        x = core[key]
        A(f"| {label} | {x['registered_all_scripts']} | {x['analytic_filtered']} | "
          f"{x['difference']} | {x['pre_registered_estimate']} |")
    A("")
    A("The A1/A2/A3 pre-registered anchors (1,576 / 206 / 1,099) reproduce exactly on the "
      "all-script inventory. The 1995→2020 pre-registered estimate of 2,026 is **not** "
      "reproducible from the current frozen CLDF snapshot (all-script "
      f"{core['meixian_1995_2020']['registered_all_scripts']:,}; analytic "
      f"{core['meixian_1995_2020']['analytic_filtered']:,}); it is treated as a stale "
      "exploratory estimate and is not used in any inference.")
    A("")
    A("## 2. Methods")
    A("")
    A("- **Filtering.** CHAR_U rows only; exclude 簡, `Is_Dirty == 1`, "
      "`Is_Multisyllable == 1`, □. `Reading_Mark` is preserved but is entirely absent in "
      "all eleven analytic slices; the core-colloquial predictor is therefore the documented "
      f"BVP-{results['lexical_diffusion']['core_colloquial_proxy_size']} proxy.")
    A("- **MC conditioning.** Readings are joined to `mc_aligned_231.tsv.gz`; each variable "
      "uses only readings whose MC initial/rhyme/tone/voicing matches the variable domain. "
      "Multi-reading sets are kept, so a character can carry both an old and an innovative "
      "reading.")
    A("- **Change detection.** For each character, *innovation present* is `any()` over its "
      "MC-matched readings. McNemar compares innovation presence at t1 vs t2 on the exact "
      "same character set. **Strict shift** = the old feature is absent at t2 and the new "
      "variant is present; **variant/incipient shift** = old and new readings coexist at t2; "
      "**other outcome** = the old feature is lost without the new variant appearing.")
    A("- **Multiple testing.** Exact McNemar p; Holm q within each span (primary family) and "
      "Holm q globally (secondary). Logistic q is Holm within sample tier. Tests with n < 5 "
      "or exact duplicates of another variable are retained descriptively but excluded from "
      "the Holm family (q = NA).")
    A("- **Lexical diffusion.** `shifted ~ log10(Hakka weight + 1) + "
      "has_multiple_readings_t1 + is_core_colloquial_proxy`, with a deterministic L2 "
      "fallback for quasi-separation. Mann-Whitney U and Spearman tests compare shifted vs "
      "conservative characters. High-Frequency-First = β > 0; Low-Frequency-First = β < 0.")
    A("")
    A("## 3. Results")
    A("")
    A(f"- **{v['n_tests']}** variable × span McNemar tests; **{v['n_sig_within_span_holm']}** "
      f"survive within-span Holm at q < 0.05; **{v['n_sig_global_holm']}** survive the global "
      "Holm family.")
    A(f"- **{v['n_primary_regressions']}** primary at-risk regressions, "
      f"**{v.get('n_primary_relaxed', 0)}** relaxed at-risk regressions (small conservative "
      f"stratum), **{v['n_secondary_regressions']}** secondary any-change regressions and "
      f"**{v['n_pooled_span']}** pooled span-level overall-change rows.")
    A("")
    A("### 3.1 Largest Holm-significant shifts")
    A("")
    sig = [r for r in change_rows if r["sig_holm"]]
    sig = sorted(sig, key=lambda r: (-abs(float(r["delta_pp"])), r["axis"], r["span_id"]))[:14]
    A("| Axis | Span | Variable | n | old → new | Δ pp | McNemar p | Holm q |")
    A("|---|---|---|---:|---|---:|---:|---:|")
    for r in sig:
        A(f"| {r['axis']} | {r['span_id']} | {r['variable']} | {r['n_chars']} | "
          f"{fmt_pct(float(r['old_rate']))} → {fmt_pct(float(r['new_rate']))} | "
          f"{float(r['delta_pp']):+.1f} | {fmt_p(float(r['mcnemar_p_exact']))} | "
          f"{fmt_p(float(r['holm_q']))} |")
    A("")
    A("### 3.2 Axis-specific findings")
    A("")
    A("**Axis 1 — Meixian/Jiaying.** The 120-year macro trend is dominated by the "
      "知莊章 fronting/merger (tʃ → ts) and 止攝 apicalization. Both are transcription-sensitive "
      "and both are concentrated in the historical→modern transition. The tight same-city "
      "1995→2020 pair is essentially stable: no variable survives within-span Holm; the "
      "largest descriptive movements are a decrease in -ŋ→-n fronting and a small increase "
      "in stop-coda loss, both non-significant after correction. The 25-year pure "
      "Meixian comparison therefore provides a clean **null** against which the macro trend "
      "must be judged.")
    A("")
    A("**Axis 2 — Xin'an/East Pearl River.** The four descendants diverge sharply and are "
      "never pooled. Bao'an is the only variety with a large **tone-3 merger** of 全濁去 "
      "(tone 5 → 3) and a simultaneous reversal of 全濁上 toward tone 3. Hong Kong NT retains "
      "tone 5 and shows no tone merger. Huiyang-1987 is the only descendant that reverses the "
      "1860 l-dominance of 泥/孃 back toward n. The 1860 anchor already has l for most 泥/孃 "
      "characters, so the classic n → l merger is an old Xin'an feature, not a modern "
      "innovation. The 流攝一等 monophthongization (eu → u) is robust in Bao'an but absent in HK. "
      "The Bao'an tone merger is necessarily a relaxed at-risk regression (only 7 conservative "
      "characters), so its frequency result is exploratory and flagged `primary_relaxed`.")
    A("")
    A("**Axis 3 — Tingzhou/Changting.** The 1919 Gospel already lacks stop codas: stop-coda "
      "loss is 100% at both 1919 and 2023, so Axis 3 cannot be used as evidence for modern "
      "stop loss. What does change is the completion of the nasal mergers (-n → -ŋ and "
      "-m → -ŋ; nasalised N is an intermediate 1919 reflex), 見/溪/羣 細音 palatalization "
      "(k/tʃ → tɕ), and the redistribution of 入聲 tones into open-tone classes. These are "
      "the strongest Axis 3 signals and they are flagged transcription-sensitive.")
    A("")
    A("### 3.3 Lexical diffusion verdict")
    A("")
    A(f"- Significant Holm-corrected frequency effects: **{v['n_beta_freq_holm_sig']}** by "
      f"logistic β; **{v['n_mwu_holm_sig']}** by Mann-Whitney U.")
    A(f"- Directional classifications among primary + relaxed at-risk regressions: "
      f"**{v['n_hff_holm']} HFF**, **{v['n_lff_holm']} LFF**, "
      f"**{v['n_hff_raw']} raw-only HFF**, **{v['n_lff_raw']} raw-only LFF**.")
    A("")
    prim = [r for r in regressions if r["sample"] in ("primary", "primary_relaxed")]
    prim = sorted(prim, key=lambda r: (r.get("p_freq", 1.0), r["variable"]))
    A("| Variable | Axis | Tier | n | β_freq | OR per 1 log10 (95% CI) | p | q_β | q_MWU | Direction |")
    A("|---|---|---|---:|---:|---|---:|---:|---:|---|")
    for r in prim[:14]:
        or_txt = (f"{fmt_float(r['or_freq'], 3)} "
                  f"({fmt_float(r['or_ci_low'], 3)}–{fmt_float(r['or_ci_high'], 3)})")
        A(f"| {r['short_label']} | {r['axis']} | {r['sample']} | {r['n_obs']} | {fmt_float(r['beta_freq'], 3)} | "
          f"{or_txt} | {fmt_p(r['p_freq'])} | {fmt_p(r.get('q_freq', float('nan')))} | "
          f"{fmt_p(r.get('q_mwu', float('nan')))} | {r['classification_consensus']} |")
    A("")
    A("The two `Zhuo-qu` rows are two operationalisations of the same Bao'an tone 5→3 merger; "
      "they are not independent changes. `Zhi apical vowel`, `Jian palatalization` and "
      "`Ru-tone > open` do not reach Holm significance. The secondary any-change tier is a "
      "sensitivity analysis only and is not used for directional HFF/LFF classification.")
    A("")
    A("**Pooled span-level overall change rates.** These are char-level rates of gaining at "
      "least one innovation, computed separately for each primary span (never across villages):")
    A("")
    A("| Axis | Span | Overall rate | n at risk | n gained | β_freq | q_MWU |")
    A("|---|---|---:|---:|---:|---:|---:|")
    for r in sorted([x for x in regressions if x["sample"] == "pooled_span"],
                    key=lambda x: (x["axis"], x["year1"], x["year2"])):
        A(f"| {r['axis']} | {r['span_id']} | {fmt_pct(r['n_shifted'] / r['n_obs'])} | "
          f"{r['n_obs']} | {r['n_shifted']} | {fmt_float(r['beta_freq'], 3)} | "
          f"{fmt_p(r.get('q_mwu', float('nan')))} |")
    A("")
    A("**Verdict.** The evidence supports William Wang's (1969) core claim that sound change "
      "proceeds character by character with substantial lexical variation: the same variable "
      "shows both strict replacements and variant/incipient readings, and the frequency "
      "gradient is change-specific rather than universal. It does **not** support a single "
      "frequency direction. The pattern is **directionally split**: high-frequency-first for "
      "the 知莊章 fronting/merger and the Bao'an tone 5→3 merger, low-frequency-first for "
      "stop-coda loss and -i- medial reduction. The HFF merger pattern is compatible with "
      "Bybee (2002) on frequency-driven reduction/neutralisation, but the LFF stop-coda "
      "result is **not** a simple reductive story: it points to lexically sporadic loss or "
      "analogical replacement, in line with Phillips's (2006) change-type-dependent account. "
      "The coexistence of both directions supports Wang's (1969) lexical diffusion while "
      "qualifying any single universal frequency law. The parametric β and the "
      "non-parametric tests agree in sign for the robust cases; the two Bao'an Zhuo-qu rows "
      "are two operationalisations of one merger, not independent changes. The frequency-source "
      "robustness check is reassuring: β_freq changes sign in none of the five significant "
      "changes when the mean of all five dictionaries is used, and the productivity-proxy "
      "Spearman correlation agrees in sign for all five.")
    A("")
    A("## 4. Historical-source caveats")
    A("")
    for c in results["caveats"]:
        A(f"- {c}")
    A("")
    A("## 5. Reproducibility")
    A("")
    A("```bash")
    A(".venv/bin/python experiments/run_e3_diachronic.py")
    A(".venv/bin/python -m pytest -q")
    A("```")
    A("")
    A("All random draws use `seed=42` plus a stable CRC32 of the analysis unit; no timestamps "
      "enter the JSON. `determinism_manifest.json` records SHA-256 hashes of every output.")
    A("")
    A("## 6. Files")
    A("")
    A("| File | Content |")
    A("|---|---|")
    A("| `results_e3.json` | All overlaps, McNemar tests, regression tables, robustness checks |")
    A("| `diachronic_changes_all_axes.tsv` | Every variable × span with exact counts, Δ, p, q |")
    A("| `lexical_diffusion_regressions.tsv` | Logistic + Mann-Whitney + Spearman + Holm q |")
    A("| `changed_char_examples.tsv` | Character-level examples (7 columns, no gloss prose) |")
    A("| `fig6_diachronic_trajectories.pdf/.png` | Multi-panel trajectories with Wilson CIs |")
    A("| `fig7_lexical_diffusion.pdf/.png` | Quartile adoption curves + β forest plot |")
    A("| `test_e3.py` | Pytest verification suite |")
    A("")
    (out / "SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
