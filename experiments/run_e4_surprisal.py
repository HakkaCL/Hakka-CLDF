#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
E4 — Cross-229-Dialect Factorized Sound-Correspondence Surprisal Model
=====================================================================

RQ5 pipeline for Hakka-CLDF WP4.  The model factorizes every reading
(dialect d, character c) into three broad CLTS slots

    onset, rhyme = medial + nucleus + coda, tone_class

and scores each slot with two *strictly character-disjoint* predictors:

  A. Diachronic Middle-Chinese predictor  P_MC(s_d | MC(c), d)
     Hierarchical backoff over Guangyun features, with every count of the
     query character c removed before scoring (strict LOCO).

  B. Synchronic peer predictor             P_peer(s_d | {s_d'(c)})
     k=10 contemporary neighbour dialects, exact pairwise LOCO
     correspondence tables, similarity-weighted mixture pooling.

The pipeline additionally produces calibration benchmarks, a synthetic
error-injection evaluation, a 2-D taxonomy of surprisal outliers, a
Pan-Hakka substratum lexicon, and a line-verified upstream MCPDict QA PR
package.

All randomness is seeded with 42.  All outputs are deterministic.

Usage
-----
    python run_e4_surprisal.py
    python run_e4_surprisal.py --quick          # smoke test / determinism
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import re
import shutil
import sys
import time
import zlib
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.stats import fisher_exact
from sklearn.metrics import average_precision_score, roc_auc_score

# ---------------------------------------------------------------------------
# Paths and constants
# ---------------------------------------------------------------------------
BASE = Path(__file__).resolve().parent.parent
SIBLING_CLDF = BASE.parent / "hakka-cldf"
DATA_ROOT = BASE if (BASE / "cldf" / "wordlist" / "forms.csv").exists() else SIBLING_CLDF
FORMS_PATH = DATA_ROOT / "cldf" / "wordlist" / "forms.csv"
LANG_PATH = DATA_ROOT / "cldf" / "wordlist" / "languages.csv"
MC_PATH = (
    BASE / "data" / "mc" / "mc_aligned_231.tsv.gz"
    if (BASE / "data" / "mc" / "mc_aligned_231.tsv.gz").exists()
    else DATA_ROOT / "data" / "mc" / "mc_aligned_231.tsv.gz"
)
W1_PATH = (
    BASE / "data" / "mcpdict_bug_candidates.tsv"
    if (BASE / "data" / "mcpdict_bug_candidates.tsv").exists()
    else DATA_ROOT / "data" / "mcpdict_bug_candidates.tsv"
)
MCPDICT_RAW = BASE.parent / "Hagngi-Data" / "web" / "mcpdict" / "data"

# Known one-to-many Simplified->Traditional phonological collision glyphs that
# appear without Form_Script=='簡' in mainland MCPDict surveys and align to a
# distinct Guangyun etymon (e.g., 台=臺, 卤=鹵, 发=發, 几=幾). Excluded from Q2
# pan-Hakka irregular candidate ranking to prevent script-merger false positives.
AMBIGUOUS_SIMP_TRAD_MERGERS = frozenset({
    "台", "卤", "发", "几", "干", "面", "后", "里", "系", "谷", "松", "准",
    "丑", "斗", "范", "复", "伙", "蒙", "历", "弥", "仆", "签", "舍", "升",
    "术", "苏", "坛", "万", "余", "郁", "御", "云", "脏", "折", "征", "症",
    "制", "致", "钟", "筑", "游", "获", "姜", "借", "卷", "困", "刮", "辟",
    "凭", "曲", "适", "纤", "向", "旋", "叶", "艺", "板", "别", "表", "布",
    "采", "才", "出", "冬", "回", "家", "克", "秋", "沈", "体", "团", "须",
    "占", "只", "朱", "注", "冲",
})

HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE

SEED = 42
SLOTS = ("onset", "rhyme", "tone")
N_NEIGHBORS = 10
MC_ALPHA = 0.5
MC_KAPPA = 8.0
PEER_ALPHA = 0.10
COMBO_W_MC = 0.20           # peer-dominant; selected on a held-out character split
N_INJECT_PER_CLASS = 500
TOP_N_AUDIT = 500
TOP_N_SUBSTRATUM = 150
TOP_N_E4_QA = 100

ASPIRATION_PAIRS = {
    "p": "pʰ", "pʰ": "p",
    "t": "tʰ", "tʰ": "t",
    "k": "kʰ", "kʰ": "k",
    "ts": "tsʰ", "tsʰ": "ts",
}
NASAL_CODAS = ("m", "n", "ŋ")
STOP_CODAS = ("p", "t", "k")

# Make matplotlib use a writable cache directory before importing pyplot.
os.environ.setdefault("MPLCONFIGDIR", str(HERE / ".mplconfig"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

CJK_FONT_CANDIDATES = [
    "Arial Unicode MS", "PingFang SC", "Heiti SC", "Songti SC",
    "Hiragino Sans GB", "Noto Sans CJK SC", "DejaVu Sans",
]


# ---------------------------------------------------------------------------
# Small utilities
# ---------------------------------------------------------------------------
def stable_parity(text: str) -> int:
    """Stable, platform-independent 0/1 parity for a character."""
    return zlib.crc32(text.encode("utf-8")) % 2


def safe_div(a: float, b: float, default: float = 0.0) -> float:
    return float(a) / float(b) if b else default


def jsonable(obj):
    """Recursively convert numpy / pandas objects to JSON-safe Python."""
    if isinstance(obj, dict):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        if np.isnan(obj) or np.isinf(obj):
            return None
        return float(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    return obj


def setup_matplotlib():
    available = {f.name for f in font_manager.fontManager.ttflist}
    chosen = next((f for f in CJK_FONT_CANDIDATES if f in available), "DejaVu Sans")
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": [chosen, "DejaVu Sans"],
        "axes.unicode_minus": False,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "savefig.dpi": 300,
        "figure.dpi": 120,
    })
    return chosen


# ---------------------------------------------------------------------------
# 1. Data loading and cleaning
# ---------------------------------------------------------------------------
def load_data(base_ids: Optional[set] = None, quick_n_dialects: Optional[int] = None,
              verbose: bool = True) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, List[str]], Dict[str, int]]:
    """Load languages and forms, apply the pre-registered exclusions, merge MC.

    Exclusions (WP4 contract / E4 protocol):
      * historical duplicates meixian-1995 / meixian-2020 and all tongyong rows;
      * Form_Script == '簡' (simplified-only aliases);
      * Is_Dirty == 1 with empty Segments (no usable IPA);
      * Is_Multisyllable == 1;
      * placeholder character '□' (U+25A1);
      * readings with no tone class (cannot populate the tone slot).
    """
    t0 = time.time()
    lang = pd.read_csv(LANG_PATH)
    lang = lang[~lang["Tier"].isin(["tongyong", "diachronic"])].copy()
    lang = lang.sort_values("ID", kind="stable").reset_index(drop=True)
    if quick_n_dialects:
        keep = lang["Tier"].isin(["core", "standard", "taiwan"]).copy()
        extra = lang[~keep].head(max(0, quick_n_dialects - int(keep.sum())))
        lang = lang[keep | lang["ID"].isin(extra["ID"])].copy().reset_index(drop=True)
    base_ids = set(lang["ID"]) if base_ids is None else set(base_ids)
    lang = lang[lang["ID"].isin(base_ids)].copy().reset_index(drop=True)

    forms = pd.read_csv(FORMS_PATH, low_memory=False)
    forms = forms[forms["Language_ID"].isin(base_ids)].copy()

    # IMPORTANT: seq is the reading index in the *unfiltered* source, which is
    # what mc_aligned_231.tsv.gz uses.  Computing it after filtering would
    # shift polyphonic readings and mis-align MC features.
    forms["seq"] = forms.groupby(["Language_ID", "Wordform"], sort=False).cumcount()

    keep = (
        (forms["Form_Script"] != "簡")
        & ~((forms["Is_Dirty"] == 1) & (forms["Segments"].isna()))
        & (forms["Is_Multisyllable"] != 1)
        & (forms["Wordform"] != "□")
        & forms["Tone_Class"].notna()
    )
    df = forms[keep].copy()

    for col in ("Onset", "Medial", "Nucleus", "Coda"):
        df[col] = df[col].fillna("∅").astype(str)
    df["char"] = df["Wordform"].astype(str)
    df["onset"] = df["Onset"]
    df["rhyme"] = df["Medial"] + "|" + df["Nucleus"] + "|" + df["Coda"]
    df["tone"] = df["Tone_Class"].astype(str)
    df["medial"] = df["Medial"]
    df["nucleus"] = df["Nucleus"]
    df["coda"] = df["Coda"]
    df["raw_ipa"] = df["Value"].astype(str)
    df["reading_mark"] = df["Reading_Mark"].fillna("").astype(str)
    df["reflex"] = df["onset"] + "|" + df["rhyme"] + "|" + df["tone"]

    df = df.sort_values(["Language_ID", "char", "seq"], kind="stable").reset_index(drop=True)

    mc = pd.read_csv(
        MC_PATH, sep="\t", low_memory=False,
        usecols=["dialect_slug", "char", "seq", "mc_pos", "mc_initial", "mc_voicing",
                 "mc_she", "mc_division", "mc_kaihe", "mc_tone", "em_posterior"],
    )
    slug2id = dict(zip(lang["Original_Slug"], lang["ID"]))
    mc["lang_id"] = mc["dialect_slug"].map(slug2id)
    mc = mc[mc["lang_id"].notna()].copy()
    df = df.merge(
        mc.drop(columns=["dialect_slug"]),
        left_on=["Language_ID", "char", "seq"],
        right_on=["lang_id", "char", "seq"],
        how="left", suffixes=("", "_mc"),
    )
    for col in ("mc_initial", "mc_voicing", "mc_she", "mc_division", "mc_kaihe", "mc_tone"):
        df[col] = df[col].where(df[col].notna(), "NA").astype(str)
    df["mc_pos"] = df["mc_pos"].where(df["mc_pos"].notna(), "")
    df["has_mc"] = (df["mc_pos"] != "").to_numpy()
    df["em_posterior"] = pd.to_numeric(df["em_posterior"], errors="coerce")

    # Global slot vocabularies.
    gvocab: Dict[str, List[str]] = {}
    gid: Dict[str, Dict[str, int]] = {}
    for slot in SLOTS:
        cats = sorted(df[slot].unique().tolist())
        gvocab[slot] = cats
        gid[slot] = {c: i for i, c in enumerate(cats)}
        df[f"g_{slot}"] = df[slot].map(gid[slot]).astype(np.int32)

    df["parity"] = [stable_parity(c) for c in df["char"]]

    # Dialect metadata and tier labels.
    meta = lang.set_index("ID")
    df["tier"] = df["Language_ID"].map(meta["Tier"]).astype(str)
    df["is_she"] = df["Language_ID"].map(meta["Is_She"]).fillna(0).astype(int)
    df["is_island"] = df["Language_ID"].map(meta["Is_Strict_Island"]).fillna(0).astype(int)
    df["is_historical"] = df["Language_ID"].map(meta["Is_Historical"]).fillna(0).astype(int)
    df["dialect_name"] = df["Language_ID"].map(meta["Name"]).astype(str)
    df["dialect_slug"] = df["Language_ID"].map(meta["Original_Slug"]).astype(str)

    def tier_label(row) -> str:
        if row["tier"] != "mcpdict":
            return row["tier"]
        if row["is_historical"]:
            return "mcpdict_historical"
        if row["is_she"]:
            return "mcpdict_she"
        if row["is_island"]:
            return "mcpdict_island"
        return "mcpdict_heartland"

    df["tier_label"] = [
        tier_label({"tier": t, "is_historical": h, "is_she": s, "is_island": i})
        for t, h, s, i in zip(df["tier"], df["is_historical"], df["is_she"], df["is_island"])
    ]

    gchar2id = {c: i for i, c in enumerate(sorted(df["char"].unique()))}
    if verbose:
        print(f"[data] {len(df):,} readings | {df.Language_ID.nunique()} dialects | "
              f"{df.char.nunique():,} characters | {time.time() - t0:.1f}s")
    return lang, df, gvocab, gchar2id


# ---------------------------------------------------------------------------
# 2. Per-dialect structures
# ---------------------------------------------------------------------------
def flat_offsets(counts: np.ndarray) -> np.ndarray:
    off = np.zeros(len(counts) + 1, dtype=np.int64)
    np.cumsum(counts, out=off[1:])
    return off


def flat_ranges(model: dict, slot: str, query_cids: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Return flat [start, end) offsets into flat_id for each query character id."""
    flat_char, _, counts = model["flat"][slot]
    off = flat_offsets(counts)
    pos = np.searchsorted(flat_char, query_cids, side="left")
    valid = pos < len(flat_char)
    safe = np.minimum(pos, max(0, len(flat_char) - 1))
    if len(flat_char):
        valid &= flat_char[safe] == query_cids
    else:
        valid[:] = False
    lo = np.where(valid, off[safe], 0)
    hi = np.where(valid, off[safe] + counts[safe], 0)
    return lo, hi


def build_models(lang: pd.DataFrame, df: pd.DataFrame,
                 gvocab: Dict[str, List[str]], gchar2id: Dict[str, int]) -> List[dict]:
    models: List[dict] = []
    meta = lang.set_index("ID")
    for dialect in lang["ID"]:
        sub = df[df["Language_ID"] == dialect]
        m = {
            "id": dialect,
            "name": meta.loc[dialect, "Name"],
            "tier": meta.loc[dialect, "Tier"],
            "is_she": int(meta.loc[dialect, "Is_She"]),
            "is_island": int(meta.loc[dialect, "Is_Strict_Island"]),
            "is_historical": int(meta.loc[dialect, "Is_Historical"]),
            "subgroup": str(meta.loc[dialect, "Subgroup"]),
            "latitude": float(meta.loc[dialect, "Latitude"]),
            "longitude": float(meta.loc[dialect, "Longitude"]),
            "rows": sub.index.to_numpy(np.int64),
            "n": len(sub),
            "char": sub["char"].to_numpy(),
            "raw_ipa": sub["raw_ipa"].to_numpy(),
            "parity": sub["parity"].to_numpy(np.int8),
            "has_mc": sub["has_mc"].to_numpy(bool),
            "char_ids": np.array([gchar2id[c] for c in sub["char"]], dtype=np.int64),
        }
        for slot in SLOTS:
            g = sub[f"g_{slot}"].to_numpy(np.int32)
            cats = np.unique(g)
            g2l = {int(x): i for i, x in enumerate(cats)}
            local = np.array([g2l[int(x)] for x in g], dtype=np.int32)
            m[slot] = {
                "g": g,
                "cats": cats,
                "cat_str": [gvocab[slot][int(x)] for x in cats],
                "g2l": g2l,
                "l": local,
                "V": len(cats),
            }
        char_rows: Dict[str, np.ndarray] = {}
        for pos, ch in enumerate(m["char"]):
            char_rows.setdefault(ch, []).append(pos)
        m["char_rows"] = {c: np.asarray(v, dtype=np.int32) for c, v in char_rows.items()}
        m["char_targets"] = {
            slot: {c: m[slot]["l"][rows] for c, rows in m["char_rows"].items()}
            for slot in SLOTS
        }
        m["char_nread"] = {c: len(rows) for c, rows in m["char_rows"].items()}

        # Categories attested by exactly one character: excluded from the
        # predictive support (strict LOCO for type inventories).
        m["excl"] = {}
        for slot in SLOTS:
            cat_chars: Dict[int, set] = defaultdict(set)
            for ch, rows in m["char_rows"].items():
                for t in np.unique(m[slot]["l"][rows]):
                    cat_chars[int(t)].add(ch)
            ex: Dict[str, List[int]] = {ch: [] for ch in m["char_rows"]}
            for t, chars in cat_chars.items():
                if len(chars) == 1:
                    ex[next(iter(chars))].append(t)
            m["excl"][slot] = ex

        # Sorted flat arrays for vectorised character lookups.
        chars = sorted(m["char_rows"].keys(), key=lambda ch: gchar2id[ch])
        cids = np.array([gchar2id[ch] for ch in chars], dtype=np.int64)
        m["flat"] = {}
        m["flat_ssq"] = {}
        for slot in SLOTS:
            ids, counts, ssq = [], [], []
            for ch in chars:
                v = np.asarray(m["char_targets"][slot][ch], dtype=np.int32)
                ids.append(v)
                counts.append(len(v))
                u, cnt = np.unique(v, return_counts=True)
                ssq.append(int((cnt.astype(np.int64) ** 2).sum()))
            m["flat"][slot] = (
                cids,
                np.concatenate(ids) if ids else np.array([], dtype=np.int32),
                np.array(counts, dtype=np.int32),
            )
            m["flat_ssq"][slot] = np.array(ssq, dtype=np.int64)
        m["nneigh"] = np.zeros(m["n"], dtype=np.int16)
        models.append(m)
    return models


# ---------------------------------------------------------------------------
# 3. Dialect similarity and neighbour graph
# ---------------------------------------------------------------------------
def haversine_matrix(lang: pd.DataFrame) -> np.ndarray:
    lat = np.radians(lang["Latitude"].to_numpy(float))
    lon = np.radians(lang["Longitude"].to_numpy(float))
    dlat = lat[:, None] - lat[None, :]
    dlon = lon[:, None] - lon[None, :]
    a = np.sin(dlat / 2) ** 2 + np.cos(lat)[:, None] * np.cos(lat)[None, :] * np.sin(dlon / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def build_similarity(lang: pd.DataFrame, df: pd.DataFrame, gvocab: Dict[str, List[str]],
                     models: List[dict]) -> Dict[int, np.ndarray]:
    """Phonological-areal similarity, computed separately on even/odd characters.

    For a query character c, the neighbour graph is taken from the matrix built
    on the *opposite* character parity, so c never contributes to its own
    neighbour set.  This is the strict-LOCO version of the similarity graph.
    """
    n = len(models)
    dims = [len(gvocab[s]) for s in SLOTS]
    sims: Dict[int, np.ndarray] = {}
    for par in (0, 1):
        X = np.zeros((n, sum(dims)), dtype=np.float64)
        for i, m in enumerate(models):
            sub = df[(df["Language_ID"] == m["id"]) & (df["parity"] == par)]
            if len(sub) == 0:
                sub = df[df["Language_ID"] == m["id"]]
            off = 0
            for slot, dim in zip(SLOTS, dims):
                cnt = np.bincount(sub[f"g_{slot}"].to_numpy(np.int32), minlength=dim).astype(np.float64)
                tot = cnt.sum()
                if tot > 0:
                    X[i, off:off + dim] = cnt / tot
                off += dim
        weights = np.concatenate([
            np.full(dims[0], 1.0), np.full(dims[1], 1.4), np.full(dims[2], 0.6),
        ])
        X = X * weights
        norm = np.linalg.norm(X, axis=1, keepdims=True)
        norm[norm == 0] = 1.0
        Xn = X / norm
        sims[par] = Xn @ Xn.T

    # Inventory Jaccard.
    jac = np.ones((n, n), dtype=np.float64)
    invs = [{s: set(int(x) for x in m[s]["cats"]) for s in SLOTS} for m in models]
    for i in range(n):
        for j in range(i + 1, n):
            vals = []
            for s in SLOTS:
                a, b = invs[i][s], invs[j][s]
                vals.append(len(a & b) / max(1, len(a | b)))
            jac[i, j] = jac[j, i] = float(np.mean(vals))

    geo_sim = np.exp(-haversine_matrix(lang) / 180.0)
    subgroup = lang["Subgroup"].fillna("").astype(str).to_numpy()
    sub_sim = np.zeros((n, n), dtype=np.float64)
    for i in range(n):
        for j in range(n):
            if subgroup[i] == subgroup[j]:
                sub_sim[i, j] = 1.0
            elif subgroup[i].split("－")[:2] == subgroup[j].split("－")[:2]:
                sub_sim[i, j] = 0.5

    combined = {}
    for par in (0, 1):
        phon = 0.45 * sims[par] + 0.55 * jac
        combined[par] = 0.45 * phon + 0.35 * geo_sim + 0.20 * sub_sim
    return combined


def build_neighbors(models: List[dict], sims: Dict[int, np.ndarray],
                    k: int = N_NEIGHBORS) -> Dict[int, Dict[int, List[Tuple[int, float]]]]:
    modern = np.array([not m["is_historical"] for m in models])
    out: Dict[int, Dict[int, List[Tuple[int, float]]]] = {}
    for i, m in enumerate(models):
        out[i] = {0: [], 1: []}
        if m["is_historical"]:
            continue
        for par in (0, 1):
            S = sims[1 - par].copy()
            S[i, i] = -np.inf
            S[:, ~modern] = -np.inf
            cand = np.argsort(-S[i])[:k]
            cand = [int(j) for j in cand if np.isfinite(S[i, j]) and S[i, j] > 0]
            if not cand:
                continue
            w = np.array([S[i, j] for j in cand], dtype=np.float64)
            w = w ** 2
            w = w / w.sum()
            out[i][par] = list(zip(cand, w.tolist()))
    return out


# ---------------------------------------------------------------------------
# 4. Exact LOCO pairwise correspondence tables
# ---------------------------------------------------------------------------
def build_pair_tables(models: List[dict], pairs: Iterable[Tuple[int, int]]) -> Dict[Tuple[int, int], dict]:
    tables: Dict[Tuple[int, int], dict] = {}
    for i, j in sorted(pairs):
        A, B = models[i], models[j]  # target A, peer B
        chars = sorted(set(A["char_rows"]).intersection(B["char_rows"]))
        tab = {}
        for slot in SLOTS:
            M = np.zeros((B[slot]["V"], A[slot]["V"]), dtype=np.float64)
            for ch in chars:
                T = A["char_targets"][slot][ch]
                P = B["char_targets"][slot][ch]
                nT, nP = len(T), len(P)
                w = 1.0 / (nT * nP)
                if nT == 1 and nP == 1:
                    M[P[0], T[0]] += w
                else:
                    np.add.at(M, (np.repeat(P, nT), np.tile(T, nP)), w)
            tab[slot] = (M, M.sum(axis=1))
        tables[(i, j)] = tab
    return tables


# ---------------------------------------------------------------------------
# 5. Middle Chinese predictor
# ---------------------------------------------------------------------------
MC_LEVELS = {
    "onset": [
        ("mc_initial",),
        ("mc_initial", "mc_division"),
        ("mc_initial", "mc_division", "mc_kaihe"),
        ("mc_initial", "mc_division", "mc_kaihe", "mc_she"),
    ],
    "rhyme": [
        ("mc_she", "mc_tone_entering"),
        ("mc_she", "mc_division", "mc_tone_entering"),
        ("mc_she", "mc_division", "mc_kaihe", "mc_tone_entering"),
        ("mc_she", "mc_division", "mc_kaihe", "mc_tone_entering", "mc_is_labial"),
    ],
    "tone": [
        ("mc_tone",),
        ("mc_tone", "mc_voicing"),
    ],
}


def build_mc_tables(m: dict, df: pd.DataFrame) -> dict:
    sub = df.iloc[m["rows"]]
    has = sub["has_mc"].to_numpy(bool)
    feats = {c: sub[c].to_numpy() for c in
             ("mc_initial", "mc_division", "mc_kaihe", "mc_she", "mc_tone", "mc_voicing")}
    feats["mc_tone_entering"] = np.where(feats["mc_tone"] == "入", "1", "0")
    feats["mc_is_labial"] = np.where(np.isin(feats["mc_initial"], ["幫", "滂", "並", "明"]), "1", "0")
    tables = {}
    for slot in SLOTS:
        V = m[slot]["V"]
        tgt = m[slot]["l"]
        levels = {}
        for li, cols in enumerate(MC_LEVELS[slot], start=1):
            keys = []
            for i in range(len(sub)):
                if not has[i]:
                    keys.append(None)
                else:
                    keys.append("|".join(str(feats[c][i]) for c in cols))
            codes, uniques = pd.factorize(pd.Series(keys), sort=False)
            nctx = len(uniques)
            counts = np.zeros((nctx, V), dtype=np.float64)
            mask = codes >= 0
            np.add.at(counts, (codes[mask], tgt[mask]), 1.0)
            levels[li] = {
                "codes": codes.astype(np.int32),
                "counts": counts,
                "totals": counts.sum(axis=1),
            }
        unigram = np.zeros(V, dtype=np.float64)
        np.add.at(unigram, tgt[has], 1.0)
        tables[slot] = {"levels": levels, "unigram": unigram, "total": float(unigram.sum())}
    return tables


def char_correction_matrix(m: dict, tgt: np.ndarray, codes: np.ndarray,
                           n_rows: int, V: int) -> Tuple[np.ndarray, np.ndarray]:
    """Counts contributed by each query character itself, per context row."""
    corr = np.zeros((n_rows, V), dtype=np.float64)
    corr_total = np.zeros(n_rows, dtype=np.float64)
    for ch, rows in m["char_rows"].items():
        if len(rows) == 1:
            r = int(rows[0])
            if codes[r] >= 0:
                corr[r, tgt[r]] += 1.0
                corr_total[r] += 1.0
        else:
            ctx = codes[rows]
            for cv in np.unique(ctx[ctx >= 0]):
                grp = rows[ctx == cv]
                u, cnt = np.unique(tgt[grp], return_counts=True)
                corr[np.ix_(grp, u)] += cnt[None, :]
                corr_total[grp] += len(grp)
    return corr, corr_total


def mc_predict(m: dict, mc_tables: dict, alpha: float = MC_ALPHA,
               kappa: float = MC_KAPPA) -> dict:
    n = m["n"]
    has = m["has_mc"]
    out = {"P": {}, "allowed": {}, "den": {}, "alpha": alpha, "V": {}}
    for slot in SLOTS:
        V = m[slot]["V"]
        tgt = m[slot]["l"]
        tab = mc_tables[slot]
        allowed = np.ones((n, V), dtype=bool)
        for ch, rows in m["char_rows"].items():
            ex = m["excl"][slot].get(ch, [])
            if ex:
                allowed[np.ix_(rows, ex)] = False

        # c's own unigram counts
        c0 = np.zeros((n, V), dtype=np.float64)
        for ch, rows in m["char_rows"].items():
            rows_mc = rows[m["has_mc"][rows]]
            if len(rows_mc) == 0:
                continue
            u, cnt = np.unique(tgt[rows_mc], return_counts=True)
            c0[np.ix_(rows, u)] += cnt[None, :]
        den = tab["total"] - c0.sum(axis=1) + alpha * V
        P = (tab["unigram"][None, :] - c0 + alpha) / np.maximum(den[:, None], 1e-12)
        P[~has, :] = np.nan

        for li in sorted(tab["levels"]):
            L = tab["levels"][li]
            corr, corr_total = char_correction_matrix(m, tgt, L["codes"], n, V)
            ctx = L["codes"]
            valid = ctx >= 0
            counts_adj = np.zeros((n, V), dtype=np.float64)
            totals_adj = np.zeros(n, dtype=np.float64)
            counts_adj[valid] = L["counts"][ctx[valid]] - corr[valid]
            totals_adj[valid] = L["totals"][ctx[valid]] - corr_total[valid]
            np.maximum(counts_adj, 0.0, out=counts_adj)
            ok = valid & (totals_adj > 0)
            update = (counts_adj + kappa * P) / (totals_adj[:, None] + kappa)
            P = np.where(ok[:, None], update, P)

        P = np.maximum(P, 0.0)
        P[~has, :] = np.nan
        out["P"][slot] = P
        out["allowed"][slot] = allowed
        out["den"][slot] = den
        out["V"][slot] = V
    return out


# ---------------------------------------------------------------------------
# 6. Peer predictor (exact LOCO, vectorised)
# ---------------------------------------------------------------------------
def compute_nneighbors(models: List[dict], neighbors: Dict[int, Dict[int, List[Tuple[int, float]]]]):
    for i, m in enumerate(models):
        nn = np.zeros(m["n"], dtype=np.int16)
        for par in (0, 1):
            rows_p = np.where(m["parity"] == par)[0]
            for j, _ in neighbors[i][par]:
                lo, hi = flat_ranges(models[j], "onset", m["char_ids"])
                jn = hi - lo
                nn[rows_p] += (jn[rows_p] > 0).astype(np.int16)
        m["nneigh"] = nn


def peer_predict(m: dict, i: int, models: List[dict],
                 tables: Dict[Tuple[int, int], dict],
                 neighbors: Dict[int, List[Tuple[int, float]]],
                 alpha: float = PEER_ALPHA) -> dict:
    n = m["n"]
    out = {"P": {}, "allowed": {}, "den": {}, "alpha": alpha, "V": {}}
    for slot in SLOTS:
        V = m[slot]["V"]
        num = np.zeros((n, V), dtype=np.float64)
        den = np.zeros(n, dtype=np.float64)
        allowed = np.ones((n, V), dtype=bool)
        for ch, rows in m["char_rows"].items():
            ex = m["excl"][slot].get(ch, [])
            if ex:
                allowed[np.ix_(rows, ex)] = False

        tlo, thi = flat_ranges(m, slot, m["char_ids"])
        tn = thi - tlo
        t_total = int(tn.sum())
        t_rows = np.repeat(np.arange(n), tn)
        t_off = np.arange(t_total) - np.repeat(np.cumsum(tn) - tn, tn)
        t_cols = m["flat"][slot][1][tlo[t_rows] + t_off]

        for par in (0, 1):
            rows_p = np.where(m["parity"] == par)[0]
            if len(rows_p) == 0:
                continue
            mask_p = np.zeros(n, dtype=bool)
            mask_p[rows_p] = True
            cp = mask_p[t_rows]
            c_rows, c_cols = t_rows[cp], t_cols[cp]
            for j, w in neighbors[par]:
                M, marg = tables[(i, j)][slot]
                jlo, jhi = flat_ranges(models[j], slot, m["char_ids"])
                jn = jhi - jlo
                total = int(jn.sum())
                if total == 0:
                    continue
                jflat_char = models[j]["flat"][slot][0]
                jpos = np.searchsorted(jflat_char, m["char_ids"], side="left")
                jpos = np.minimum(jpos, max(0, len(jflat_char) - 1))
                ssq = np.where(jn > 0, models[j]["flat_ssq"][slot][jpos], 0)
                s_rows = np.repeat(np.arange(n), jn)
                s_off = np.arange(total) - np.repeat(np.cumsum(jn) - jn, jn)
                s_cols = models[j]["flat"][slot][1][jlo[s_rows] + s_off]
                s_dat = np.repeat(1.0 / np.maximum(jn, 1), jn)
                S = csr_matrix((s_dat, (s_rows, s_cols)), shape=(n, M.shape[0]))
                Sp = S[rows_p]
                num[rows_p] += w * (Sp @ M)
                den[rows_p] += w * (Sp @ marg)
                # remove the query character's own contribution,
                # accounting for duplicate readings that share a slot category
                corr = w * ssq / (np.maximum(tn, 1) * np.maximum(jn, 1) ** 2)
                c_vals = np.repeat(corr, tn)[cp]
                np.add.at(num, (c_rows, c_cols), -c_vals)
                den[rows_p] -= w * ssq[rows_p] / np.maximum(jn[rows_p], 1) ** 2

        P = (np.maximum(num, 0.0) + alpha) / np.maximum(den[:, None] + alpha * V, 1e-12)
        P = np.maximum(P, 0.0)
        P[m["nneigh"] < 3] = np.nan
        out["P"][slot] = P
        out["allowed"][slot] = allowed
        out["den"][slot] = den
        out["V"][slot] = V
    return out


def combine_predictions(mc: dict, peer: dict, w_mc: float = COMBO_W_MC) -> dict:
    out = {"P": {}, "allowed": {}, "alpha": None, "V": {}}
    for slot in SLOTS:
        P = w_mc * mc["P"][slot] + (1.0 - w_mc) * peer["P"][slot]
        out["P"][slot] = P
        out["allowed"][slot] = mc["allowed"][slot] & peer["allowed"][slot]
        out["V"][slot] = mc["V"][slot]
    return out


def top3_details(P: np.ndarray, allowed: np.ndarray, valid: np.ndarray):
    """Return top-3 category ids and probabilities for each valid row."""
    n, V = P.shape
    ids = np.full((n, 3), -1, dtype=np.int32)
    probs = np.zeros((n, 3), dtype=np.float64)
    if not valid.any():
        return ids, probs
    Pp = np.where(allowed, P, -np.inf)
    Pp = np.where(np.isnan(Pp), -np.inf, Pp)
    sub = np.where(valid)[0]
    kk = min(3, V)
    order = np.argsort(-Pp[sub], axis=1)[:, :kk]
    ids[sub, :kk] = order
    raw_probs = P[sub[:, None], order]
    finite = np.isfinite(Pp[sub[:, None], order])
    probs[sub, :kk] = np.where(finite, raw_probs, 0.0)
    return ids, probs


def joint_top3_correct(details: Dict[str, Tuple[np.ndarray, np.ndarray]],
                       tgt: Dict[str, np.ndarray], ok3_slotwise: np.ndarray,
                       P: Dict[str, np.ndarray]) -> np.ndarray:
    """Exact top-3 over the 3x3x3 factorised syllable product."""
    n = len(ok3_slotwise)
    out = np.zeros(n, dtype=bool)
    sub = np.where(ok3_slotwise)[0]
    if len(sub) == 0:
        return out
    po = details["onset"][1][sub]
    pr = details["rhyme"][1][sub]
    pt = details["tone"][1][sub]
    scores = (po[:, :, None, None] * pr[:, None, :, None] * pt[:, None, None, :])
    obs = (P["onset"][sub, tgt["onset"][sub]]
           * P["rhyme"][sub, tgt["rhyme"][sub]]
           * P["tone"][sub, tgt["tone"][sub]])
    rank = (scores > obs[:, None, None, None] + 1e-15).sum(axis=(1, 2, 3)) + 1
    out[sub] = rank <= 3
    return out


def topk_correct(P: np.ndarray, tgt: np.ndarray, allowed: np.ndarray,
                 valid: np.ndarray, k: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return top-1 ids, top-1 correctness, top-k correctness for valid rows."""
    n = len(tgt)
    top1 = np.full(n, -1, dtype=np.int32)
    ok1 = np.zeros(n, dtype=bool)
    okk = np.zeros(n, dtype=bool)
    if not valid.any():
        return top1, ok1, okk
    Pp = np.where(allowed, P, -np.inf)
    Pp = np.where(np.isnan(Pp), -np.inf, Pp)
    sub = np.where(valid)[0]
    top1[sub] = np.argmax(Pp[sub], axis=1)
    ok1[sub] = (top1[sub] == tgt[sub]) & allowed[sub, tgt[sub]]
    kk = min(k, Pp.shape[1])
    order = np.argpartition(-Pp[sub], kk - 1, axis=1)[:, :kk]
    okk[sub] = (order == tgt[sub, None]).any(axis=1) & allowed[sub, tgt[sub]]
    return top1, ok1, okk


# ---------------------------------------------------------------------------
# 7. Neighbour consensus and shared-reflex counts
# ---------------------------------------------------------------------------
def shared_reflex_counts(df: pd.DataFrame) -> Dict[Tuple[str, str], int]:
    uniq = df[["char", "reflex", "Language_ID"]].drop_duplicates()
    counts = uniq.groupby(["char", "reflex"], sort=False).size()
    return {(str(c), str(r)): int(v) for (c, r), v in counts.items()}


def consensus_for_dialect(m: dict, models: List[dict],
                          neighbors: Dict[int, List[Tuple[int, float]]],
                          gvocab: Dict[str, List[str]]) -> dict:
    """Modal sister-dialect reflex, agreement, and modal raw IPA for each char."""
    n = m["n"]
    out = {
        "onset": np.full(n, "", dtype=object),
        "rhyme": np.full(n, "", dtype=object),
        "tone": np.full(n, "", dtype=object),
        "raw": np.full(n, "", dtype=object),
        "agreement": np.full(n, np.nan, dtype=np.float64),
        "n_attested": np.zeros(n, dtype=np.int16),
        "n_consensus": np.zeros(n, dtype=np.int16),
    }
    for ch, rows in m["char_rows"].items():
        votes: Counter = Counter()
        raw_votes: Dict[Tuple[str, str, str], Counter] = defaultdict(Counter)
        n_att = 0
        par = int(m["parity"][rows[0]])
        for j, _ in neighbors[par]:
            jr = models[j]["char_rows"].get(ch)
            if jr is None or len(jr) == 0:
                continue
            n_att += 1
            nP = len(jr)
            for r in jr:
                key = (
                    models[j]["onset"]["cat_str"][int(models[j]["onset"]["l"][r])],
                    models[j]["rhyme"]["cat_str"][int(models[j]["rhyme"]["l"][r])],
                    models[j]["tone"]["cat_str"][int(models[j]["tone"]["l"][r])],
                )
                votes[key] += 1.0 / nP
                raw_votes[key][models[j]["raw_ipa"][r]] += 1.0 / nP
        if n_att == 0 or not votes:
            continue
        best_key, best_vote = votes.most_common(1)[0]
        best_raw = raw_votes[best_key].most_common(1)[0][0]
        agreement = best_vote / n_att
        for r in rows:
            out["onset"][r] = best_key[0]
            out["rhyme"][r] = best_key[1]
            out["tone"][r] = best_key[2]
            out["raw"][r] = best_raw
            out["agreement"][r] = agreement
            out["n_attested"][r] = n_att
            out["n_consensus"][r] = int(round(best_vote))
    return out


# ---------------------------------------------------------------------------
# 8. Synthetic error injection
# ---------------------------------------------------------------------------
def select_injections(df: pd.DataFrame, models: List[dict], gvocab: Dict[str, List[str]],
                      n_per_class: int = N_INJECT_PER_CLASS,
                      seed: int = SEED) -> pd.DataFrame:
    """Select 4 x 500 clean readings and build realistic corrupted readings."""
    rng = np.random.default_rng(seed)
    n = len(df)
    has_mc = df["has_mc"].to_numpy(bool)
    base_ok = has_mc.copy()
    for m in models:
        base_ok[m["rows"]] &= (m["nneigh"] >= 3)

    onset = df["onset"].to_numpy()
    coda = df["coda"].to_numpy()
    tone = df["tone"].to_numpy()
    dialect = df["Language_ID"].to_numpy()

    tone_vocab = {m["id"]: m["tone"]["cat_str"] for m in models}
    dialect_rows = {m["id"]: m["rows"] for m in models}

    classes = ["aspiration", "tone", "row_shift", "coda"]
    pools = {}
    pools["aspiration"] = np.where(base_ok & np.isin(onset, list(ASPIRATION_PAIRS)))[0]
    tone_ok = np.array([len(tone_vocab[d]) > 1 for d in dialect])
    pools["tone"] = np.where(base_ok & tone_ok)[0]
    pools["row_shift"] = np.where(base_ok)[0]
    pools["coda"] = np.where(base_ok & (np.isin(coda, NASAL_CODAS) | np.isin(coda, STOP_CODAS)))[0]

    used = set()
    records = []
    for cls in classes:
        pool = pools[cls].copy()
        rng.shuffle(pool)
        picked = []
        for r in pool:
            if int(r) in used:
                continue
            picked.append(int(r))
            used.add(int(r))
            if len(picked) >= n_per_class:
                break
        for r in picked:
            d = str(dialect[r])
            m = next(mm for mm in models if mm["id"] == d)
            o = str(onset[r])
            rh = str(df.at[r, "rhyme"])
            t = str(tone[r])
            if cls == "aspiration":
                o = ASPIRATION_PAIRS[o]
            elif cls == "tone":
                # choose a different tone that is phonologically possible in d
                tgt_local = int(m["tone"]["l"][np.where(m["rows"] == r)[0][0]])
                choices = [x for x in range(m["tone"]["V"]) if x != tgt_local]
                t = str(m["tone"]["cat_str"][int(rng.choice(choices))])
            elif cls == "row_shift":
                cand = dialect_rows[d]
                rr = int(rng.choice(cand))
                tries = 0
                clean_tuple = (str(onset[r]), str(df.at[r, "rhyme"]), str(tone[r]))
                while tries < 100:
                    if rr != r and (str(df.at[rr, "onset"]), str(df.at[rr, "rhyme"]),
                                    str(df.at[rr, "tone"])) != clean_tuple:
                        break
                    rr = int(rng.choice(cand))
                    tries += 1
                o = str(df.at[rr, "onset"])
                rh = str(df.at[rr, "rhyme"])
                t = str(df.at[rr, "tone"])
            else:  # coda
                c0 = str(df.at[r, "coda"])
                opts = sorted((set(NASAL_CODAS) if c0 in NASAL_CODAS else set(STOP_CODAS)) - {c0})
                c1 = str(rng.choice(opts))
                rh = f"{df.at[r, 'medial']}|{df.at[r, 'nucleus']}|{c1}"
            records.append({
                "row": r, "dialect": d, "perturbation": cls,
                "clean_onset": str(onset[r]), "clean_rhyme": str(df.at[r, "rhyme"]),
                "clean_tone": str(tone[r]),
                "obs_onset": str(o), "obs_rhyme": str(rh), "obs_tone": str(t),
            })
    return pd.DataFrame(records)


def score_injections(inj: pd.DataFrame, models: List[dict], g2pos: np.ndarray,
                     mc_pred: dict, peer_pred: dict, comb_pred: dict,
                     gid: Dict[str, Dict[str, int]], w_mc: float) -> List[dict]:
    """Score clean and corrupted forms under all three models."""
    out = []
    n = len(g2pos)
    for rec in inj.itertuples(index=False):
        r = int(rec.row)
        pos = int(g2pos[r])
        if pos < 0:
            continue
        # find the dialect model via position mapping is ambiguous; rec.dialect used
        m = next(mm for mm in models if mm["id"] == rec.dialect)
        if pos >= m["n"]:
            continue
        vals = {}
        for label in ("mc", "peer", "comb"):
            if label == "mc":
                P, allowed, den, alpha, valid = mc_pred["P"], mc_pred["allowed"], mc_pred["den"], MC_ALPHA, True
            elif label == "peer":
                P, allowed, den, alpha, valid = peer_pred["P"], peer_pred["allowed"], peer_pred["den"], PEER_ALPHA, (m["nneigh"][pos] >= 3)
            else:
                P, allowed, den, alpha, valid = comb_pred["P"], comb_pred["allowed"], None, None, True
            ps = []
            for slot, obs in (("onset", rec.obs_onset), ("rhyme", rec.obs_rhyme), ("tone", rec.obs_tone)):
                g = gid[slot].get(str(obs), -1)
                lid = m[slot]["g2l"].get(int(g), -1) if g >= 0 else -1
                if lid >= 0:
                    p = float(P[slot][pos, lid])
                else:
                    if label == "mc":
                        floor = MC_ALPHA / (float(mc_pred["den"][slot][pos]) + MC_ALPHA * (m[slot]["V"] + 1))
                    elif label == "peer":
                        floor = PEER_ALPHA / (float(peer_pred["den"][slot][pos]) + PEER_ALPHA * (m[slot]["V"] + 1))
                    else:
                        fm = MC_ALPHA / (float(mc_pred["den"][slot][pos]) + MC_ALPHA * (m[slot]["V"] + 1))
                        fp = PEER_ALPHA / (float(peer_pred["den"][slot][pos]) + PEER_ALPHA * (m[slot]["V"] + 1))
                        floor = w_mc * fm + (1 - w_mc) * fp
                    p = floor
                ps.append(max(float(p), 1e-300))
            vals[label] = float(-np.log2(ps[0]) - np.log2(ps[1]) - np.log2(ps[2]))
        # clean scores
        cleans = {}
        for label in ("mc", "peer", "comb"):
            if label == "mc":
                P = mc_pred["P"]
            elif label == "peer":
                P = peer_pred["P"]
            else:
                P = comb_pred["P"]
            ps = []
            for slot, obs in (("onset", rec.clean_onset), ("rhyme", rec.clean_rhyme), ("tone", rec.clean_tone)):
                g = gid[slot][str(obs)]
                lid = m[slot]["g2l"][int(g)]
                ps.append(max(float(P[slot][pos, lid]), 1e-300))
            cleans[label] = float(-np.log2(ps[0]) - np.log2(ps[1]) - np.log2(ps[2]))
        for label in ("mc", "peer", "comb"):
            out.append({"perturbation": rec.perturbation, "model": label,
                        "score": vals[label], "clean": cleans[label]})
    return out


# ---------------------------------------------------------------------------
# 9. Per-dialect scoring pass
# ---------------------------------------------------------------------------
SCORE_STRING_COLS = [
    "consensus_onset", "consensus_rhyme", "consensus_tone", "consensus_raw_ipa",
    "mc_pred_onset", "mc_pred_rhyme", "mc_pred_tone",
    "peer_pred_onset", "peer_pred_rhyme", "peer_pred_tone",
    "comb_pred_onset", "comb_pred_rhyme", "comb_pred_tone",
]
SCORE_FLOAT_COLS = [
    "peer_agreement", "n_shared_dialects",
    "surp_mc_onset", "surp_mc_rhyme", "surp_mc_tone", "surp_mc_total",
    "surp_peer_onset", "surp_peer_rhyme", "surp_peer_tone", "surp_peer_total",
    "surp_comb_onset", "surp_comb_rhyme", "surp_comb_tone", "surp_comb_total",
]
SCORE_BOOL_COLS = []
for _model in ("mc", "peer", "comb"):
    for _slot in SLOTS:
        SCORE_BOOL_COLS += [f"top1_{_model}_{_slot}", f"top3_{_model}_{_slot}"]
    SCORE_BOOL_COLS += [f"top3joint_{_model}"]


def allocate_scores(n_rows: int) -> dict:
    out = {}
    for c in SCORE_STRING_COLS:
        out[c] = np.full(n_rows, "", dtype=object)
    for c in SCORE_FLOAT_COLS:
        out[c] = np.full(n_rows, np.nan, dtype=np.float64)
    for c in SCORE_BOOL_COLS:
        out[c] = np.zeros(n_rows, dtype=bool)
    out["n_peer_neighbors"] = np.zeros(n_rows, dtype=np.int16)
    out["n_consensus"] = np.zeros(n_rows, dtype=np.int16)
    out["char_single_reading"] = np.zeros(n_rows, dtype=bool)
    return out


def process_dialect(m: dict, i: int, models: List[dict], mc_tables: dict,
                    tables: Dict[Tuple[int, int], dict],
                    neighbors: Dict[int, List[Tuple[int, float]]],
                    gvocab: Dict[str, List[str]], gchar2id: Dict[str, int],
                    shared_map: Dict[Tuple[str, str], int],
                    scores: dict, g2pos: np.ndarray, reflex_arr: np.ndarray,
                    injections: pd.DataFrame, gid: Dict[str, Dict[str, int]]) -> List[dict]:
    rows = m["rows"]
    n = m["n"]

    mc_pred = mc_predict(m, mc_tables)
    peer_pred = peer_predict(m, i, models, tables, neighbors)
    comb_pred = combine_predictions(mc_pred, peer_pred)

    cons = consensus_for_dialect(m, models, neighbors, gvocab)
    scores["n_peer_neighbors"][rows] = m["nneigh"]
    scores["peer_agreement"][rows] = cons["agreement"]
    scores["n_consensus"][rows] = cons["n_consensus"]
    for slot in SLOTS:
        scores[f"consensus_{slot}"][rows] = cons[slot]
    scores["consensus_raw_ipa"][rows] = cons["raw"]

    # shared-reflex count
    for pos, r in enumerate(rows):
        ch = m["char"][pos]
        scores["n_shared_dialects"][r] = shared_map.get((ch, str(reflex_arr[r])), 1)
    scores["char_single_reading"][rows] = [m["char_nread"][ch] == 1 for ch in m["char"]]

    for label, pred, valid in (
        ("mc", mc_pred, m["has_mc"]),
        ("peer", peer_pred, m["nneigh"] >= 3),
        ("comb", comb_pred, m["has_mc"] & (m["nneigh"] >= 3)),
    ):
        details = {}
        ok3_all = np.ones(n, dtype=bool)
        for slot in SLOTS:
            P = pred["P"][slot]
            allowed = pred["allowed"][slot]
            tgt = m[slot]["l"]
            top1, ok1, ok3 = topk_correct(P, tgt, allowed, valid, 3)
            ok3_all &= ok3
            scores[f"top1_{label}_{slot}"][rows] = ok1
            scores[f"top3_{label}_{slot}"][rows] = ok3
            details[slot] = top3_details(P, allowed, valid)
            p_obs = P[np.arange(n), tgt]
            bits = -np.log2(np.maximum(p_obs, 1e-300))
            bits[~valid] = np.nan
            scores[f"surp_{label}_{slot}"][rows] = bits
            # predicted modal strings
            str_col = f"{label}_pred_{slot}"
            vals = np.full(n, "", dtype=object)
            for pos in np.where(valid)[0]:
                lid = int(top1[pos])
                if lid >= 0:
                    vals[pos] = m[slot]["cat_str"][lid]
            scores[str_col][rows] = vals
        scores[f"surp_{label}_total"][rows] = (
            scores[f"surp_{label}_onset"][rows]
            + scores[f"surp_{label}_rhyme"][rows]
            + scores[f"surp_{label}_tone"][rows]
        )
        joint = joint_top3_correct(details, {sl: m[sl]["l"] for sl in SLOTS},
                                   ok3_all & valid, pred["P"])
        scores[f"top3joint_{label}"][rows] = joint

    # synthetic injections belonging to this dialect
    inj_d = injections[injections["dialect"] == m["id"]]
    if len(inj_d):
        return score_injections(inj_d, models, g2pos, mc_pred, peer_pred, comb_pred, gid, COMBO_W_MC)
    return []




# ---------------------------------------------------------------------------
# 10. Calibration metrics
# ---------------------------------------------------------------------------
def model_metrics(S: pd.DataFrame, mask: np.ndarray, model: str) -> dict:
    out = {"n": int(mask.sum()), "slots": {}}
    if not mask.any():
        return out
    for slot in SLOTS:
        out["slots"][slot] = {
            "top1": float(S.loc[mask, f"top1_{model}_{slot}"].mean()),
            "top3": float(S.loc[mask, f"top3_{model}_{slot}"].mean()),
            "bits": float(S.loc[mask, f"surp_{model}_{slot}"].mean()),
        }
    full1 = np.ones(int(mask.sum()), dtype=bool)
    full3 = np.ones(int(mask.sum()), dtype=bool)
    for slot in SLOTS:
        full1 &= S.loc[mask, f"top1_{model}_{slot}"].to_numpy(bool)
        full3 &= S.loc[mask, f"top3_{model}_{slot}"].to_numpy(bool)
    out["full_syllable"] = {
        "top1": float(full1.mean()),
        "top3": float(full3.mean()),
        "top3_joint": float(S.loc[mask, f"top3joint_{model}"].mean()),
        "bits": float(S.loc[mask, f"surp_{model}_total"].mean()),
    }
    return out


def _paired_comparison(S: pd.DataFrame, mask: np.ndarray, mod_a: str, mod_b: str) -> dict:
    """Paired token-level McNemar and dialect-level Wilcoxon tests on identical rows."""
    from scipy.stats import binomtest, wilcoxon

    sub = S.loc[mask]
    a_ok = (
        sub[f"top1_{mod_a}_onset"].to_numpy(bool)
        & sub[f"top1_{mod_a}_rhyme"].to_numpy(bool)
        & sub[f"top1_{mod_a}_tone"].to_numpy(bool)
    )
    b_ok = (
        sub[f"top1_{mod_b}_onset"].to_numpy(bool)
        & sub[f"top1_{mod_b}_rhyme"].to_numpy(bool)
        & sub[f"top1_{mod_b}_tone"].to_numpy(bool)
    )
    # Discordant pairs: n10 = A correct & B wrong; n01 = A wrong & B correct
    n10 = int(np.sum(a_ok & ~b_ok))
    n01 = int(np.sum(~a_ok & b_ok))
    n_disc = n10 + n01
    if n_disc > 0:
        # Normal-approx chi2 with continuity correction (and exact binomial when small)
        if n_disc <= 5000:
            p_mcnemar = float(binomtest(n10, n_disc, 0.5).pvalue)
        else:
            z = (abs(n10 - n01) - 1.0) / math.sqrt(n_disc)
            from scipy.stats import norm
            p_mcnemar = float(max(2.0 * norm.sf(z), 1e-300))
        chi2 = float((abs(n10 - n01) - 1.0) ** 2 / n_disc)
    else:
        p_mcnemar, chi2 = 1.0, 0.0

    # Dialect-level paired Wilcoxon signed-rank test (accounts for within-dialect clustering)
    tmp = pd.DataFrame({
        "dialect": sub["Language_ID"].to_numpy(),
        "a_top1": a_ok.astype(float),
        "b_top1": b_ok.astype(float),
        "a_bits": sub[f"surp_{mod_a}_total"].to_numpy(float),
        "b_bits": sub[f"surp_{mod_b}_total"].to_numpy(float),
    })
    by_d = tmp.groupby("dialect", sort=True).mean()
    d_top1 = (by_d["a_top1"] - by_d["b_top1"]).to_numpy()
    d_bits = (by_d["a_bits"] - by_d["b_bits"]).to_numpy()
    n_d = int(len(by_d))
    if n_d >= 5 and np.any(d_top1 != 0):
        w_t1, p_w_t1 = wilcoxon(d_top1)
        w_bt, p_w_bt = wilcoxon(d_bits)
    else:
        w_t1, p_w_t1, w_bt, p_w_bt = 0.0, 1.0, 0.0, 1.0

    return {
        "n_rows": int(len(sub)),
        "n_dialects": n_d,
        "delta_top1": float(a_ok.mean() - b_ok.mean()),
        "delta_bits": float(
            sub[f"surp_{mod_a}_total"].mean() - sub[f"surp_{mod_b}_total"].mean()
        ),
        "mcnemar_a_only": n10,
        "mcnemar_b_only": n01,
        "mcnemar_chi2": chi2,
        "mcnemar_p": float(max(p_mcnemar, 1e-300)),
        "dialect_mean_delta_top1": float(np.mean(d_top1)),
        "dialect_median_delta_top1": float(np.median(d_top1)),
        "dialect_win_rate_top1": float(np.mean(d_top1 > 0)),
        "dialect_wilcoxon_top1_stat": float(w_t1),
        "dialect_wilcoxon_top1_p": float(max(float(p_w_t1), 1e-300)),
        "dialect_mean_delta_bits": float(np.mean(d_bits)),
        "dialect_median_delta_bits": float(np.median(d_bits)),
        "dialect_win_rate_bits": float(np.mean(d_bits < 0)),
        "dialect_wilcoxon_bits_stat": float(w_bt),
        "dialect_wilcoxon_bits_p": float(max(float(p_w_bt), 1e-300)),
    }


def _weight_cv_sensitivity(S: pd.DataFrame, common_mask: np.ndarray) -> dict:
    """2-fold character-parity CV over mixture weight w_MC in [0, 1] on common rows."""
    sub = S.loc[common_mask]
    grid = [0.00, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50, 0.80, 1.00]
    p_mc = {sl: np.power(2.0, -sub[f"surp_mc_{sl}"].to_numpy(float)) for sl in SLOTS}
    p_pr = {sl: np.power(2.0, -sub[f"surp_peer_{sl}"].to_numpy(float)) for sl in SLOTS}
    par = sub["parity"].to_numpy(int)

    def bits_for(w: float, idx_mask: np.ndarray) -> float:
        tot = np.zeros(int(idx_mask.sum()), dtype=np.float64)
        for sl in SLOTS:
            pm = w * p_mc[sl][idx_mask] + (1.0 - w) * p_pr[sl][idx_mask]
            tot += -np.log2(np.maximum(pm, 1e-300))
        return float(tot.mean())

    m0 = par == 0
    m1 = par == 1
    m_all = np.ones(len(sub), dtype=bool)
    curve = []
    for w in grid:
        curve.append({
            "w_mc": w,
            "bits_all": bits_for(w, m_all),
            "bits_parity0": bits_for(w, m0) if m0.any() else None,
            "bits_parity1": bits_for(w, m1) if m1.any() else None,
        })
    best_p0 = min(curve, key=lambda r: r["bits_parity0"] if r["bits_parity0"] is not None else 1e9)
    best_p1 = min(curve, key=lambda r: r["bits_parity1"] if r["bits_parity1"] is not None else 1e9)
    # Out-of-sample CV: tune w on parity 0, evaluate on parity 1, and vice versa
    oos_p1 = best_p0["bits_parity1"]
    oos_p0 = best_p1["bits_parity0"]
    at_fixed = next(r for r in curve if abs(r["w_mc"] - COMBO_W_MC) < 1e-9)
    return {
        "n_common": int(len(sub)),
        "fixed_w_mc": COMBO_W_MC,
        "fixed_bits_all": at_fixed["bits_all"],
        "cv_best_w_on_parity0": best_p0["w_mc"],
        "cv_best_w_on_parity1": best_p1["w_mc"],
        "cv_oos_bits_mean": float(0.5 * (oos_p0 + oos_p1)) if (oos_p0 is not None and oos_p1 is not None) else None,
        "grid": curve,
    }


def calibration_report(S: pd.DataFrame) -> dict:
    n = len(S)
    m_mc = S["has_mc"].to_numpy(bool)
    m_peer = (S["n_peer_neighbors"].to_numpy() >= 3)
    m_common = m_mc & m_peer
    own_masks = {"mc": m_mc, "peer": m_peer, "comb": m_common}

    report = {
        "evaluation_note": (
            "Primary 'overall' and 'by_tier' evaluate MC-only, Peer-only, and Combined 2-D on the "
            "identical common intersection (has_mc & n_peer_neighbors >= 3) for fair comparison. "
            "Per-model full eligible-domain metrics are reported separately in 'own_coverage'."
        ),
        "n_readings_total": int(n),
        "n_common_intersection": int(m_common.sum()),
        "overall": {},
        "by_tier": {},
        "own_coverage": {"overall": {}, "by_tier": {}},
        "paired_tests": {},
        "by_tier_paired": {},
        "weight_cv_sensitivity": _weight_cv_sensitivity(S, m_common),
    }
    tiers = sorted(S["tier_label"].unique())
    for model in ("mc", "peer", "comb"):
        # Primary: strict common intersection (identical 559,380 rows for all three models)
        report["overall"][model] = model_metrics(S, m_common, model)
        report["by_tier"][model] = {}
        # Secondary: per-model own full coverage
        report["own_coverage"]["overall"][model] = model_metrics(S, own_masks[model], model)
        report["own_coverage"]["by_tier"][model] = {}
        for tier in tiers:
            tm_common = m_common & (S["tier_label"].to_numpy() == tier)
            tm_own = own_masks[model] & (S["tier_label"].to_numpy() == tier)
            report["by_tier"][model][tier] = model_metrics(S, tm_common, model)
            report["own_coverage"]["by_tier"][model][tier] = model_metrics(S, tm_own, model)

    report["paired_tests"]["comb_vs_peer"] = _paired_comparison(S, m_common, "comb", "peer")
    report["paired_tests"]["comb_vs_mc"] = _paired_comparison(S, m_common, "comb", "mc")
    report["paired_tests"]["peer_vs_mc"] = _paired_comparison(S, m_common, "peer", "mc")
    for tier in tiers:
        tm = m_common & (S["tier_label"].to_numpy() == tier)
        if tm.any():
            report["by_tier_paired"][tier] = {
                "comb_vs_peer": _paired_comparison(S, tm, "comb", "peer"),
                "comb_vs_mc": _paired_comparison(S, tm, "comb", "mc"),
            }
    return report


# ---------------------------------------------------------------------------
# 11. 2-D taxonomy
# ---------------------------------------------------------------------------
def add_metadata(S: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
    cols = ["Language_ID", "dialect_slug", "dialect_name", "tier", "tier_label",
            "is_she", "is_island", "is_historical", "parity",
            "char", "seq", "raw_ipa", "onset", "rhyme", "tone", "reading_mark",
            "mc_pos", "mc_initial", "mc_division", "mc_she", "mc_tone", "mc_voicing",
            "reflex", "has_mc"]
    meta = df[cols].copy()
    return pd.concat([meta, S], axis=1)


def _rhyme_parts(rhyme: str) -> Tuple[str, str, str]:
    parts = str(rhyme).split("|")
    parts = (parts + ["", "", ""])[:3]
    return parts[0], parts[1], parts[2]


def mechanism(obs_onset: str, obs_rhyme: str, obs_tone: str,
              ref_onset: str, ref_rhyme: str, ref_tone: str) -> str:
    d_on = str(obs_onset) != str(ref_onset)
    d_rh = str(obs_rhyme) != str(ref_rhyme)
    d_to = str(obs_tone) != str(ref_tone)
    om, on, oc = _rhyme_parts(obs_rhyme)
    rm, rn, rc = _rhyme_parts(ref_rhyme)
    d_med, d_nuc, d_coda = om != rm, on != rn, oc != rc
    if d_to and not d_on and not d_rh:
        return "tone_digit_error"
    if d_on and not d_rh and not d_to:
        if ASPIRATION_PAIRS.get(str(obs_onset)) == str(ref_onset):
            return "aspiration_flip"
        return "place_or_manner_mismatch"
    if d_rh and not d_on and not d_to:
        if d_coda and not d_med and not d_nuc:
            return "coda_mismatch"
        return "place_or_manner_mismatch"
    if d_to and not d_on and not d_rh:
        return "tone_digit_error"
    return "row_shift_or_homograph_glitched"


def classify_quadrants(S: pd.DataFrame) -> Tuple[pd.DataFrame, dict]:
    S = S.copy()
    qual = S["has_mc"].to_numpy(bool) & (S["n_peer_neighbors"].to_numpy() >= 5)
    mc = S["surp_mc_total"].to_numpy(float)
    pe = S["surp_peer_total"].to_numpy(float)
    comb = S["surp_comb_total"].to_numpy(float)
    q = {
        "mc_high": float(np.nanquantile(mc[qual], 0.75)),
        "mc_med": float(np.nanquantile(mc[qual], 0.50)),
        "peer_high": float(np.nanquantile(pe[qual], 0.75)),
        "peer_med": float(np.nanquantile(pe[qual], 0.50)),
        "peer_low": float(np.nanquantile(pe[qual], 0.50)),
        "comb_high": float(np.nanquantile(comb[qual], 0.90)),
        "comb_med": float(np.nanquantile(comb[qual], 0.50)),
    }
    obs_reflex = S["reflex"].astype(str).to_numpy()
    cons_reflex = (S["consensus_onset"].astype(str) + "|" + S["consensus_rhyme"].astype(str)
                   + "|" + S["consensus_tone"].astype(str)).to_numpy()
    mc_reflex = (S["mc_pred_onset"].astype(str) + "|" + S["mc_pred_rhyme"].astype(str)
                 + "|" + S["mc_pred_tone"].astype(str)).to_numpy()
    agreement = S["peer_agreement"].to_numpy(float)
    nshared = S["n_shared_dialects"].to_numpy(float)
    mark = S["reading_mark"].astype(str).to_numpy()
    island = S["is_island"].to_numpy(bool)
    she = S["is_she"].to_numpy(bool)

    ncons = S["n_consensus"].to_numpy(float)
    q1 = (qual & (mc >= q["mc_high"]) & (pe >= q["peer_high"])
          & (agreement >= 0.80) & (ncons >= 8) & (nshared <= 1)
          & (obs_reflex != cons_reflex))
    q2 = (qual & (mc >= q["mc_high"]) & (pe <= q["peer_low"])
          & (nshared >= 3) & (obs_reflex != mc_reflex) & ~q1)
    q3 = (qual & ~q1 & ~q2
          & (mc >= q["mc_med"]) & (pe >= q["peer_med"])
          & ((comb >= q["comb_high"])
             | (((mark == "-") | (mark == "=") | island | she) & (comb >= q["comb_med"]))))
    quadrant = np.full(len(S), "", dtype=object)
    quadrant[qual] = "BACKGROUND"
    quadrant[q3] = "Q3_LOCAL_WENBAI_OR_CONTACT"
    quadrant[q2] = "Q2_SUBSTRATUM_OR_PANHAKKA_IRREGULAR"
    quadrant[q1] = "Q1_DATA_BUG_CANDIDATE"
    S["quadrant"] = quadrant
    subtype = np.full(len(S), "", dtype=object)
    subtype[q1] = "isolated_consensus_bug"
    subtype[q2] = "pan_hakka_shared_irregular"
    q3_mark = q3 & ((mark == "-") | (mark == "="))
    q3_isl = q3 & ((island | she) & ~q3_mark)
    q3_other = q3 & ~q3_mark & ~q3_isl
    subtype[q3_mark] = "marked_wenbai"
    subtype[q3_isl] = "island_or_she"
    subtype[q3_other] = "unresolved_high_high"
    S["taxonomy_subtype"] = subtype
    counts = {
        "qualifying_n": int(qual.sum()),
        "Q1_DATA_BUG_CANDIDATE": int(q1.sum()),
        "Q2_SUBSTRATUM_OR_PANHAKKA_IRREGULAR": int(q2.sum()),
        "Q3_LOCAL_WENBAI_OR_CONTACT": int(q3.sum()),
        "BACKGROUND": int((quadrant == "BACKGROUND").sum()),
    }
    return S, {"thresholds": q, "counts": counts}


def build_top500(S: pd.DataFrame) -> pd.DataFrame:
    qual = S["has_mc"].to_numpy(bool) & (S["n_peer_neighbors"].to_numpy() >= 5)
    idx = np.where(qual)[0]
    order = idx[np.argsort(-S["surp_comb_total"].to_numpy(float)[idx], kind="stable")][:TOP_N_AUDIT]
    T = S.iloc[order].copy()
    T.insert(0, "rank", np.arange(1, len(T) + 1))
    T["consensus_syllable"] = T["consensus_onset"].astype(str) + "|" + T["consensus_rhyme"].astype(str) + "|" + T["consensus_tone"].astype(str)
    T["observed_syllable"] = T["onset"].astype(str) + "|" + T["rhyme"].astype(str) + "|" + T["tone"].astype(str)
    T["mc_expected_syllable"] = T["mc_pred_onset"].astype(str) + "|" + T["mc_pred_rhyme"].astype(str) + "|" + T["mc_pred_tone"].astype(str)
    T["taxonomy_subtype"] = T["taxonomy_subtype"] if "taxonomy_subtype" in T.columns else ""
    T["error_mechanism"] = [
        mechanism(o, r, t, co, cr, ct)
        for o, r, t, co, cr, ct in zip(T["onset"], T["rhyme"], T["tone"],
                                       T["consensus_onset"], T["consensus_rhyme"], T["consensus_tone"])
    ]
    T["evidence"] = [
        f"MC={m:.2f} bits; Peer={p:.2f} bits; {int(nc)}/{int(n)} "
        f"sisters agree on {cr} ({ag:.0%})"
        for m, p, n, nc, cr, ag in zip(T["surp_mc_total"], T["surp_peer_total"],
                                       T["n_peer_neighbors"], T["n_consensus"],
                                       T["consensus_raw_ipa"], T["peer_agreement"])
    ]
    return T


def _canonicalize_q2_reflex(reflex: str) -> str:
    """Merge purely orthographic mid-back rounded vowel split (ɔ -> o) for Q2 grouping."""
    parts = str(reflex).split("|")
    if len(parts) == 5 and parts[2] == "ɔ":
        parts[2] = "o"
    return "|".join(parts)


def build_substratum(S: pd.DataFrame, char_ndialects: Dict[str, int]) -> pd.DataFrame:
    qual = S["has_mc"].to_numpy(bool) & (S["n_peer_neighbors"].to_numpy() >= 5)
    q_mc = float(np.nanquantile(S.loc[qual, "surp_mc_total"], 0.75))
    q_peer = float(np.nanquantile(S.loc[qual, "surp_peer_total"], 0.50))
    obs = S["reflex"].astype(str).to_numpy()
    mc_ref = (S["mc_pred_onset"].astype(str) + "|" + S["mc_pred_rhyme"].astype(str)
              + "|" + S["mc_pred_tone"].astype(str)).to_numpy()
    not_ambig_simp = ~S["char"].astype(str).isin(AMBIGUOUS_SIMP_TRAD_MERGERS).to_numpy()
    cand = (qual & not_ambig_simp
            & (S["surp_mc_total"].to_numpy(float) >= q_mc)
            & (S["surp_peer_total"].to_numpy(float) <= q_peer)
            & (obs != mc_ref) & (S["n_shared_dialects"].to_numpy(float) >= 3))
    C = S.loc[cand].copy()
    if len(C) == 0:
        return pd.DataFrame(columns=[
            "char", "mc_pos", "n_dialects_sharing_irregular", "shared_irregular_reflex",
            "regular_mc_expected", "mean_mc_surp", "mean_peer_surp",
            "reflex_global_share", "dialects", "example_raw_ipa",
        ])
    C["obs_reflex"] = obs[cand]
    C["canon_reflex"] = [_canonicalize_q2_reflex(r) for r in C["obs_reflex"]]
    C["mc_reflex"] = mc_ref[cand]
    C["char_ndialects"] = C["char"].map(char_ndialects).fillna(1).astype(int)
    # Recompute unified dialect share after merging purely notational o/ɔ variants
    canon_counts = (
        C.groupby(["char", "canon_reflex"], sort=False)["Language_ID"]
        .nunique()
        .to_dict()
    )
    C["canon_n_dialects"] = [
        canon_counts[(ch, cr)] for ch, cr in zip(C["char"], C["canon_reflex"])
    ]
    C["reflex_share"] = C["canon_n_dialects"] / C["char_ndialects"].clip(lower=1)
    C = C[C["reflex_share"] < 0.75]
    rows = []
    for (ch, canon_ref), g in C.groupby(["char", "canon_reflex"], sort=False):
        n_dial = int(g["Language_ID"].nunique())
        if n_dial < 3:
            continue
        expected = g["mc_reflex"].value_counts()
        reg = str(expected.index[0])
        # Canonicalize expected too when comparing whether the reflex genuinely departs from MC
        if _canonicalize_q2_reflex(reg) == canon_ref:
            continue
        modal_raw_ref = str(g["obs_reflex"].value_counts().index[0])
        dialects = sorted(set(g["dialect_name"].astype(str)))
        rows.append({
            "char": ch,
            "mc_pos": str(g["mc_pos"].value_counts().index[0]),
            "n_dialects_sharing_irregular": n_dial,
            "shared_irregular_reflex": canon_ref,
            "modal_broad_reflex": modal_raw_ref,
            "regular_mc_expected": reg,
            "mean_mc_surp": float(g["surp_mc_total"].mean()),
            "mean_peer_surp": float(g["surp_peer_total"].mean()),
            "reflex_global_share": float(n_dial / max(1, int(g["char_ndialects"].iloc[0]))),
            "dialects": ", ".join(dialects[:20]) + (" ..." if len(dialects) > 20 else ""),
            "example_raw_ipa": str(g["raw_ipa"].iloc[0]),
        })
    out = pd.DataFrame(rows)
    out = out.sort_values(
        ["n_dialects_sharing_irregular", "mean_mc_surp", "char"],
        ascending=[False, False, True], kind="stable",
    ).head(TOP_N_SUBSTRATUM).reset_index(drop=True)
    out.insert(0, "rank", np.arange(1, len(out) + 1))
    return out


def holm_adjust(pvals: Sequence[float]) -> List[float]:
    m = len(pvals)
    order = np.argsort(pvals)
    q = np.ones(m, dtype=np.float64)
    running = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * float(pvals[idx]))
        running = max(running, val)
        q[idx] = running
    return q.tolist()


def enrichment_report(S: pd.DataFrame, q_comb_high: float) -> dict:
    qual = S["has_mc"].to_numpy(bool) & (S["n_peer_neighbors"].to_numpy() >= 5)
    high = qual & (S["surp_comb_total"].to_numpy(float) >= q_comb_high)
    feats = {
        "reading_mark_-_=": ((S["reading_mark"].astype(str) == "-") | (S["reading_mark"].astype(str) == "=")).to_numpy(),
        "is_strict_island": S["is_island"].to_numpy(bool),
        "is_she": S["is_she"].to_numpy(bool),
    }
    rows, pvals = [], []
    for name, arr in feats.items():
        a = int((arr & high).sum())
        b = int((~arr & high).sum())
        c = int((arr & qual & ~high).sum())
        d = int((~arr & qual & ~high).sum())
        table = [[a, b], [c, d]]
        odds, p = fisher_exact(table, alternative="two-sided")
        p = max(float(p), 1e-300)
        rate_high = a / max(1, a + b)
        rate_bg = c / max(1, c + d)
        rows.append({
            "feature": name,
            "n_high_with": a, "n_high_without": b,
            "rate_high": rate_high,
            "n_background_with": c, "n_background_without": d,
            "rate_background": rate_bg,
            "odds_ratio": float(odds) if np.isfinite(odds) else None,
            "fisher_p": float(p),
        })
        pvals.append(float(p))
    qs = holm_adjust(pvals)
    for row, qv in zip(rows, qs):
        row["holm_q"] = float(qv)
    return {"high_definition": f"surp_comb_total >= {q_comb_high:.4f} (qualifying readings)",
            "features": rows}


# ---------------------------------------------------------------------------
# 12. Upstream MCPDict QA package
# ---------------------------------------------------------------------------
_MCP_CACHE: Dict[str, List[str]] = {}
_MCP_CHAR_COUNT: Dict[Tuple[str, str], int] = {}


def mcp_lines(filename: str) -> List[str]:
    if filename not in _MCP_CACHE:
        path = MCPDICT_RAW / filename
        if not path.exists():
            _MCP_CACHE[filename] = []
        else:
            _MCP_CACHE[filename] = path.read_text(encoding="utf-8").splitlines()
    return _MCP_CACHE[filename]


def cell_matches(raw_cell: str, ipa: str, mark: str) -> bool:
    rc = raw_cell.replace("`", "").strip()
    parts = [p.strip() for p in rc.split("/")]
    for part in parts:
        if part == ipa:
            return True
        if mark and part == ipa + mark:
            return True
        if part.rstrip("=-@?*+") == ipa:
            return True
        if mark and part.startswith(ipa + mark):
            return True
        if part.startswith(ipa) and len(part) > len(ipa) and part[len(ipa)] in "=-@?*+/":
            return True
    return False


def lookup_line(filename: str, char: str, ipa: str, mark: str) -> Tuple[Optional[int], Optional[str]]:
    exact = None
    fallback = None
    for idx, line in enumerate(mcp_lines(filename), start=1):
        parts = line.split("\t")
        if len(parts) < 2 or parts[0].strip() != char:
            continue
        rc = parts[1].strip()
        if rc == ipa or (mark and rc == ipa + mark):
            return idx, rc
        if fallback is None and cell_matches(rc, ipa, mark):
            fallback = (idx, rc)
    return fallback if fallback else (None, None)


def raw_char_count(filename: str, char: str) -> int:
    key = (filename, char)
    if key not in _MCP_CHAR_COUNT:
        n = 0
        for line in mcp_lines(filename):
            parts = line.split("\t")
            if parts and parts[0].strip() == char:
                n += 1
        _MCP_CHAR_COUNT[key] = n
    return _MCP_CHAR_COUNT[key]


def build_w1_rows() -> List[dict]:
    w = pd.read_csv(W1_PATH, sep="\t", low_memory=False)
    w = w[w["pr_ready"] == True].copy()
    rows = []
    for rec in w.itertuples(index=False):
        filename = str(rec.mcpdict_file)
        line_no = int(rec.mcpdict_line)
        char = str(rec.char)
        raw = str(rec.raw_cell)
        lines = mcp_lines(filename)
        verified = False
        raw_cell = raw
        if 0 < line_no <= len(lines):
            parts = lines[line_no - 1].split("\t")
            if len(parts) >= 2 and parts[0].strip() == char and parts[1].strip() == raw.strip():
                verified = True
                raw_cell = parts[1].strip()
        if not verified:
            ln, rc = lookup_line(filename, char, raw, "")
            if ln is not None:
                line_no, raw_cell, verified = ln, rc, True
        if not verified:
            continue
        rows.append({
            "source": "W1",
            "candidate_id": str(rec.candidate_id),
            "dialect_slug": str(rec.dialect_slug),
            "tsv_file": filename,
            "line_no": line_no,
            "char": char,
            "raw_cell": raw_cell,
            "bug_category": f"{rec.category}/{rec.issue_type}",
            "evidence_summary": str(rec.evidence),
            "suggested_fix": str(rec.suggested_fix),
            "confidence": str(rec.confidence),
            "line_verified": True,
        })
    return rows


def build_e4_rows(S: pd.DataFrame, df: pd.DataFrame) -> List[dict]:
    qual = S["has_mc"].to_numpy(bool) & (S["n_peer_neighbors"].to_numpy() >= 5)
    q_mc = float(np.nanquantile(S.loc[qual, "surp_mc_total"], 0.75))
    q_peer = float(np.nanquantile(S.loc[qual, "surp_peer_total"], 0.75))
    obs_reflex = S["reflex"].astype(str).to_numpy()
    cons_reflex = (S["consensus_onset"].astype(str) + "|" + S["consensus_rhyme"].astype(str)
                   + "|" + S["consensus_tone"].astype(str)).to_numpy()
    cand = (
        (S["tier"].astype(str) == "mcpdict")
        & S["has_mc"].to_numpy(bool)
        & (S["n_peer_neighbors"].to_numpy() >= 6)
        & (S["peer_agreement"].to_numpy(float) >= 0.85)
        & (S["n_consensus"].to_numpy(float) >= 6)
        & (S["surp_mc_total"].to_numpy(float) >= q_mc)
        & (S["surp_peer_total"].to_numpy(float) >= q_peer)
        & (obs_reflex != cons_reflex)
        & S["char_single_reading"].to_numpy(bool)
    )
    C = S.loc[cand].copy()
    if len(C) == 0:
        return []
    # genuine polyphony checks
    mc_npos = df.groupby(["Language_ID", "char"])["mc_pos"].nunique()
    C["_mc_npos"] = [int(mc_npos.get((d, c), 0)) for d, c in zip(C["Language_ID"], C["char"])]
    C = C[C["_mc_npos"] <= 1]
    rows = []
    for rec in C.itertuples(index=False):
        short = str(rec.dialect_slug)
        if short.startswith("mcp:"):
            short = short.split(":", 1)[1]
        if not short:
            continue
        filename = short + ".tsv"
        if not (MCPDICT_RAW / filename).exists():
            continue
        if raw_char_count(filename, str(rec.char)) != 1:
            continue
        mark = str(rec.reading_mark) if str(rec.reading_mark) != "nan" else ""
        ln, rc = lookup_line(filename, str(rec.char), str(rec.raw_ipa), mark)
        if ln is None:
            continue
        mech = mechanism(rec.onset, rec.rhyme, rec.tone,
                         rec.consensus_onset, rec.consensus_rhyme, rec.consensus_tone)
        evidence = (
            f"MC surprisal {rec.surp_mc_total:.2f} bits; peer surprisal "
            f"{rec.surp_peer_total:.2f} bits; {int(rec.n_peer_neighbors)} sister "
            f"dialects attest, with {rec.peer_agreement:.0%} agreeing on "
            f"{rec.consensus_raw_ipa} ({mech})."
        )
        fix = (f"Replace `{rc}` with `{rec.consensus_raw_ipa}` (modal sister-dialect "
               f"reflex); please verify against the published source before applying.")
        conf = "high" if (rec.n_peer_neighbors >= 8
                          and rec.peer_agreement >= 0.90) else "medium"
        rows.append({
            "source": "E4",
            "candidate_id": "",
            "dialect_slug": f"mcp:{short}",
            "tsv_file": filename,
            "line_no": ln,
            "char": str(rec.char),
            "raw_cell": rc,
            "bug_category": f"sound_correspondence/{mech}",
            "evidence_summary": evidence,
            "suggested_fix": fix,
            "confidence": conf,
            "line_verified": True,
            "_surp": float(rec.surp_comb_total),
        })
    # Keep the package actionable: take the highest-confidence candidates
    # within each mechanism (up to 20 each), then fill to 100 if a mechanism
    # is sparse.  Every row still satisfies all strict criteria above.
    groups: Dict[str, List[dict]] = defaultdict(list)
    for r in rows:
        groups[r["bug_category"]].append(r)
    selected: List[dict] = []
    for cat in sorted(groups):
        g = sorted(groups[cat], key=lambda r: (0 if r["confidence"] == "high" else 1,
                                              -r["_surp"], r["tsv_file"], r["line_no"]))
        selected.extend(g[:20])
    if len(selected) < TOP_N_E4_QA:
        chosen = {(r["tsv_file"], r["line_no"]) for r in selected}
        rest = sorted([r for r in rows if (r["tsv_file"], r["line_no"]) not in chosen],
                      key=lambda r: (0 if r["confidence"] == "high" else 1,
                                     -r["_surp"], r["tsv_file"], r["line_no"]))
        selected.extend(rest[:TOP_N_E4_QA - len(selected)])
    selected = selected[:TOP_N_E4_QA]
    selected.sort(key=lambda r: (r["bug_category"],
                                 0 if r["confidence"] == "high" else 1,
                                 -r["_surp"], r["tsv_file"], r["line_no"]))
    for k, r in enumerate(selected, start=1):
        r["candidate_id"] = f"E4-{k:04d}"
        r.pop("_surp", None)
    return selected


def unify_pr_rows(w1: List[dict], e4: List[dict]) -> pd.DataFrame:
    merged: Dict[Tuple[str, int, str, str], dict] = {}
    for r in w1 + e4:
        key = (r["tsv_file"], int(r["line_no"]), r["char"])
        if key in merged:
            prev = merged[key]
            if r["source"] not in prev["source"].split("+"):
                prev["source"] = prev["source"] + "+" + r["source"]
            prev["evidence_summary"] = prev["evidence_summary"] + " | " + r["evidence_summary"]
            if r["raw_cell"] != prev["raw_cell"]:
                prev["evidence_summary"] = (
                    prev["evidence_summary"]
                    + f" [secondary raw-cell variant: {r['raw_cell']}]"
                )
            if r["confidence"] == "high":
                prev["confidence"] = "high"
        else:
            merged[key] = dict(r)
    out = pd.DataFrame(list(merged.values()))
    if len(out):
        out = out.sort_values(["bug_category", "tsv_file", "line_no"], kind="stable").reset_index(drop=True)
    return out


def build_pr_markdown(pr: pd.DataFrame, stats: dict) -> str:
    lines = []
    lines.append("# Upstream `osfans/MCPDict` QA Package")
    lines.append("")
    lines.append("**Scope.** Line-verified candidate fixes for the Hakka varieties in "
                 "`web/mcpdict/data/`. Every row below was re-checked against the raw "
                 "TSV cell (file, 1-based line number, character, and full raw cell). "
                 "These are proposed corrections for maintainer review, not silent edits.")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append(f"- W1 PR-ready syntax/codepoint candidates: **{stats.get('w1_n', 0)}**")
    lines.append(f"- E4 sound-correspondence candidates: **{stats.get('e4_n', 0)}**")
    lines.append(f"- Unified, deduplicated, line-verified rows: **{stats.get('unified_n', 0)}**")
    lines.append(f"- Files touched: **{stats.get('n_files', 0)}**")
    lines.append("")
    lines.append("## Verification method")
    lines.append("")
    lines.append("1. Every candidate stores the exact 1-based line in the raw `data/<variety>.tsv`.")
    lines.append("2. The raw cell is re-read and compared to the CLDF reading (including "
                 "reading marks and slash-separated variants).")
    lines.append("3. E4 sound candidates additionally require a single reading in the "
                 "source variety, a single raw line for the character, a single Guangyun "
                 "alignment, at least six sister dialects, and at least 85% sister-dialect "
                 "agreement on the proposed reflex.")
    lines.append("4. To keep the package actionable, E4 candidates are stratified across "
                 "the five error mechanisms (up to 20 each), ranked by confidence and "
                 "surprisal within mechanism; every row still meets all strict criteria.")
    lines.append("")
    lines.append("## Bug classes")
    lines.append("")
    cat = pr.groupby("bug_category", sort=False).size().reset_index(name="n")
    lines.append("| Bug class | Candidates |")
    lines.append("|---|---:|")
    for rec in cat.itertuples(index=False):
        lines.append(f"| `{rec.bug_category}` | {rec.n} |")
    lines.append("")
    lines.append("## Candidate fixes")
    lines.append("")
    for category, g in pr.groupby("bug_category", sort=False):
        lines.append(f"### `{category}`")
        lines.append("")
        lines.append(f"{len(g)} candidate(s) across {g['tsv_file'].nunique()} file(s).")
        lines.append("")
        lines.append("| File | Line | Char | Raw cell | Evidence | Suggested fix | Confidence |")
        lines.append("|---|---:|---|---|---|---|---|")
        for rec in g.head(40).itertuples(index=False):
            ev = str(rec.evidence_summary).replace("|", "\\|")
            fix = str(rec.suggested_fix).replace("|", "\\|")
            raw = str(rec.raw_cell).replace("|", "\\|")
            lines.append(f"| `{rec.tsv_file}` | {rec.line_no} | {rec.char} | `{raw}` | {ev} | {fix} | {rec.confidence} |")
        if len(g) > 40:
            lines.append(f"| ... | | | | {len(g) - 40} more rows in the TSV | | |")
        lines.append("")
    lines.append("## Per-file index")
    lines.append("")
    lines.append("| File | Candidates | Bug classes |")
    lines.append("|---|---:|---|")
    for filename, g in pr.groupby("tsv_file", sort=False):
        cats = ", ".join(sorted(g["bug_category"].unique()))
        lines.append(f"| `{filename}` | {len(g)} | {cats} |")
    lines.append("")
    lines.append("## Suggested workflow")
    lines.append("")
    lines.append("1. Apply mechanical fixes (`ipa_corruption`, `nonstandard_modifier`, "
                 "`variant_notation`) first; they are low-risk and independently checkable.")
    lines.append("2. Review `sound_correspondence` rows against the cited source and a "
                 "second sister variety before changing a reading.")
    lines.append("3. For polyphonic characters, keep all readings and add the corrected "
                 "form as an additional reading rather than overwriting.")
    lines.append("")
    lines.append("## Reproducibility")
    lines.append("")
    lines.append("Generated by E4 `run_e4_surprisal.py` (seed 42). All output rows satisfy "
                 "`line_verified == True`; see `mcpdict_qa_verified_pr.tsv` for the "
                 "machine-readable table.")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 13. Publication figures
# ---------------------------------------------------------------------------
def _short(text: str, n: int = 28) -> str:
    text = str(text)
    return text if len(text) <= n else text[:n - 1] + "…"


def plot_fig8(S: pd.DataFrame, quad: dict, top500: pd.DataFrame,
              substratum: pd.DataFrame, out_dir: Path):
    qual = S["has_mc"].to_numpy(bool) & (S["n_peer_neighbors"].to_numpy() >= 5)
    x = S.loc[qual, "surp_mc_total"].to_numpy(float)
    y = S.loc[qual, "surp_peer_total"].to_numpy(float)
    fig, ax = plt.subplots(figsize=(8.2, 6.4))
    hb = ax.hexbin(x, y, gridsize=65, mincnt=1, bins="log", cmap="Blues", linewidths=0.0)
    cb = fig.colorbar(hb, ax=ax, pad=0.01, fraction=0.045)
    cb.set_label("Readings per bin (log scale)", fontsize=9)

    colors = {
        "Q1_DATA_BUG_CANDIDATE": "#d62728",
        "Q2_SUBSTRATUM_OR_PANHAKKA_IRREGULAR": "#2ca02c",
        "Q3_LOCAL_WENBAI_OR_CONTACT": "#ff7f0e",
    }
    labels = {
        "Q1_DATA_BUG_CANDIDATE": "Q1: data-bug candidate",
        "Q2_SUBSTRATUM_OR_PANHAKKA_IRREGULAR": "Q2: Pan-Hakka substratum / irregular",
        "Q3_LOCAL_WENBAI_OR_CONTACT": "Q3: local wenbai / contact / unresolved",
    }
    for qname in ("Q3_LOCAL_WENBAI_OR_CONTACT",
                  "Q2_SUBSTRATUM_OR_PANHAKKA_IRREGULAR",
                  "Q1_DATA_BUG_CANDIDATE"):
        col = colors[qname]
        sub = S[S["quadrant"] == qname]
        if len(sub) > 30000:
            sub = sub.sample(30000, random_state=SEED)
        if len(sub):
            if qname == "Q1_DATA_BUG_CANDIDATE":
                ax.scatter(sub["surp_mc_total"], sub["surp_peer_total"],
                           s=15, c=col, alpha=0.60, linewidths=0,
                           label=labels[qname], rasterized=True, zorder=5)
            else:
                ax.scatter(sub["surp_mc_total"], sub["surp_peer_total"],
                           s=7, c=col, alpha=0.25, linewidths=0,
                           label=labels[qname], rasterized=True)

    q = quad["thresholds"]
    ax.axvline(q["mc_high"], color="#555555", ls="--", lw=0.9)
    ax.axhline(q["peer_high"], color="#555555", ls="--", lw=0.9)
    ax.axhline(q["peer_low"], color="#999999", ls=":", lw=0.8)
    ax.set_xlabel("Middle Chinese surprisal (bits)", fontsize=11)
    ax.set_ylabel("Peer-dialect surprisal (bits)", fontsize=11)
    ax.set_title("2-D surprisal taxonomy of 229 Hakka varieties", fontsize=12)
    ax.set_xlim(0, min(np.nanpercentile(x, 99.7), 24))
    ax.set_ylim(0, min(np.nanpercentile(y, 99.7), 20))
    ax.grid(alpha=0.18, lw=0.4)
    ax.legend(loc="upper right", fontsize=8.2, frameon=True, framealpha=0.95)

    # Annotations with unambiguous real examples (avoid polyphonic core items like 女紅 koŋ1).
    ann = []
    q1 = S[(S["quadrant"] == "Q1_DATA_BUG_CANDIDATE")
           & (S["tier"] == "mcpdict")
           & (S["seq"] == 0)
           & (S["peer_agreement"] >= 0.90)
           & (S["surp_mc_total"] < 15) & (S["surp_peer_total"] < 12)]
    if len(q1):
        asp = q1[q1["taxonomy_subtype"].astype(str).str.contains("aspiration", na=False)]
        cand = asp if len(asp) else q1
        r = cand.sort_values("surp_comb_total", ascending=False).iloc[0]
        ann.append((r["surp_mc_total"], r["surp_peer_total"],
                    f"Q1 {r['char']} / {r['dialect_name']}: {_short(r['raw_ipa'], 12)}\n"
                    f"sisters: {_short(r['consensus_raw_ipa'], 12)}", "#d62728"))
    if len(substratum):
        r = substratum.iloc[0]
        # approximate position from mean surprisals
        ann.append((r["mean_mc_surp"], r["mean_peer_surp"],
                    f"Q2 {r['char']}: {_short(r['shared_irregular_reflex'], 18)}\n"
                    f"{int(r['n_dialects_sharing_irregular'])} varieties", "#2ca02c"))
    q3 = S[(S["quadrant"] == "Q3_LOCAL_WENBAI_OR_CONTACT")
           & (S["surp_mc_total"] < 12) & (S["surp_peer_total"] < 10)
           & ((S["reading_mark"].astype(str) == "-") | (S["reading_mark"].astype(str) == "=")
              | (S["is_island"] == 1) | (S["is_she"] == 1))]
    if len(q3):
        r = q3.sort_values("surp_comb_total", ascending=False).iloc[0]
        ann.append((r["surp_mc_total"], r["surp_peer_total"],
                    f"Q3 {r['char']} / {r['dialect_name']}: "
                    f"{str(r['taxonomy_subtype']).replace('_', ' ')}", "#ff7f0e"))
    for xx, yy, text, col in ann:
        ax.annotate(text, xy=(xx, yy), xytext=(12, 12), textcoords="offset points",
                    fontsize=7.6, color=col,
                    bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=col, alpha=0.9, lw=0.8),
                    arrowprops=dict(arrowstyle="-", color=col, lw=0.8))
    fig.tight_layout()
    fig.savefig(out_dir / "fig8_surprisal_2d_taxonomy.pdf", dpi=300, bbox_inches="tight")
    fig.savefig(out_dir / "fig8_surprisal_2d_taxonomy.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def _roc_pr_arrays(labels: np.ndarray, scores: np.ndarray):
    from sklearn.metrics import precision_recall_curve, roc_curve
    fpr, tpr, _ = roc_curve(labels, scores)
    prec, rec, _ = precision_recall_curve(labels, scores)
    return (fpr, tpr), (rec, prec)


def plot_fig9(inj: pd.DataFrame, calibration: dict, out_dir: Path):
    classes = ["aspiration", "tone", "row_shift", "coda"]
    class_labels = {
        "aspiration": "(a) aspiration swap",
        "tone": "(b) wrong tone digit",
        "row_shift": "(c) row shift / wrong reading",
        "coda": "(d) coda swap",
    }
    model_colors = {"mc": "#1f77b4", "peer": "#2ca02c", "comb": "#d62728"}
    model_labels = {"mc": "MC only", "peer": "Peer only", "comb": "Combined 2-D"}

    fig = plt.figure(figsize=(13.8, 10.2))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.0], hspace=0.34, wspace=0.48)
    ax_roc = fig.add_subplot(gs[0, 0])
    ax_pr = fig.add_subplot(gs[0, 1])
    ax_tier = fig.add_subplot(gs[1, 0])
    ax_heat = fig.add_subplot(gs[1, 1])

    # ROC / PR: overall thick lines, per-perturbation thin dashed lines.
    for model in ("mc", "peer", "comb"):
        sub = inj[inj["model"] == model]
        labels = np.r_[np.zeros(len(sub)), np.ones(len(sub))]
        scores = np.r_[sub["clean"].to_numpy(float), sub["score"].to_numpy(float)]
        (fpr, tpr), (rec, prec) = _roc_pr_arrays(labels, scores)
        ax_roc.plot(fpr, tpr, color=model_colors[model], lw=2.2,
                    label=f"{model_labels[model]} (all)")
        ax_pr.plot(rec, prec, color=model_colors[model], lw=2.2,
                   label=f"{model_labels[model]} (all)")
        for cls in classes:
            s2 = sub[sub["perturbation"] == cls]
            if not len(s2):
                continue
            lab = np.r_[np.zeros(len(s2)), np.ones(len(s2))]
            sc = np.r_[s2["clean"].to_numpy(float), s2["score"].to_numpy(float)]
            (fpr2, tpr2), (rec2, prec2) = _roc_pr_arrays(lab, sc)
            ax_roc.plot(fpr2, tpr2, color=model_colors[model], lw=0.65, ls=":", alpha=0.55)
            ax_pr.plot(rec2, prec2, color=model_colors[model], lw=0.65, ls=":", alpha=0.55)
    ax_roc.plot([0, 1], [0, 1], color="#888888", lw=0.8, ls="--")
    ax_roc.set_xlabel("False positive rate", fontsize=10)
    ax_roc.set_ylabel("True positive rate", fontsize=10)
    ax_roc.set_title("(A) ROC — synthetic transcription-error detection", fontsize=11)
    ax_roc.legend(loc="lower right", fontsize=8.0)
    ax_roc.grid(alpha=0.2, lw=0.4)
    ax_pr.set_xlabel("Recall", fontsize=10)
    ax_pr.set_ylabel("Precision", fontsize=10)
    ax_pr.set_title("(B) Precision–recall — same benchmark", fontsize=11)
    ax_pr.legend(loc="lower left", fontsize=8.0)
    ax_pr.grid(alpha=0.2, lw=0.4)

    # Per-tier full-syllable top-1 (strict common intersection for contemporary tiers;
    # MC-only own coverage for historical slices which have no contemporary peers).
    tier_order = ["core", "standard", "taiwan", "mcpdict_heartland",
                  "mcpdict_she", "mcpdict_island", "mcpdict_historical"]
    tier_labels = ["core", "standard", "Taiwan", "MCP heartland",
                   "MCP She", "MCP island", "MCP historical"]
    models = ["mc", "peer", "comb"]
    width = 0.26
    xs = np.arange(len(tier_order))
    for k, model in enumerate(models):
        vals = []
        n_tiers = []
        for tier in tier_order:
            src = (
                calibration["own_coverage"]["by_tier"][model]
                if (tier == "mcpdict_historical" and model == "mc")
                else calibration["by_tier"][model]
            )
            rec = src.get(tier, {})
            n_t = rec.get("n", 0)
            n_tiers.append(n_t)
            val = rec.get("full_syllable", {}).get("top1", 0.0) if n_t else 0.0
            vals.append(val)
        bars = ax_tier.bar(xs + (k - 1) * width, vals, width=width,
                           color=model_colors[model], label=model_labels[model], alpha=0.9)
        for b, v, n_tier in zip(bars, vals, n_tiers):
            if n_tier == 0:
                b.set_hatch("///")
                b.set_alpha(0.25)
                ax_tier.text(b.get_x() + b.get_width() / 2, 0.02, "n/a",
                             ha="center", va="bottom", fontsize=6.5, rotation=90)
    ax_tier.set_xticks(xs)
    ax_tier.set_xticklabels(tier_labels, rotation=22, ha="right", fontsize=8.2)
    ax_tier.set_ylabel("Full-syllable top-1 accuracy", fontsize=10)
    ax_tier.set_ylim(0, 1.0)
    ax_tier.set_title("(C) LOCO accuracy by tier", fontsize=11)
    ax_tier.legend(fontsize=8, loc="upper right")
    ax_tier.grid(axis="y", alpha=0.2, lw=0.4)

    # AUROC heatmap.
    mat = np.zeros((len(classes), len(models)))
    for a, cls in enumerate(classes):
        for b, model in enumerate(models):
            s = inj[(inj["model"] == model) & (inj["perturbation"] == cls)]
            if len(s):
                lab = np.r_[np.zeros(len(s)), np.ones(len(s))]
                sc = np.r_[s["clean"].to_numpy(float), s["score"].to_numpy(float)]
                mat[a, b] = roc_auc_score(lab, sc)
    im = ax_heat.imshow(mat, cmap="YlOrRd", vmin=0.5, vmax=1.0, aspect="auto")
    ax_heat.set_xticks(range(len(models)))
    ax_heat.set_xticklabels([model_labels[m] for m in models], fontsize=8.5)
    ax_heat.set_yticks(range(len(classes)))
    ax_heat.set_yticklabels([class_labels[c] for c in classes], fontsize=8.5)
    for a in range(len(classes)):
        for b in range(len(models)):
            ax_heat.text(b, a, f"{mat[a, b]:.3f}", ha="center", va="center",
                         fontsize=8.5, color="black")
    ax_heat.set_title("(D) AUROC by perturbation and model", fontsize=11)
    fig.colorbar(im, ax=ax_heat, fraction=0.046, pad=0.03).set_label("AUROC", fontsize=9)

    fig.suptitle("Synthetic error-injection validation of the 2-D surprisal model", fontsize=13, y=0.98)
    fig.text(0.5, 0.005, "Thin dotted lines: per perturbation class; thick lines: pooled over all four classes.",
             ha="center", fontsize=8.2, color="#444444")
    fig.savefig(out_dir / "fig9_error_detection_roc.pdf", dpi=300, bbox_inches="tight")
    fig.savefig(out_dir / "fig9_error_detection_roc.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 14. Strict-LOCO leakage audit (independent refit)
# ---------------------------------------------------------------------------
def _mc_prob_excluding(m: dict, df: pd.DataFrame, r: int, ch: str, slot: str,
                       t: int, alpha: float = MC_ALPHA, kappa: float = MC_KAPPA) -> float:
    sub = df.iloc[m["rows"]]
    tgt = m[slot]["l"]
    V = m[slot]["V"]
    keep = (m["char"] != ch) & m["has_mc"]
    counts0 = np.bincount(tgt[keep], minlength=V).astype(np.float64)
    p = (counts0[t] + alpha) / (counts0.sum() + alpha * V)
    tab = m["mc_tables"][slot]
    for li in sorted(tab["levels"]):
        L = tab["levels"][li]
        code = int(L["codes"][r])
        if code < 0:
            continue
        sel = (L["codes"] == code) & keep
        cnt = np.bincount(tgt[sel], minlength=V).astype(np.float64)
        n = cnt.sum()
        if n > 0:
            p = (cnt[t] + kappa * p) / (n + kappa)
    return float(p)


def _peer_prob_excluding(m: dict, i: int, models: List[dict], neighbors,
                         ch: str, slot: str, t: int,
                         alpha: float = PEER_ALPHA) -> Optional[float]:
    V = m[slot]["V"]
    num = 0.0
    den = 0.0
    natt = 0
    par = int(m["parity"][m["char_rows"][ch][0]])
    for j, w in neighbors[par]:
            Pj = models[j]["char_targets"][slot].get(ch)
            if Pj is None or len(Pj) == 0:
                continue
            natt += 1
            nP = len(Pj)
            B = models[j]
            M = np.zeros((B[slot]["V"], V), dtype=np.float64)
            for c in sorted(set(m["char_rows"]).intersection(B["char_rows"])):
                if c == ch:
                    continue
                T = m["char_targets"][slot][c]
                P = B["char_targets"][slot][c]
                nT, nPP = len(T), len(P)
                ww = 1.0 / (nT * nPP)
                if nT == 1 and nPP == 1:
                    M[P[0], T[0]] += ww
                else:
                    np.add.at(M, (np.repeat(P, nT), np.tile(T, nPP)), ww)
            for p in Pj:
                num += w * (1.0 / nP) * M[int(p), t]
                den += w * (1.0 / nP) * M[int(p)].sum()
    if natt < 3 or den <= 0:
        return None
    return float((num + alpha) / (den + alpha * V))


def run_leakage_audit(models: List[dict], df: pd.DataFrame,
                      tables: Dict[Tuple[int, int], dict], neighbors,
                      n_checks: int = 10, seed: int = SEED) -> dict:
    rng = np.random.default_rng(seed)
    eligible = []
    for i, m in enumerate(models):
        ok = np.where(m["has_mc"] & (m["nneigh"] >= 3))[0]
        if len(ok):
            eligible.append((i, ok))
    checks = []
    mc_diffs, peer_diffs = [], []
    for _ in range(n_checks):
        i, ok = eligible[int(rng.integers(0, len(eligible)))]
        m = models[i]
        r = int(ok[int(rng.integers(0, len(ok)))])
        ch = str(m["char"][r])
        slot = str(rng.choice(SLOTS))
        t = int(m[slot]["l"][r])
        mc_tables = build_mc_tables(m, df)
        mp = mc_predict(m, mc_tables)
        pp = peer_predict(m, i, models, tables, neighbors[i])
        ref_mc = _mc_prob_excluding(m, df, r, ch, slot, t)
        got_mc = float(mp["P"][slot][r, t])
        mc_diffs.append(abs(got_mc - ref_mc))
        entry = {
            "dialect": m["id"], "char": ch, "slot": slot,
            "mc_model": got_mc, "mc_refit": ref_mc,
            "mc_abs_diff": abs(got_mc - ref_mc),
        }
        ref_peer = _peer_prob_excluding(m, i, models, neighbors[i], ch, slot, t)
        if ref_peer is not None:
            got_peer = float(pp["P"][slot][r, t])
            peer_diffs.append(abs(got_peer - ref_peer))
            entry["peer_model"] = got_peer
            entry["peer_refit"] = ref_peer
            entry["peer_abs_diff"] = abs(got_peer - ref_peer)
        checks.append(entry)
    max_diff = max(mc_diffs + peer_diffs) if (mc_diffs or peer_diffs) else 0.0
    return {
        "n_checks": len(checks),
        "max_abs_diff": float(max_diff),
        "tolerance": 1e-8,
        "passed": bool(max_diff < 1e-8),
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# 15. Synthetic-injection metrics
# ---------------------------------------------------------------------------
def detection_metrics(inj: pd.DataFrame) -> dict:
    def one(sub: pd.DataFrame) -> dict:
        labels = np.r_[np.zeros(len(sub)), np.ones(len(sub))]
        scores = np.r_[sub["clean"].to_numpy(float), sub["score"].to_numpy(float)]
        order = np.argsort(-scores, kind="stable")
        lab_sorted = labels[order]
        n_pos = int(labels.sum())
        return {
            "n_clean": int(len(sub)),
            "n_corrupted": int(n_pos),
            "auroc": float(roc_auc_score(labels, scores)),
            "auprc": float(average_precision_score(labels, scores)),
            "precision_at_100": float(lab_sorted[:100].mean()),
            "recall_at_500": float(lab_sorted[:500].sum() / max(1, n_pos)),
        }
    out = {"by_model": {}, "by_perturbation": {}}
    for model in ("mc", "peer", "comb"):
        sub = inj[inj["model"] == model]
        out["by_model"][model] = one(sub)
        out["by_perturbation"][model] = {}
        for cls in ("aspiration", "tone", "row_shift", "coda"):
            s2 = sub[sub["perturbation"] == cls]
            if len(s2):
                out["by_perturbation"][model][cls] = one(s2)
    return out


# ---------------------------------------------------------------------------
# 16. Results table / summary writers
# ---------------------------------------------------------------------------
def write_scores_tsv(S: pd.DataFrame, out_dir: Path):
    cols = [
        "Language_ID", "dialect_slug", "dialect_name", "tier", "tier_label",
        "is_she", "is_island", "is_historical", "char", "seq", "raw_ipa",
        "onset", "rhyme", "tone", "reading_mark", "mc_pos",
        "mc_initial", "mc_division", "mc_she", "mc_tone", "mc_voicing", "has_mc",
        "n_peer_neighbors", "peer_agreement", "n_consensus", "n_shared_dialects",
        "consensus_onset", "consensus_rhyme", "consensus_tone", "consensus_raw_ipa",
        "mc_pred_onset", "mc_pred_rhyme", "mc_pred_tone",
        "peer_pred_onset", "peer_pred_rhyme", "peer_pred_tone",
        "comb_pred_onset", "comb_pred_rhyme", "comb_pred_tone",
        "surp_mc_onset", "surp_mc_rhyme", "surp_mc_tone", "surp_mc_total",
        "surp_peer_onset", "surp_peer_rhyme", "surp_peer_tone", "surp_peer_total",
        "surp_comb_onset", "surp_comb_rhyme", "surp_comb_tone", "surp_comb_total",
        "top1_mc_onset", "top1_mc_rhyme", "top1_mc_tone",
        "top1_peer_onset", "top1_peer_rhyme", "top1_peer_tone",
        "top1_comb_onset", "top1_comb_rhyme", "top1_comb_tone",
        "top3_mc_onset", "top3_mc_rhyme", "top3_mc_tone", "top3joint_mc",
        "top3_peer_onset", "top3_peer_rhyme", "top3_peer_tone", "top3joint_peer",
        "top3_comb_onset", "top3_comb_rhyme", "top3_comb_tone", "top3joint_comb",
        "quadrant", "taxonomy_subtype",
    ]
    cols = [c for c in cols if c in S.columns]
    path = out_dir / "surprisal_scores_229.tsv.gz"
    with open(path, "wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
            S[cols].to_csv(gz, sep="\t", index=False, float_format="%.4f")


def write_top500(S: pd.DataFrame, top500: pd.DataFrame, out_dir: Path):
    T = top500.copy()
    T["tsv_file"] = ""
    T["line_no"] = np.nan
    T["raw_cell"] = ""
    T["line_verified"] = False
    for idx, rec in T.iterrows():
        if str(rec["tier"]) != "mcpdict":
            continue
        short = str(rec["dialect_slug"])
        if short.startswith("mcp:"):
            short = short.split(":", 1)[1]
        filename = short + ".tsv"
        if not (MCPDICT_RAW / filename).exists():
            continue
        ln, rc = lookup_line(filename, str(rec["char"]), str(rec["raw_ipa"]),
                             str(rec["reading_mark"]) if str(rec["reading_mark"]) != "nan" else "")
        if ln is not None:
            T.at[idx, "tsv_file"] = filename
            T.at[idx, "line_no"] = int(ln)
            T.at[idx, "raw_cell"] = rc
            T.at[idx, "line_verified"] = True
    cols = [
        "rank", "Language_ID", "dialect_slug", "dialect_name", "tier_label",
        "char", "raw_ipa", "onset", "rhyme", "tone", "reading_mark", "mc_pos",
        "surp_mc_total", "surp_peer_total", "surp_comb_total",
        "n_peer_neighbors", "peer_agreement", "n_consensus", "n_shared_dialects",
        "consensus_syllable", "consensus_raw_ipa", "observed_syllable",
        "mc_expected_syllable", "quadrant", "taxonomy_subtype", "error_mechanism", "evidence",
        "tsv_file", "line_no", "raw_cell", "line_verified",
    ]
    cols = [c for c in cols if c in T.columns]
    T[cols].to_csv(out_dir / "top500_surprisal_audit.tsv", sep="\t", index=False)


def write_summary(results: dict, out_dir: Path):
    meta = results["meta"]
    cal = results["loco_calibration"]["overall"]
    inj = results["synthetic_error_injection"]
    tax = results["taxonomy"]
    qa = results["mcpdict_qa"]
    sub = results["substratum"]
    L = []
    L.append("# E4 — Cross-229-Dialect Factorized Sound-Correspondence Surprisal")
    L.append("")
    L.append("**RQ5 / WP4 scientific summary.** Generated by `run_e4_surprisal.py` "
             f"(seed {meta['seed']}).")
    L.append("")
    L.append("## Data and model")
    L.append("")
    L.append(f"- **{meta['n_dialects']}** contemporary base dialects, "
             f"**{meta['n_readings']:,}** qualifying readings, "
             f"**{meta['n_chars']:,}** characters.")
    L.append("- Excluded: `meixian-1995` / `meixian-2020`, all `tongyong` rows, "
             "simplified-only aliases (`Form_Script == '簡'`), empty dirty rows, "
             "multisyllable entries, `□`, and readings without a tone class.")
    L.append("- Slots: `onset`, `rhyme = medial + nucleus + coda`, `tone_class`; "
             "raw IPA is retained for audit.")
    L.append(f"- Component A: hierarchical Middle-Chinese predictor "
             f"(α={meta['mc_alpha']}, κ={meta['mc_kappa']}).")
    L.append(f"- Component B: k={meta['n_neighbors']} phonological-areal neighbours "
             "(0.45 phoneme-distribution cosine + 0.55 inventory Jaccard, blended with "
             "0.35 geographic and 0.20 subgroup similarity), exact pairwise LOCO tables "
             f"(α={meta['peer_alpha']}), mixture pooling.")
    L.append(f"- Combined model: {meta['combo_w_mc']:.2f}·MC + "
             f"{1 - meta['combo_w_mc']:.2f}·Peer (fixed a priori at a peer-dominant "
             "weight because the kNN predictor is sharper; the weight is not tuned "
             "on the evaluation rows).")
    L.append("")
    L.append("## LOCO calibration — fair common intersection (all 3 models on identical rows)")
    L.append("")
    L.append("| Model | Common n | Onset top-1 | Rhyme top-1 | Tone top-1 | "
             "Syllable top-1 | Syllable top-3 (slot) | Syllable top-3 (joint) | Bits / syllable |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for model, label in (("mc", "MC only"), ("peer", "Peer only"), ("comb", "Combined")):
        r = cal[model]
        L.append(f"| {label} | {r['n']:,} | {r['slots']['onset']['top1']:.3f} | "
                 f"{r['slots']['rhyme']['top1']:.3f} | {r['slots']['tone']['top1']:.3f} | "
                 f"{r['full_syllable']['top1']:.3f} | {r['full_syllable']['top3']:.3f} | "
                 f"{r['full_syllable'].get('top3_joint', float('nan')):.3f} | "
                 f"{r['full_syllable']['bits']:.2f} |")
    L.append("")
    pt = results["loco_calibration"]["paired_tests"]
    c_vs_p = pt["comb_vs_peer"]
    c_vs_m = pt["comb_vs_mc"]
    wcv = results["loco_calibration"]["weight_cv_sensitivity"]
    L.append(
        f"Paired tests on the identical {c_vs_p['n_rows']:,} common rows ({c_vs_p['n_dialects']} contemporary dialects): "
        f"Combined vs. Peer ΔTop-1 = {c_vs_p['delta_top1']:+.4f} "
        f"(McNemar {c_vs_p['mcnemar_a_only']:,} vs. {c_vs_p['mcnemar_b_only']:,}, p = {c_vs_p['mcnemar_p']:.2e}; "
        f"dialect Wilcoxon bits p = {c_vs_p['dialect_wilcoxon_bits_p']:.2e}, wins in {c_vs_p['dialect_win_rate_bits']:.1%} of dialects); "
        f"Combined vs. MC ΔTop-1 = {c_vs_m['delta_top1']:+.4f} (dialect Wilcoxon bits p = {c_vs_m['dialect_wilcoxon_bits_p']:.2e}). "
        f"2-fold character-parity CV selects optimal w_MC = {wcv['cv_best_w_on_parity0']:.2f}/{wcv['cv_best_w_on_parity1']:.2f} "
        f"(OOS mean {wcv['cv_oos_bits_mean']:.3f} bits vs. fixed w_MC = {wcv['fixed_w_mc']:.2f} at {wcv['fixed_bits_all']:.3f} bits)."
    )
    L.append("")
    own_cal = results["loco_calibration"]["own_coverage"]["overall"]
    L.append(
        f"Full per-model eligible coverage (secondary): MC-only n={own_cal['mc']['n']:,} "
        f"(Top-1 {own_cal['mc']['full_syllable']['top1']:.3f}, {own_cal['mc']['full_syllable']['bits']:.2f} bits); "
        f"Peer-only n={own_cal['peer']['n']:,} "
        f"(Top-1 {own_cal['peer']['full_syllable']['top1']:.3f}, {own_cal['peer']['full_syllable']['bits']:.2f} bits)."
    )
    L.append("")
    L.append("## Synthetic error-injection validation")
    L.append("")
    L.append("2,000 clean readings (500 per perturbation class) were corrupted with "
             "realistic transcription/OCR errors; clean and corrupted forms were scored "
             "under the same LOCO model.")
    L.append("")
    L.append("| Model | AUROC | AUPRC | Precision@100 | Recall@500 |")
    L.append("|---|---:|---:|---:|---:|")
    for model, label in (("mc", "MC only"), ("peer", "Peer only"), ("comb", "Combined 2-D")):
        r = inj["by_model"][model]
        L.append(f"| {label} | {r['auroc']:.3f} | {r['auprc']:.3f} | "
                 f"{r['precision_at_100']:.3f} | {r['recall_at_500']:.3f} |")
    L.append("")
    L.append("| Perturbation | MC AUROC | Peer AUROC | Combined AUROC |")
    L.append("|---|---:|---:|---:|")
    for cls, label in (("aspiration", "aspiration swap"), ("tone", "wrong tone digit"),
                       ("row_shift", "row shift / wrong reading"), ("coda", "coda swap")):
        vals = []
        for model in ("mc", "peer", "comb"):
            vals.append(inj["by_perturbation"][model].get(cls, {}).get("auroc", float("nan")))
        L.append(f"| {label} | {vals[0]:.3f} | {vals[1]:.3f} | {vals[2]:.3f} |")
    L.append("")
    L.append("## 2-D taxonomy")
    L.append("")
    c = tax["counts"]
    L.append(f"- Q1 data-bug candidates: **{c['Q1_DATA_BUG_CANDIDATE']:,}** "
             "(isolated reflex, ≥8/10 sister dialects agree, ≥80% among attested)")
    L.append(f"- Q2 Pan-Hakka substratum / irregular: **{c['Q2_SUBSTRATUM_OR_PANHAKKA_IRREGULAR']:,}**")
    L.append(f"- Q3 local wenbai / contact (incl. unresolved high-high): "
             f"**{c['Q3_LOCAL_WENBAI_OR_CONTACT']:,}**")
    L.append("")
    enr = results["enrichment"]["features"]
    L.append("Enrichment among high-combined-surprisal readings:")
    L.append("")
    L.append("| Feature | Rate high | Rate background | Odds ratio | Fisher p | Holm q |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for f in enr:
        L.append(f"| `{f['feature']}` | {f['rate_high']:.3f} | {f['rate_background']:.3f} | "
                 f"{f['odds_ratio'] if f['odds_ratio'] is not None else float('nan'):.2f} | "
                 f"{f['fisher_p']:.3g} | {f['holm_q']:.3g} |")
    L.append("")
    L.append("## Pan-Hakka substratum lexicon")
    L.append("")
    L.append(f"- **{sub['n_candidates']}** character × reflex groups pass the strict "
             "High-MC / Low-Peer / shared-across-≥3-varieties filter; the top 150 are "
             "released in `substratum_candidates.tsv`.")
    if sub.get("top_examples"):
        L.append("")
        L.append("| Char | Reflex | Varieties | MC bits | Peer bits |")
        L.append("|---|---|---:|---:|---:|")
        for ex in sub["top_examples"][:8]:
            L.append(f"| {ex['char']} | `{ex['reflex']}` | {ex['n_dialects']} | "
                     f"{ex['mean_mc_surp']:.2f} | {ex['mean_peer_surp']:.2f} |")
    L.append("")
    L.append("## Upstream MCPDict QA")
    L.append("")
    L.append(f"- W1 PR-ready syntax/codepoint rows: **{qa['w1_n']}**")
    L.append(f"- E4 sound-correspondence rows: **{qa['e4_n']}**")
    L.append(f"- Unified, deduplicated, 100% line-verified rows: **{qa['unified_n']}** "
             f"across **{qa['n_files']}** files.")
    L.append("")
    L.append("Every row in `mcpdict_qa_verified_pr.tsv` has `line_verified == True` and "
             "the exact raw cell is reproduced. The companion Markdown report is "
             "`mcpdict_qa_pr_package.md`.")
    L.append("")
    L.append("## Reproducibility and limitations")
    L.append("")
    L.append("- Deterministic outputs; fixed seed 42; no timestamps in machine-readable results.")
    L.append("- Strict LOCO: the query character is removed from every conditional table, "
             "from the type inventory, and from its own neighbour graph (parity split).")
    L.append("- Peer scoring requires ≥3 attested neighbours; historical slices "
             "(1860–1926) have no contemporary peer set and are therefore MC-only.")
    L.append("- MCPDict QA sound candidates are deliberately conservative: single-reading "
             "characters, single raw line, single Guangyun alignment, ≥6 sister dialects, "
             "≥85% agreement, and exact line verification.")
    L.append("")
    (out_dir / "SUMMARY.md").write_text("\n".join(L), encoding="utf-8")


# ---------------------------------------------------------------------------
# 17. Main
# ---------------------------------------------------------------------------
def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="E4 factorized sound-correspondence surprisal pipeline")
    parser.add_argument("--out-dir", type=str, default=str(DEFAULT_OUT))
    parser.add_argument("--quick", action="store_true", help="small smoke-test run")
    parser.add_argument("--no-figures", action="store_true")
    args = parser.parse_args(argv)

    t_start = time.time()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    n_per_class = 50 if args.quick else N_INJECT_PER_CLASS
    n_dialects = 30 if args.quick else None

    # reset caches (important for repeated in-process runs / determinism test)
    _MCP_CACHE.clear()
    _MCP_CHAR_COUNT.clear()

    print("=" * 78)
    print("E4 — factorized sound-correspondence surprisal (RQ5)")
    print("=" * 78)
    lang, df, gvocab, gchar2id = load_data(quick_n_dialects=n_dialects)
    gid = {s: {c: i for i, c in enumerate(gvocab[s])} for s in SLOTS}

    print("[model] building per-dialect structures ...")
    models = build_models(lang, df, gvocab, gchar2id)
    sims = build_similarity(lang, df, gvocab, models)
    neighbors = build_neighbors(models, sims)
    pairs = set()
    for i in range(len(models)):
        for par in (0, 1):
            for j, _ in neighbors[i][par]:
                pairs.add((i, j))
    print(f"[model] {len(pairs)} directed neighbour pairs; building exact LOCO tables ...")
    tables = build_pair_tables(models, sorted(pairs))
    for m in models:
        m["mc_tables"] = build_mc_tables(m, df)
    compute_nneighbors(models, neighbors)

    n_rows = len(df)
    g2pos = np.full(n_rows, -1, dtype=np.int64)
    for m in models:
        g2pos[m["rows"]] = np.arange(m["n"])
    shared_map = shared_reflex_counts(df)
    char_ndialects = df.groupby("char")["Language_ID"].nunique().to_dict()

    print("[injection] selecting clean readings and corrupting them ...")
    injections = select_injections(df, models, gvocab, n_per_class=n_per_class)

    print("[score] full LOCO pass ...")
    scores = allocate_scores(n_rows)
    injection_records: List[dict] = []
    for i, m in enumerate(models):
        injection_records.extend(process_dialect(
            m, i, models, m["mc_tables"], tables, neighbors[i],
            gvocab, gchar2id, shared_map, scores, g2pos, df["reflex"].to_numpy(),
            injections, gid,
        ))
        if (i + 1) % 40 == 0:
            print(f"        {i + 1}/{len(models)} dialects ...")
    S = pd.DataFrame(scores, index=df.index)
    S = add_metadata(S, df)
    print(f"[score] done: {len(S):,} rows in {time.time() - t_start:.1f}s")

    print("[eval] calibration ...")
    calibration = calibration_report(S)
    S, quad = classify_quadrants(S)
    top500 = build_top500(S)
    substratum = build_substratum(S, char_ndialects)
    enrichment = enrichment_report(S, quad["thresholds"]["comb_high"])

    print("[audit] strict-LOCO refit check ...")
    leakage = run_leakage_audit(models, df, tables, neighbors,
                                n_checks=6 if args.quick else 12)

    print("[eval] synthetic detection ...")
    inj_df = pd.DataFrame(injection_records)
    detection = detection_metrics(inj_df)

    print("[qa] MCPDict line verification ...")
    w1_rows = build_w1_rows()
    e4_rows = build_e4_rows(S, df)
    pr = unify_pr_rows(w1_rows, e4_rows)
    qa_stats = {
        "w1_n": len(w1_rows),
        "e4_n": len(e4_rows),
        "unified_n": int(len(pr)),
        "n_files": int(pr["tsv_file"].nunique()) if len(pr) else 0,
        "line_verified_rate": float(pr["line_verified"].mean()) if len(pr) else 1.0,
        "e4_selection": "stratified across five mechanisms (up to 20 each), ranked by confidence and surprisal",
        "by_category": pr.groupby("bug_category").size().to_dict() if len(pr) else {},
        "by_file": pr.groupby("tsv_file").size().to_dict() if len(pr) else {},
        "w1_by_category": pd.DataFrame(w1_rows).groupby("bug_category").size().to_dict() if w1_rows else {},
    }

    # Build the main results object.
    results = {
        "meta": {
            "seed": SEED,
            "n_dialects": int(len(models)),
            "n_readings": int(len(S)),
            "n_chars": int(S["char"].nunique()),
            "n_historical": int(sum(m["is_historical"] for m in models)),
            "n_she": int(sum(m["is_she"] for m in models)),
            "n_island": int(sum(m["is_island"] for m in models)),
            "n_neighbors": N_NEIGHBORS,
            "mc_alpha": MC_ALPHA,
            "mc_kappa": MC_KAPPA,
            "peer_alpha": PEER_ALPHA,
            "combo_w_mc": COMBO_W_MC,
            "similarity": {
                "phonological_cosine": 0.45,
                "inventory_jaccard": 0.55,
                "geographic": 0.35,
                "subgroup": 0.20,
                "k": N_NEIGHBORS,
                "parity_split": "neighbour graph built on opposite character parity",
            },
            "n_injections_per_class": n_per_class,
            "tier_counts": S["tier_label"].value_counts().sort_index().to_dict(),
        },
        "loco_calibration": calibration,
        "synthetic_error_injection": {
            "n_items": int(len(inj_df) // 3),
            "by_model": detection["by_model"],
            "by_perturbation": detection["by_perturbation"],
        },
        "taxonomy": {
            "thresholds": quad["thresholds"],
            "counts": quad["counts"],
            "top500_counts": top500["quadrant"].value_counts().to_dict(),
            "top500_mcpdict": int((top500["tier"] == "mcpdict").sum()),
        },
        "enrichment": enrichment,
        "substratum": {
            "n_candidates": int(len(substratum)),
            "top_examples": [
                {
                    "char": str(r["char"]),
                    "reflex": str(r["shared_irregular_reflex"]),
                    "n_dialects": int(r["n_dialects_sharing_irregular"]),
                    "mean_mc_surp": float(r["mean_mc_surp"]),
                    "mean_peer_surp": float(r["mean_peer_surp"]),
                }
                for _, r in substratum.head(10).iterrows()
            ],
        },
        "mcpdict_qa": qa_stats,
        "leakage_audit": {
            "n_checks": leakage["n_checks"],
            "max_abs_diff": leakage["max_abs_diff"],
            "tolerance": leakage["tolerance"],
            "passed": leakage["passed"],
        },
        "runtime_sec": float(time.time() - t_start),
    }

    # Write machine-readable outputs.
    print("[write] tables ...")
    write_scores_tsv(S, out_dir)
    write_top500(S, top500, out_dir)
    substratum.to_csv(out_dir / "substratum_candidates.tsv", sep="\t", index=False)
    pr_cols = ["tsv_file", "line_no", "char", "raw_cell", "bug_category",
               "evidence_summary", "suggested_fix", "confidence", "line_verified",
               "source", "candidate_id", "dialect_slug"]
    pr_out = pr.copy()
    for c in pr_cols:
        if c not in pr_out.columns:
            pr_out[c] = ""
    pr_out[pr_cols].to_csv(out_dir / "mcpdict_qa_verified_pr.tsv", sep="\t", index=False)
    (out_dir / "mcpdict_qa_pr_package.md").write_text(
        build_pr_markdown(pr, qa_stats), encoding="utf-8")
    (out_dir / "loco_leakage_audit.json").write_text(
        json.dumps(jsonable(leakage), indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "results_e4.json").write_text(
        json.dumps(jsonable(results), indent=2, ensure_ascii=False), encoding="utf-8")
    try:
        from stratify_q2_mandarin import stratify_candidates
        stratify_candidates(
            candidates_path=out_dir / "substratum_candidates.tsv",
            results_path=out_dir / "results_e4.json",
        )
    except ImportError:
        pass
    write_summary(results, out_dir)

    if not args.no_figures:
        print("[figure] fig8 ...")
        setup_matplotlib()
        plot_fig8(S, quad, top500, substratum, out_dir)
        print("[figure] fig9 ...")
        plot_fig9(inj_df, calibration, out_dir)

    print()
    print("=" * 78)
    print(f"E4 complete in {time.time() - t_start:.1f}s -> {out_dir}")
    print(f"  LOCO combined full-syllable top-1: {calibration['overall']['comb']['full_syllable']['top1']:.3f}")
    print(f"  Combined detection AUROC:          {detection['by_model']['comb']['auroc']:.3f}")
    print(f"  Q1/Q2/Q3 counts:                   "
          f"{quad['counts']['Q1_DATA_BUG_CANDIDATE']}/"
          f"{quad['counts']['Q2_SUBSTRATUM_OR_PANHAKKA_IRREGULAR']}/"
          f"{quad['counts']['Q3_LOCAL_WENBAI_OR_CONTACT']}")
    print(f"  MCPDict line-verified PR rows:     {qa_stats['unified_n']}")
    print(f"  Leakage audit:                     {'PASS' if leakage['passed'] else 'FAIL'}")
    print("=" * 78)
    return 0 if leakage["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
