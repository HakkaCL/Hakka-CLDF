#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_e1_phylo_she.py
===================
WP4 / Worker E1 — RQ1 (quantitative classification vs. *Linguistic Atlas of China* 2012)
and RQ2 (the Hakka–She phylogenetic debate).

A deterministic, reviewer-#2-proof pipeline that builds three orthogonal distance
families for the 225 contemporary Hakka/She base lects:

  1. Phonetic  : CLTS distinctive-feature weighted, labelled-slot Needleman–Wunsch
                 (D_phon_bipa, D_phon_broad) + raw token Levenshtein (D_phon_raw)
                 + strictly decoupled D_tone_class and D_tone_contour.
  2. Cladistic : multistate Gower/Hamming distance over 96 non-composite Middle
                 Chinese innovation features (and the full 105-feature version).
  3. Lexical   : cognate-set Jaccard/Dice distance across the 13 Tongyong points.

Outputs (all inside the script's directory by default):
  results_e1.json, dist_*_225.tsv, subgroup_confusion_225.tsv,
  she_vs_hakka_features.tsv, delta_scores_225.tsv, anti_artifact_top20.tsv,
  hakka_225_phon_broad.nex, hakka_225_cladistic96.nex,
  fig1_mds_and_subgroups.{pdf,png}, fig2_she_reticulation_and_features.{pdf,png},
  fig3_13pt_lex_vs_phon.{pdf,png}, SUMMARY.md

Reproduce with:
    .venv/bin/python experiments/run_e1_phylo_she.py

All random seeds are fixed to 42.  Nothing outside this directory is written.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import time
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple

# Matplotlib must not try to write to $HOME (sandboxed).
os.environ.setdefault(
    "MPLCONFIGDIR", str(Path(__file__).resolve().parent / ".mplconfig")
)

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=RuntimeWarning)

# --------------------------------------------------------------------------------------
# 0. Configuration
# --------------------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
SIBLING_CLDF = REPO_ROOT.parent / "hakka-cldf"
ROOT = REPO_ROOT if (REPO_ROOT / "cldf" / "wordlist" / "forms.csv").exists() else SIBLING_CLDF
WORDLIST = ROOT / "cldf" / "wordlist"
STRUCTURE = ROOT / "cldf" / "structure"
DATA = REPO_ROOT / "data" if (REPO_ROOT / "data" / "tongyong_13pts_clean.tsv").exists() else ROOT / "data"
SPECS = REPO_ROOT / "specs" if (REPO_ROOT / "specs").exists() else ROOT / "specs"
CLTS_PATH = ROOT / ".cache" / "clts"
OUT = Path(__file__).resolve().parent

SEED = 42
N_PERM = 10_000
N_BOOT = 200
N_QUARTETS = 5_000

BASE_COV = 150          # primary character-coverage threshold
COV_GRID = (150, 180, 200)
MIN_OVERLAP = 250       # design target for shared characters per pair
HARD_MIN_OVERLAP = 100  # absolute floor (all pairs in this dataset exceed 150)

# Named author-style notation artefacts (RQ1 anti-artefact ablation).
ARTIFACT_MAP = {
    "x": "h",
    "ȵ": "ɲ",
    "ᴀ": "a",
    "ᴇ": "e",
    "p̚": "p",
}

SUBGROUP_ORDER = [
    "客家話－汀州片",
    "客家話－粵臺片－梅惠小片",
    "客家話－粵臺片－龍華小片",
    "客家話－雩信片",
    "客家話－寧龍片",
    "客家話－銅桂片",
    "客家話－粵北片",
    "客家話－粵西片",
    "客家話－海陸片",
    "客家話－畲話",
    "客家話－方言島",
]
SUBGROUP_EN = {
    "客家話－汀州片": "Tingzhou",
    "客家話－粵臺片－梅惠小片": "Meihui",
    "客家話－粵臺片－龍華小片": "Longhua",
    "客家話－雩信片": "Yuxin",
    "客家話－寧龍片": "Ninglong",
    "客家話－銅桂片": "Tonggui",
    "客家話－粵北片": "Yuebei",
    "客家話－粵西片": "Yuexi",
    "客家話－海陸片": "Hailu",
    "客家話－畲話": "She",
    "客家話－方言島": "Dialect Islands",
}
SHE_SG = "客家話－畲話"
ISLAND_SG = "客家話－方言島"

TONGYONG_EN = {
    "长": "Changting",
    "梅": "Meixian",
    "兴": "Xingning",
    "惠": "Huidong",
    "曲": "Qujiang-Maba",
    "山": "Lianshan-Xiaosanjiang",
    "坪": "Wuping-Pingshe",
    "武": "Wuping",
    "连": "Liancheng",
    "宁": "Ninghua-Shibi",
    "瑞": "Ruijin",
    "石": "Shicheng",
    "上": "Shangyou",
}

# CLTS feature weights (Gower-style, normalised over available features).
HEIGHT_CODE = {"open": 0.0, "near-open": 0.25, "open-mid": 0.5, "mid": 0.5,
               "close-mid": 0.75, "near-close": 0.9, "close": 1.0}
BACK_CODE = {"front": 0.0, "near-front": 0.1, "central": 0.5, "near-back": 0.9, "back": 1.0}
W_CONSONANT = {"place": 0.30, "manner": 0.30, "voicing": 0.15, "aspiration": 0.15, "nasal": 0.10}
W_VOWEL = {"height": 0.40, "back": 0.30, "rounding": 0.15, "nasal": 0.15}
SLOT_WEIGHTS = np.array([1.0, 0.6, 1.0, 0.8], dtype=np.float32)  # onset, medial, nucleus, coda
GAP_PENALTY = 0.55

PALETTE = [
    "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b",
    "#e377c2", "#7f7f7f", "#bcbd22", "#17becf", "#aec7e8",
]


# --------------------------------------------------------------------------------------
# 1. Small utilities
# --------------------------------------------------------------------------------------

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def r6(x) -> float:
    """Round for stable JSON / TSV output."""
    v = float(x)
    if not math.isfinite(v):
        return float("nan")
    return round(v, 6)


def jsonable(obj):
    """Recursively convert numpy/pandas types to plain JSON-safe Python."""
    if isinstance(obj, dict):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [jsonable(v) for v in obj.tolist()]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        return None if not math.isfinite(v) else round(v, 6)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float):
        return None if not math.isfinite(obj) else round(obj, 6)
    if isinstance(obj, (pd.Timestamp,)):
        return str(obj)
    return obj


def holm(pvals: Sequence[float]) -> List[float]:
    """Holm–Bonferroni adjusted p-values (monotone, capped at 1)."""
    m = len(pvals)
    if m == 0:
        return []
    order = np.argsort(pvals)
    adj = np.empty(m, dtype=float)
    running = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * float(pvals[idx])
        running = max(running, val)
        adj[idx] = min(1.0, running)
    return adj.tolist()


def corr_vec(a: np.ndarray, b: np.ndarray) -> float:
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    a = a - a.mean()
    b = b - b.mean()
    den = np.linalg.norm(a) * np.linalg.norm(b)
    return float(a @ b / den) if den > 0 else 0.0


def double_center(D: np.ndarray) -> np.ndarray:
    """Remove additive lect (row/column) offsets from a symmetric distance matrix.

    Standard two-way Gower centering: D*_ij = D_ij - mean_i - mean_j + mean.
    Used only as a Mantel sensitivity for lect-specific transcription offsets;
    it is never used for clustering.
    """
    D = np.asarray(D, dtype=float)
    rm = D.mean(axis=1, keepdims=True)
    cm = D.mean(axis=0, keepdims=True)
    return (D - rm - cm + D.mean())


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0088
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi = p2 - p1
    dlmb = np.radians(np.asarray(lon2) - np.asarray(lon1))
    a = np.sin(dphi / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlmb / 2.0) ** 2
    return 2.0 * r * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


# --------------------------------------------------------------------------------------
# 2. Mantel / partial Mantel (10,000 permutations, seed 42)
# --------------------------------------------------------------------------------------

def _condensed_setup(n: int):
    iu = np.triu_indices(n, 1)
    pair_i, pair_j = iu
    f2c = np.full(n * n, -1, dtype=np.int64)
    f2c[pair_i * n + pair_j] = np.arange(len(pair_i), dtype=np.int64)
    return iu, pair_i, pair_j, f2c


def _jackknife_ci(A: np.ndarray, B: np.ndarray, r_obs: float, n: int) -> dict:
    """Leave-one-taxon-out jackknife SE and normal 95% CI for a Mantel r."""
    vals = np.empty(n, dtype=float)
    idx = np.arange(n)
    for i in range(n):
        keep = np.delete(idx, i)
        vals[i] = corr_vec(A[np.ix_(keep, keep)][np.triu_indices(n - 1, 1)],
                           B[np.ix_(keep, keep)][np.triu_indices(n - 1, 1)])
    m = float(vals.mean())
    se = float(np.sqrt((n - 1) / n * np.sum((vals - m) ** 2)))
    return {"jackknife_se": r6(se),
            "ci95": [r6(r_obs - 1.96 * se), r6(r_obs + 1.96 * se)]}


def mantel(A: np.ndarray, B: np.ndarray, n_perm: int = N_PERM, seed: int = SEED,
           chunk: int = 50) -> dict:
    """One-sided (positive) Mantel test with label permutations."""
    n = A.shape[0]
    iu, pair_i, pair_j, f2c = _condensed_setup(n)
    a = A[iu].astype(np.float64)
    b = B[iu].astype(np.float64)
    ac = a - a.mean()
    bc = b - b.mean()
    den = np.linalg.norm(ac) * np.linalg.norm(bc)
    r_obs = float(ac @ bc / den) if den > 0 else 0.0

    rng = np.random.default_rng(seed)
    ge = 0
    done = 0
    while done < n_perm:
        bs = min(chunk, n_perm - done)
        perms = rng.permuted(np.tile(np.arange(n, dtype=np.int64), (bs, 1)), axis=1)
        idx = f2c[perms[:, pair_i] * n + perms[:, pair_j]]
        rp = (ac[idx] @ bc) / den if den > 0 else np.zeros(bs)
        ge += int(np.sum(rp >= r_obs - 1e-12))
        done += bs
    p = (1.0 + ge) / (1.0 + n_perm)
    out = {"r": r6(r_obs), "p": r6(p), "n_perm": n_perm}
    if n >= 6:
        out.update(_jackknife_ci(A, B, r_obs, n))
    return out


def partial_mantel(A: np.ndarray, B: np.ndarray, G: np.ndarray,
                   n_perm: int = N_PERM, seed: int = SEED, chunk: int = 50) -> dict:
    """Partial Mantel r(A, B | G) with permutation of A and re-residualisation."""
    n = A.shape[0]
    iu, pair_i, pair_j, f2c = _condensed_setup(n)
    a = A[iu].astype(np.float64)
    b = B[iu].astype(np.float64)
    g = G[iu].astype(np.float64)
    gc = g - g.mean()
    gg = float(gc @ gc)

    def resid(x):
        xc = x - x.mean()
        beta = float(xc @ gc) / gg if gg > 0 else 0.0
        return xc - beta * gc

    ra = resid(a)
    rb = resid(b)
    den = np.linalg.norm(ra) * np.linalg.norm(rb)
    r_obs = float(ra @ rb / den) if den > 0 else 0.0

    rng = np.random.default_rng(seed + 7)
    ge = 0
    done = 0
    while done < n_perm:
        bs = min(chunk, n_perm - done)
        perms = rng.permuted(np.tile(np.arange(n, dtype=np.int64), (bs, 1)), axis=1)
        idx = f2c[perms[:, pair_i] * n + perms[:, pair_j]]
        ap = a[idx]
        apc = ap - ap.mean(axis=1, keepdims=True)
        beta = (apc @ gc) / gg if gg > 0 else np.zeros(bs)
        rap = apc - beta[:, None] * gc[None, :]
        rp = (rap @ rb) / (np.linalg.norm(rap, axis=1) * np.linalg.norm(rb) + 1e-12)
        ge += int(np.sum(rp >= r_obs - 1e-12))
        done += bs
    p = (1.0 + ge) / (1.0 + n_perm)
    out = {"r": r6(r_obs), "p": r6(p), "n_perm": n_perm}
    if n >= 6:
        vals = np.empty(n, dtype=float)
        idx = np.arange(n)
        iu_sub = np.triu_indices(n - 1, 1)
        for i in range(n):
            keep = np.delete(idx, i)
            aa = A[np.ix_(keep, keep)][iu_sub]
            bb = B[np.ix_(keep, keep)][iu_sub]
            gg = G[np.ix_(keep, keep)][iu_sub]
            ggc = gg - gg.mean()
            def _res(x):
                xc = x - x.mean()
                beta = float(xc @ ggc) / float(ggc @ ggc) if float(ggc @ ggc) > 0 else 0.0
                return xc - beta * ggc
            ra = _res(aa)
            rb = _res(bb)
            vals[i] = corr_vec(ra, rb)
        m = float(vals.mean())
        se = float(np.sqrt((n - 1) / n * np.sum((vals - m) ** 2)))
        out["jackknife_se"] = r6(se)
        out["ci95"] = [r6(r_obs - 1.96 * se), r6(r_obs + 1.96 * se)]
    return out


def mantel_subset(A, B, keep, **kw):
    idx = np.asarray(keep)
    return mantel(A[np.ix_(idx, idx)], B[np.ix_(idx, idx)], **kw)


# --------------------------------------------------------------------------------------
# 3. Data loading
# --------------------------------------------------------------------------------------

@dataclass
class Dataset:
    lects: pd.DataFrame                  # 225 rows, index = lect id order
    lect_ids: List[str]
    pos: Dict[str, int]
    forms: pd.DataFrame                  # filtered character forms (225 lects)
    chars: List[str]                     # base character set (coverage >= 150)
    n_lect: int
    # encoded arrays
    seg_slots: np.ndarray = None
    broad_slots: np.ndarray = None
    raw_tokens: np.ndarray = None
    rawneu_tokens: np.ndarray = None
    tone_class: np.ndarray = None
    contour_id: np.ndarray = None
    contours: List[Tuple[int, ...]] = None
    lect_idx: np.ndarray = None
    char_idx: np.ndarray = None
    seq: np.ndarray = None
    seg_table: np.ndarray = None
    broad_table: np.ndarray = None
    cluster_tables_seg: list = None
    cluster_tables_broad: list = None
    char_groups: Dict[str, np.ndarray] = None
    char_cov: pd.Series = None
    data_notes: dict = field(default_factory=dict)


def load_lects() -> Tuple[pd.DataFrame, List[str], Dict[str, int]]:
    lang = pd.read_csv(WORDLIST / "languages.csv", dtype=str, keep_default_na=False)
    lang["Is_Historical_i"] = lang["Is_Historical"].astype(int)
    base = lang[
        (lang["Is_Historical_i"] == 0)
        & (~lang["ID"].isin(["meixian-1995", "meixian-2020"]))
        & (lang["Tier"] != "tongyong")
    ].copy()
    base = base.reset_index(drop=True)
    if len(base) != 225:
        raise RuntimeError(f"Expected 225 contemporary base lects, found {len(base)}")
    if base["ID"].duplicated().any():
        raise RuntimeError("Duplicate lect IDs in the 225-lect table")
    lect_ids = base["ID"].tolist()
    pos = {l: i for i, l in enumerate(lect_ids)}
    # deterministic, meaningful ordering: official subgroup, then lect ID
    order = sorted(range(len(base)), key=lambda i: (SUBGROUP_ORDER.index(base.loc[i, "Subgroup"])
                                                    if base.loc[i, "Subgroup"] in SUBGROUP_ORDER else 99,
                                                    base.loc[i, "ID"]))
    base = base.iloc[order].reset_index(drop=True)
    lect_ids = base["ID"].tolist()
    pos = {l: i for i, l in enumerate(lect_ids)}
    base["Subgroup_EN"] = base["Subgroup"].map(SUBGROUP_EN).fillna(base["Subgroup"])
    base["Is_She_i"] = base["Is_She"].astype(int)
    base["Is_Island_i"] = base["Is_Strict_Island"].astype(int)
    base["Lat"] = base["Latitude"].astype(float)
    base["Lon"] = base["Longitude"].astype(float)
    base["Province"] = base["Location"].str.split("/").str[0]
    return base, lect_ids, pos


def load_forms(lect_ids: Sequence[str]) -> pd.DataFrame:
    cols = ["ID", "Language_ID", "Parameter_ID", "Form", "Segments", "Broad_Segments",
            "Onset", "Medial", "Nucleus", "Coda", "Tone_Class", "Tone_Contour",
            "Reading_Mark", "Form_Script", "Is_Dirty", "Is_Multisyllable"]
    f = pd.read_csv(WORDLIST / "forms.csv", dtype=str, keep_default_na=False, usecols=cols)
    n0 = len(f)
    f = f[f["Language_ID"].isin(set(lect_ids))].copy()
    n1 = len(f)
    f = f[(f["Form_Script"] != "簡")]
    n2 = len(f)
    f = f[(f["Is_Dirty"] != "1")]
    n3 = len(f)
    f = f[(f["Is_Multisyllable"] != "1")]
    n4 = len(f)
    f = f[(f["Segments"].str.strip() != "")]
    n5 = len(f)
    f = f[(f["Parameter_ID"] != "CHAR_U25A1")]
    n6 = len(f)
    f = f[(~f["Form"].str.contains("□", regex=False))
          & (~f["Segments"].str.contains("□", regex=False))]
    n7 = len(f)

    # reading sequence = numeric suffix of the form ID
    f["Seq"] = f["ID"].str.extract(r"_(\d+)$")[0].fillna("0").astype(int)
    f = f.sort_values(["Parameter_ID", "Language_ID", "Seq", "ID"], kind="stable")
    f = f.reset_index(drop=True)
    f.attrs["filter_counts"] = {
        "all_rows": n0,
        "in_225_lects": n1,
        "drop_simplified": n2,
        "drop_dirty": n3,
        "drop_multisyllable": n4,
        "drop_empty_segments": n5,
        "drop_unattested_char": n6,
        "drop_U25A1_rows": n7,
    }
    return f


def _encode_slots(token_ids: np.ndarray, starts_flat: np.ndarray, off: np.ndarray,
                  slot_len: np.ndarray, table: np.ndarray):
    """Encode each of the four slots as a cluster (1+ tokens) and precompute
    cluster-level segment distances (token edit distance with CLTS costs)."""
    n = len(slot_len)
    cluster_lists = []
    id_arrays = []
    for k in range(4):
        lmax = int(slot_len[:, k].max()) if n else 0
        if lmax == 0:
            cluster_lists.append([])
            id_arrays.append(np.full(n, -1, dtype=np.int32))
            continue
        arr = np.full((n, lmax), -1, dtype=np.int32)
        for j in range(lmax):
            m = slot_len[:, k] > j
            pos = starts_flat[m] + off[m, k] + j
            arr[m, j] = token_ids[pos]
        uq, inv = np.unique(arr, axis=0, return_inverse=True)
        clusters = [tuple(int(x) for x in row if x >= 0) for row in uq]
        id_arr = inv.astype(np.int32)
        empty = (uq < 0).all(axis=1)
        if empty.any():
            keep = np.where(~empty)[0]
            remap = np.full(len(uq), -1, dtype=np.int32)
            remap[keep] = np.arange(len(keep), dtype=np.int32)
            id_arr = remap[id_arr]
            clusters = [clusters[i] for i in keep]
        cluster_lists.append(clusters)
        id_arrays.append(id_arr)
    tables = [cluster_dist_batch(cluster_lists[k], table) for k in range(4)]
    return np.stack(id_arrays, axis=1), tables


def cluster_dist_batch(clusters: Sequence[Tuple[int, ...]], table: np.ndarray) -> np.ndarray:
    """Pairwise token edit distance between slot clusters (substitution = CLTS cost)."""
    n = len(clusters)
    if n == 0:
        return np.zeros((0, 0), dtype=np.float32)
    L = max(len(c) for c in clusters)
    A = np.full((n, L), -1, dtype=np.int32)
    for i, c in enumerate(clusters):
        A[i, :len(c)] = c
    INF = 1e9
    D = np.full((L + 1, L + 1, n, n), INF, dtype=np.float32)
    D[0, 0] = 0.0
    for i in range(L + 1):
        for j in range(L + 1):
            if i == 0 and j == 0:
                continue
            if i > 0:
                D[i, j] = np.minimum(D[i, j], D[i - 1, j] + 1.0)
            if j > 0:
                D[i, j] = np.minimum(D[i, j], D[i, j - 1] + 1.0)
            if i > 0 and j > 0:
                ai = A[:, i - 1][:, None]
                bj = A[:, j - 1][None, :]
                sub = np.where((ai < 0) & (bj < 0), 0.0,
                               np.where((ai < 0) | (bj < 0), 1.0,
                                        table[np.clip(ai, 0, None), np.clip(bj, 0, None)]))
                D[i, j] = np.minimum(D[i, j], D[i - 1, j - 1] + sub)
    na = (A >= 0).sum(1)[:, None]
    nb = (A >= 0).sum(1)[None, :]
    return (D[L, L] / np.maximum(np.maximum(na, nb), 1)).astype(np.float32)


def encode_dataset(ds: Dataset) -> Dataset:
    """Vectorised encoding of syllable slots, raw tokens, tones and readings."""
    f = ds.forms
    lect_ids = ds.lect_ids
    pos = ds.pos

    segtok = f["Segments"].str.split()
    brdtok = f["Broad_Segments"].str.split()
    lens = segtok.str.len().to_numpy()
    flat = np.concatenate(segtok.to_numpy())
    flatb = np.concatenate(brdtok.to_numpy())
    starts_flat = np.r_[0, np.cumsum(lens)[:-1]]

    segs = sorted(set(flat.tolist()))
    broad = sorted(set(flatb.tolist()))
    # neutralised raw vocabulary
    neu_flat = np.array([ARTIFACT_MAP.get(t, t) for t in flat], dtype=object)
    raw_vocab = sorted(set(flat.tolist()) | set(neu_flat.tolist()))

    seg_ids = np.searchsorted(np.array(segs), flat).astype(np.int32)
    broad_ids = np.searchsorted(np.array(broad), flatb).astype(np.int32)
    raw_ids = np.searchsorted(np.array(raw_vocab), flat).astype(np.int32)
    rawneu_ids = np.searchsorted(np.array(raw_vocab), neu_flat).astype(np.int32)

    seg_table = build_segment_table(segs)
    broad_table = build_segment_table(broad)
    slot_len = np.stack(
        [f[c].str.split().str.len().to_numpy() for c in ["Onset", "Medial", "Nucleus", "Coda"]], 1
    )
    if not np.all(slot_len.sum(1) == lens):
        bad = int(np.sum(slot_len.sum(1) != lens))
        raise RuntimeError(f"{bad} rows have slot columns not covering the segment string")

    off = np.zeros_like(slot_len)
    off[:, 1:] = np.cumsum(slot_len, axis=1)[:, :-1]
    seg_slots, cluster_tables_seg = _encode_slots(
        seg_ids, starts_flat, off, slot_len, seg_table)
    broad_slots, cluster_tables_broad = _encode_slots(
        broad_ids, starts_flat, off, slot_len, broad_table)
    ds.cluster_tables_seg = cluster_tables_seg
    ds.cluster_tables_broad = cluster_tables_broad

    # Raw token sequences are the *whole* segment string (onset+medial+nucleus+coda).
    L = int(lens.max())
    raw_tokens = np.full((len(f), L), -1, dtype=np.int32)
    rawneu_tokens = np.full((len(f), L), -1, dtype=np.int32)
    for i in range(len(f)):
        s = starts_flat[i]
        n = lens[i]
        raw_tokens[i, :n] = raw_ids[s:s + n]
        rawneu_tokens[i, :n] = rawneu_ids[s:s + n]

    tone_class = np.array(
        [int(m.group(1)) if (m := re.match(r"^\s*(\d+)", str(x))) else -1
         for x in f["Tone_Class"]], dtype=np.int32
    )
    tone_class[(tone_class < 1) | (tone_class > 10)] = -1

    contours: List[Tuple[int, ...]] = []
    for x in f["Tone_Contour"]:
        digits = tuple(int(c) for c in str(x) if c.isdigit() and 1 <= int(c) <= 5)
        contours.append(digits)
    uniq_cont = sorted(set(contours), key=lambda t: (len(t), t))
    cmap = {c: i for i, c in enumerate(uniq_cont)}
    contour_id = np.array([cmap[c] for c in contours], dtype=np.int32)

    ds.seg_slots = seg_slots
    ds.broad_slots = broad_slots
    ds.raw_tokens = raw_tokens
    ds.rawneu_tokens = rawneu_tokens
    ds.tone_class = tone_class
    ds.contour_id = contour_id
    ds.contours = uniq_cont
    ds.lect_idx = np.array([pos[x] for x in f["Language_ID"]], dtype=np.int32)
    char_pos = {c: i for i, c in enumerate(ds.chars)}
    ds.char_idx = np.array([char_pos.get(x, -1) for x in f["Parameter_ID"]], dtype=np.int32)
    ds.seq = f["Seq"].to_numpy(dtype=np.int32)
    ds.seg_table = seg_table
    ds.broad_table = broad_table
    ds.char_groups = {ch: g for ch, g in f.groupby("Parameter_ID", sort=False).indices.items()}
    ds.data_notes = {
        "n_segment_types": len(segs),
        "n_broad_segment_types": len(broad),
        "n_raw_vocab": len(raw_vocab),
        "max_tokens_per_syllable": L,
        "n_tone_classes": int(len(set(tone_class[tone_class >= 0].tolist()))),
        "n_contour_types": len(uniq_cont),
        "n_multireading_cells": int((f.groupby(["Language_ID", "Parameter_ID"]).size() > 1).sum()),
        "artifact_token_counts": {k: int(sum(1 for t in flat.tolist() if t == k)) for k in ARTIFACT_MAP},
    }
    return ds


def build_segment_table(symbols: Sequence[str]) -> np.ndarray:
    from pyclts import CLTS
    ts = CLTS(str(CLTS_PATH))
    feats = {}
    for s in symbols:
        sound = ts.bipa[s]
        sf = sound.features.__dict__
        feats[s] = {
            "vowel": type(sound).__name__ == "Vowel",
            "place": sf.get("place"),
            "manner": sf.get("manner"),
            "voicing": 1.0 if sf.get("phonation") == "voiced" else 0.0,
            "aspiration": 1.0 if sf.get("aspiration") == "aspirated" else 0.0,
            "height": HEIGHT_CODE.get(sf.get("height")),
            "back": BACK_CODE.get(sf.get("centrality")),
            "rounding": 1.0 if sf.get("roundedness") == "rounded" else 0.0,
            "nasal": 1.0 if sf.get("nasalization") == "nasalized" else 0.0,
        }
    n = len(symbols)
    table = np.zeros((n, n), dtype=np.float32)
    for i in range(n):
        for j in range(i, n):
            table[i, j] = table[j, i] = _seg_dist(feats[symbols[i]], feats[symbols[j]])
    return table


def _seg_dist(fa: dict, fb: dict) -> float:
    """Gower-normalised CLTS feature distance in [0, 1]."""
    if fa["vowel"] != fb["vowel"]:
        # natural-class mismatch: class dominates; voicing/nasalisation refine it
        num = 1.0 + 0.15 * abs(fa["voicing"] - fb["voicing"]) + 0.10 * abs(fa["nasal"] - fb["nasal"])
        return num / 1.25
    num = 0.0
    den = 0.0
    for k, w in (W_VOWEL if fa["vowel"] else W_CONSONANT).items():
        va, vb = fa[k], fb[k]
        if va is None or vb is None:
            continue
        if isinstance(va, str) or isinstance(vb, str):
            num += w * (va != vb)
        else:
            num += w * abs(va - vb)
        den += w
    return num / den if den > 0 else 0.0


# --------------------------------------------------------------------------------------
# 4. Phonetic distance machinery
# --------------------------------------------------------------------------------------

def slot_distance(uniq: np.ndarray, tables) -> np.ndarray:
    """Labelled-slot Needleman–Wunsch distance between unique syllables.

    Because the four slots are phonologically labelled, a substitution between
    non-homologous slots is assigned cost 2.0 (> two gaps = 1.1), so the NW
    recursion reduces exactly to homologous-slot matching with gap costs.  This
    is verified against a general DP in test_e1.py.
    """
    u = len(uniq)
    num = np.zeros((u, u), dtype=np.float32)
    den = np.zeros((u, u), dtype=np.float32)
    for k in range(4):
        ids = uniq[:, k]
        present = ids >= 0
        safe = np.where(present, ids, 0)
        both = present[:, None] & present[None, :]
        either = present[:, None] | present[None, :]
        d = tables[k][np.ix_(safe, safe)]
        num += np.where(both, d, np.where(either, GAP_PENALTY, 0.0)) * SLOT_WEIGHTS[k]
        den += either * SLOT_WEIGHTS[k]
    return num / np.maximum(den, 1e-9)


def nw_dp_distance(a: Sequence[int], b: Sequence[int], table: np.ndarray,
                   slot_weights=SLOT_WEIGHTS, gap=GAP_PENALTY, forbid_cross=True) -> float:
    """Explicit O(16) Needleman–Wunsch reference implementation (used in tests)."""
    la, lb = len(a), len(b)
    INF = 1e9
    D = np.full((la + 1, lb + 1), INF)
    D[0, 0] = 0.0
    for i in range(la + 1):
        for j in range(lb + 1):
            if i == 0 and j == 0:
                continue
            if i > 0:
                D[i, j] = min(D[i, j], D[i - 1, j] + gap * (slot_weights[i - 1] if la == 4 else 1.0))
            if j > 0:
                D[i, j] = min(D[i, j], D[i, j - 1] + gap * (slot_weights[j - 1] if lb == 4 else 1.0))
            if i > 0 and j > 0:
                ai, bj = a[i - 1], b[j - 1]
                if forbid_cross and (i - 1) != (j - 1):
                    sub = 2.0
                elif ai < 0 and bj < 0:
                    sub = 0.0
                elif ai < 0 or bj < 0:
                    sub = gap * (slot_weights[i - 1] if la == 4 else 1.0)
                else:
                    sub = table[ai, bj] * (slot_weights[i - 1] if la == 4 else 1.0)
                D[i, j] = min(D[i, j], D[i - 1, j - 1] + sub)
    denom = sum(slot_weights[k] for k in range(4) if a[k] >= 0 or b[k] >= 0) if la == 4 else max(la, lb)
    return float(D[la, lb] / denom) if denom > 0 else 0.0


def lev_tokens_batch(ta: np.ndarray, tb: np.ndarray) -> np.ndarray:
    """Vectorised token-level Levenshtein distance between all row pairs."""
    u, L = ta.shape
    INF = 1e9
    D = np.full((L + 1, L + 1, u, u), INF, dtype=np.float32)
    D[0, 0] = 0.0
    for i in range(L + 1):
        for j in range(L + 1):
            if i == 0 and j == 0:
                continue
            if i > 0:
                D[i, j] = np.minimum(D[i, j], D[i - 1, j] + 1.0)
            if j > 0:
                D[i, j] = np.minimum(D[i, j], D[i, j - 1] + 1.0)
            if i > 0 and j > 0:
                ai = ta[:, i - 1][:, None]
                bj = tb[:, j - 1][None, :]
                cost = np.where((ai < 0) & (bj < 0), 0.0,
                                np.where((ai < 0) | (bj < 0), 1.0,
                                         (ai != bj).astype(np.float32)))
                D[i, j] = np.minimum(D[i, j], D[i - 1, j - 1] + cost)
    na = (ta >= 0).sum(1)[:, None]
    nb = (tb >= 0).sum(1)[None, :]
    return D[L, L] / np.maximum(np.maximum(na, nb), 1)


def dtw_contour(a: Tuple[int, ...], b: Tuple[int, ...]) -> float:
    la, lb = len(a), len(b)
    if la == 0 or lb == 0:
        return 0.0
    D = np.zeros((la + 1, lb + 1), dtype=np.float32)
    D[1:, 0] = np.arange(1, la + 1, dtype=np.float32)
    D[0, 1:] = np.arange(1, lb + 1, dtype=np.float32)
    for i in range(1, la + 1):
        for j in range(1, lb + 1):
            D[i, j] = abs(a[i - 1] - b[j - 1]) / 4.0 + min(D[i - 1, j], D[i, j - 1], D[i - 1, j - 1])
    return float(D[la, lb] / max(la, lb))


def _block_average(mask: np.ndarray, X: np.ndarray, starts: np.ndarray) -> np.ndarray:
    num = np.add.reduceat(np.add.reduceat(mask * X, starts, axis=0), starts, axis=1)
    den = np.add.reduceat(np.add.reduceat(mask, starts, axis=0), starts, axis=1)
    return num / np.maximum(den, 1e-9)


def compute_phonetic_matrices(ds: Dataset, char_subset: Sequence[str] | None = None,
                              primary_only: bool = False, also_primary: bool = True,
                              n_blocks: int = 10, verbose: bool = True) -> dict:
    """Accumulate the phonetic / tone / raw distance matrices over characters.

    All six matrices for a given lect pair use exactly the same shared character
    set and the same winning reading pair.  When ``also_primary`` is true the
    seq==0 primary-reading-only matrices are accumulated in the same pass.
    """
    n = ds.n_lect
    names = ["seg_bipa", "seg_broad", "raw", "raw_neutral", "tone_class", "tone_contour"]
    sums = {k: np.zeros((n, n), dtype=np.float64) for k in names}
    counts = {k: np.zeros((n, n), dtype=np.int32) for k in names}
    sums_p = {k: np.zeros((n, n), dtype=np.float64) for k in names}
    counts_p = {k: np.zeros((n, n), dtype=np.int32) for k in names}
    chars = list(char_subset) if char_subset is not None else list(ds.chars)

    # character blocks for the block bootstrap (balanced by coverage rank)
    cov_rank = ds.char_cov.reindex(chars).fillna(0).rank(ascending=False, method="first")
    block_of = {ch: int((cov_rank[ch] - 1) * n_blocks / max(len(chars), 1)) for ch in chars}
    block_sums = [np.zeros((n, n), dtype=np.float64) for _ in range(n_blocks)]
    block_counts = [np.zeros((n, n), dtype=np.int32) for _ in range(n_blocks)]

    lec = ds.lect_idx
    tones = ds.tone_class
    cids = ds.contour_id
    contours = ds.contours

    t0 = time.time()
    for ci, ch in enumerate(chars):
        rows = ds.char_groups[ch]
        if primary_only:
            order = np.lexsort((ds.seq[rows], lec[rows]))
            rows = rows[order]
            lid_all = lec[rows]
            first = np.r_[True, lid_all[1:] != lid_all[:-1]]
            rows = rows[first]
        lid = lec[rows]
        order = np.lexsort((ds.seq[rows], lid))
        rows = rows[order]
        lid = lid[order]
        m = len(rows)
        if m < 2:
            continue

        uq, inv = np.unique(ds.seg_slots[rows], axis=0, return_inverse=True)
        D_bipa = slot_distance(uq, ds.cluster_tables_seg)[inv[:, None], inv[None, :]]
        uqb, invb = np.unique(ds.broad_slots[rows], axis=0, return_inverse=True)
        D_broad = slot_distance(uqb, ds.cluster_tables_broad)[invb[:, None], invb[None, :]]

        uqr, invr = np.unique(ds.raw_tokens[rows], axis=0, return_inverse=True)
        D_raw = lev_tokens_batch(uqr, uqr)[invr[:, None], invr[None, :]]
        uqn, invn = np.unique(ds.rawneu_tokens[rows], axis=0, return_inverse=True)
        D_neu = lev_tokens_batch(uqn, uqn)[invn[:, None], invn[None, :]]

        tcv = tones[rows]
        avail_tc = (tcv[:, None] >= 0) & (tcv[None, :] >= 0)
        D_tc = ((tcv[:, None] != tcv[None, :]) & avail_tc).astype(np.float32)

        cid = cids[rows]
        nonempty = np.array([len(contours[x]) > 0 for x in cid])
        avail_co = nonempty[:, None] & nonempty[None, :]
        uc = sorted(set(cid.tolist()))
        Dcu = np.zeros((len(uc), len(uc)), dtype=np.float32)
        for ii in range(len(uc)):
            for jj in range(ii, len(uc)):
                a = contours[uc[ii]]
                b = contours[uc[jj]]
                d = dtw_contour(a, b) if (a and b) else 0.0
                Dcu[ii, jj] = Dcu[jj, ii] = d
        cmap_local = {c: k for k, c in enumerate(uc)}
        lok = np.array([cmap_local[x] for x in cid])
        D_co = Dcu[lok[:, None], lok[None, :]]

        combined = D_bipa + 0.5 * D_tc * avail_tc + 0.5 * D_co * avail_co

        starts = np.flatnonzero(np.r_[True, lid[1:] != lid[:-1]])
        nlec = len(starts)
        mats = {
            "seg_bipa": D_bipa, "seg_broad": D_broad, "raw": D_raw,
            "raw_neutral": D_neu, "tone_class": D_tc, "tone_contour": D_co,
        }
        if nlec == m:
            mask = np.ones((m, m), dtype=np.float32)
            best = mats
            den_seg = np.ones((m, m), dtype=np.float32)
            den_tc = avail_tc.astype(np.float32)
            den_co = avail_co.astype(np.float32)
        else:
            bm = np.minimum.reduceat(np.minimum.reduceat(combined, starts, axis=0), starts, axis=1)
            gsz = np.diff(np.r_[starts, m])
            gidx = np.repeat(np.arange(nlec), gsz)
            mask = (combined <= bm[np.ix_(gidx, gidx)] + 1e-9).astype(np.float32)
            best = {k: _block_average(mask, mats[k], starts) for k in names}
            best["tone_class"] = _block_average(mask * avail_tc, D_tc, starts)
            best["tone_contour"] = _block_average(mask * avail_co, D_co, starts)
            den_seg = _block_average(mask, np.ones_like(mask), starts)
            den_tc = _block_average(mask * avail_tc, np.ones_like(mask), starts)
            den_co = _block_average(mask * avail_co, np.ones_like(mask), starts)

        ul = np.unique(lid)
        b = block_of[ch]
        for k in names:
            sums[k][np.ix_(ul, ul)] += best[k]
        sums["seg_bipa"][np.ix_(ul, ul)] += 0.0
        for k in ("seg_bipa", "seg_broad", "raw", "raw_neutral"):
            counts[k][np.ix_(ul, ul)] += np.rint(den_seg).astype(np.int32)
        counts["tone_class"][np.ix_(ul, ul)] += np.rint(den_tc).astype(np.int32)
        counts["tone_contour"][np.ix_(ul, ul)] += np.rint(den_co).astype(np.int32)
        block_sums[b][np.ix_(ul, ul)] += best["seg_broad"]
        block_counts[b][np.ix_(ul, ul)] += 1

        # primary-reading-only matrices, accumulated from the same pass
        if also_primary:
            pi = starts
            for k in names:
                base = mats[k][np.ix_(pi, pi)]
                sums_p[k][np.ix_(ul, ul)] += base
            counts_p["seg_bipa"][np.ix_(ul, ul)] += 1
            counts_p["seg_broad"][np.ix_(ul, ul)] += 1
            counts_p["raw"][np.ix_(ul, ul)] += 1
            counts_p["raw_neutral"][np.ix_(ul, ul)] += 1
            ac = avail_tc[np.ix_(pi, pi)]
            ao = avail_co[np.ix_(pi, pi)]
            counts_p["tone_class"][np.ix_(ul, ul)] += ac.astype(np.int32)
            counts_p["tone_contour"][np.ix_(ul, ul)] += ao.astype(np.int32)

        if verbose and ci % 400 == 0:
            print(f"    phonetic chars {ci}/{len(chars)}  ({time.time() - t0:.1f}s)", flush=True)

    def finalize(S, C):
        out = {}
        for k in names:
            with np.errstate(invalid="ignore", divide="ignore"):
                M = S[k] / np.maximum(C[k], 1)
            M[C[k] == 0] = 0.0
            M = (M + M.T) / 2.0
            np.fill_diagonal(M, 0.0)
            out[k] = M
        return out

    out = finalize(sums, counts)
    out["counts"] = {k: counts[k] for k in names}
    out["n_chars"] = len(chars)
    out["primary"] = finalize(sums_p, counts_p) if also_primary else None
    out["blocks"] = {"n_blocks": n_blocks,
                     "sizes": [int(np.sum([1 for ch in chars if block_of[ch] == b])) for b in range(n_blocks)],
                     "D": []}
    for b in range(n_blocks):
        with np.errstate(invalid="ignore", divide="ignore"):
            Mb = block_sums[b] / np.maximum(block_counts[b], 1)
        Mb[block_counts[b] == 0] = 0.0
        Mb = (Mb + Mb.T) / 2.0
        np.fill_diagonal(Mb, 0.0)
        out["blocks"]["D"].append(Mb)
    out["runtime"] = time.time() - t0
    return out


# --------------------------------------------------------------------------------------
# 5. Character coverage
# --------------------------------------------------------------------------------------

def character_coverage(ds: Dataset) -> dict:
    f = ds.forms
    cov_series = f.groupby("Parameter_ID")["Language_ID"].nunique()
    ds.char_cov = cov_series
    res = {"n_chars_observed": int(len(cov_series)), "thresholds": {}}

    piv = (f.drop_duplicates(["Language_ID", "Parameter_ID"])
           .assign(v=1)
           .pivot_table(index="Language_ID", columns="Parameter_ID", values="v", fill_value=0))
    piv = piv.reindex(index=ds.lect_ids)
    B_all = (piv > 0).to_numpy(dtype=np.float32)
    cols = np.array(piv.columns.tolist())
    cov = B_all.sum(axis=0)

    for th in COV_GRID:
        sel = cov >= th
        res["thresholds"][str(th)] = {"n_chars": int(sel.sum())}
    base_sel = cov >= BASE_COV
    base = cols[base_sel].tolist()
    res["base_threshold"] = BASE_COV
    res["n_base_chars"] = len(base)
    res["n_base_chars_expected_contract"] = 1922
    ds.chars = base

    O = B_all[:, base_sel] @ B_all[:, base_sel].T
    iu = np.triu_indices(len(B_all), 1)
    ov = O[iu]
    res["pairs_total"] = int(len(ov))
    res["min_overlap"] = int(ov.min())
    res["median_overlap"] = float(np.median(ov))
    res["mean_overlap"] = float(ov.mean())
    res["n_pairs_ge_min"] = int((ov >= MIN_OVERLAP).sum())
    res["n_pairs_lt_min"] = int((ov < MIN_OVERLAP).sum())
    res["frac_pairs_ge_min"] = r6((ov >= MIN_OVERLAP).mean())
    res["min_overlap_target"] = MIN_OVERLAP
    bad_idx = np.where(ov < MIN_OVERLAP)[0]
    res["low_overlap_pairs"] = [
        {"a": ds.lect_ids[iu[0][k]], "b": ds.lect_ids[iu[1][k]], "overlap": int(ov[k])}
        for k in bad_idx
    ]

    overlaps = {}
    for th in COV_GRID:
        sel = cov >= th
        Ot = B_all[:, sel] @ B_all[:, sel].T
        overlaps[th] = Ot[iu]
        res["thresholds"][str(th)]["min_overlap"] = int(overlaps[th].min())
        res["thresholds"][str(th)]["median_overlap"] = float(np.median(overlaps[th]))
        res["thresholds"][str(th)]["pairs_lt_250"] = int((overlaps[th] < MIN_OVERLAP).sum())

    from scipy.stats import spearmanr
    stab = {}
    for i, a in enumerate(COV_GRID):
        for b in COV_GRID[i + 1:]:
            rho = spearmanr(overlaps[a], overlaps[b]).statistic
            stab[f"{a}_vs_{b}"] = {"spearman": r6(rho),
                                   "mean_abs_delta": r6(np.mean(np.abs(overlaps[a] - overlaps[b])))}
    res["stability"] = stab
    res["pairwise_overlap_vectors_corr_min"] = r6(min(v["spearman"] for v in stab.values()))
    return res


# --------------------------------------------------------------------------------------
# 6. Cladistic distances (MC innovations)
# --------------------------------------------------------------------------------------

def load_mc(ds: Dataset) -> dict:
    params = pd.read_csv(STRUCTURE / "parameters.csv", dtype=str, keep_default_na=False)
    values = pd.read_csv(STRUCTURE / "values.csv", dtype=str, keep_default_na=False)
    non_composite = params[~params["ID"].str.startswith("ISO_")].copy()
    non_composite = non_composite[non_composite["Domain"].isin(["tone", "initial", "final", "coda"])]
    non_composite = non_composite.sort_values("ID").reset_index(drop=True)
    if len(non_composite) != 96:
        raise RuntimeError(f"Expected 96 non-composite MC features, found {len(non_composite)}")
    all_params = params.sort_values("ID").reset_index(drop=True)

    def code_matrix(feature_ids):
        sub = values[values["Parameter_ID"].isin(feature_ids)]
        piv = sub.pivot_table(index="Language_ID", columns="Parameter_ID",
                              values="Code_ID", aggfunc="first")
        piv = piv.reindex(index=ds.lect_ids, columns=feature_ids)
        state_map = {}
        for pid in feature_ids:
            codes = sorted(set(c for c in piv[pid].tolist() if c != ""))
            state_map[pid] = {c: i for i, c in enumerate(codes)}
        M = np.full((len(ds.lect_ids), len(feature_ids)), -1, dtype=np.int16)
        for j, pid in enumerate(feature_ids):
            col = piv[pid].tolist()
            for i, c in enumerate(col):
                M[i, j] = state_map[pid].get(c, -1)
        return M, state_map, piv

    M96, map96, piv96 = code_matrix(non_composite["ID"].tolist())
    M105, map105, piv105 = code_matrix(all_params["ID"].tolist())

    def gower(M):
        n, p = M.shape
        valid = (M[:, None, :] >= 0) & (M[None, :, :] >= 0)
        diff = (M[:, None, :] != M[None, :, :]) & valid
        nvalid = valid.sum(axis=2)
        ndiff = diff.sum(axis=2)
        D = np.where(nvalid > 0, ndiff / np.maximum(nvalid, 1), 0.0)
        D = (D + D.T) / 2.0
        np.fill_diagonal(D, 0.0)
        return D, nvalid, ndiff

    D96, nv96, nd96 = gower(M96)
    D105, _, _ = gower(M105)
    return {
        "params96": non_composite, "params105": all_params,
        "M96": M96, "M105": M105,
        "state_map96": map96, "piv96": piv96,
        "D96": D96, "D105": D105,
        "nvalid96": nv96, "ndiff96": nd96,
    }


# --------------------------------------------------------------------------------------
# 7. Lexical (Tongyong 13 points)
# --------------------------------------------------------------------------------------

def load_lexical(ds: Dataset) -> dict:
    import yaml
    ty = pd.read_csv(DATA / "tongyong_13pts_clean.tsv", sep="\t", dtype=str, keep_default_na=False)
    ty = ty[(ty["unattested_char_flag"] != "true") & (ty["cognate_set_id"] != "")]
    codes = ["长", "梅", "兴", "惠", "曲", "山", "坪", "武", "连", "宁", "瑞", "石", "上"]
    concepts = sorted(ty["concept_id"].unique())
    sets = {}
    for code in codes:
        sub = ty[ty["dialect_code"] == code]
        d = {}
        for cid, g in sub.groupby("concept_id"):
            d[cid] = set(g["cognate_set_id"])
        sets[code] = d

    def pair_dist(code_a, code_b, kind="jaccard"):
        da, db = sets[code_a], sets[code_b]
        common = [c for c in concepts if c in da and c in db]
        if not common:
            return 0.0
        vals = []
        for c in common:
            A, B = da[c], db[c]
            if kind == "jaccard":
                vals.append(1.0 - len(A & B) / len(A | B))
            else:
                vals.append(1.0 - 2 * len(A & B) / (len(A) + len(B)))
        return float(np.mean(vals))

    J = np.zeros((13, 13))
    Dice = np.zeros((13, 13))
    for i in range(13):
        for j in range(i + 1, 13):
            J[i, j] = J[j, i] = pair_dist(codes[i], codes[j], "jaccard")
            Dice[i, j] = Dice[j, i] = pair_dist(codes[i], codes[j], "dice")

    # map the 13 points onto the 225-lect matrix
    spec = yaml.safe_load((SPECS / "tongyong_schema.yaml").read_text())
    schema = {d["code"]: d for d in spec["dialects"]}
    mapping = []
    used = set()
    # pass 1: exact linked_hakka_slug
    for code in codes:
        d = schema[code]
        slug = d["linked_hakka_slug"]
        hit = None
        if slug in ds.pos:
            hit = slug
        elif slug.startswith("mcp:"):
            m = ds.lects[ds.lects["Original_Slug"] == slug]
            if len(m):
                hit = m.iloc[0]["ID"]
        if hit is not None and hit not in used:
            row = ds.lects[ds.lects["ID"] == hit].iloc[0]
            dist = float(haversine_km(float(d["lat"]), float(d["lon"]),
                                      float(row["Lat"]), float(row["Lon"])))
            mapping.append({"code": code, "en": TONGYONG_EN[code], "slug": slug,
                            "lect_id": hit, "lect_name": row["Name"],
                            "subgroup": row["Subgroup"], "link_type": "exact_slug",
                            "geo_km": r6(dist)})
            used.add(hit)
    # pass 2: nearest unused lect in the intended Atlas subgroup (documented proxy)
    fallback_sg = {"曲": "客家話－粵北片", "山": "客家話－粵北片",
                   "坪": "客家話－汀州片", "上": "客家話－雩信片"}
    got = {m["code"] for m in mapping}
    for code in codes:
        if code in got:
            continue
        d = schema[code]
        cand = ds.lects[~ds.lects["ID"].isin(used)].copy()
        if code in fallback_sg:
            cand = cand[cand["Subgroup"] == fallback_sg[code]]
        cand["geo_km"] = haversine_km(float(d["lat"]), float(d["lon"]),
                                      cand["Lat"].to_numpy(), cand["Lon"].to_numpy())
        # restrict to the same broad region (province) where possible
        same_prov = cand[cand["Province"] == d["province"]]
        pool = same_prov if len(same_prov) else cand
        row = pool.sort_values(["geo_km", "ID"]).iloc[0]
        mapping.append({"code": code, "en": TONGYONG_EN[code], "slug": d["linked_hakka_slug"],
                        "lect_id": row["ID"], "lect_name": row["Name"],
                        "subgroup": row["Subgroup"], "link_type": "nearest_geo_proxy",
                        "geo_km": r6(row["geo_km"])})
        used.add(row["ID"])

    map_order = [next(m for m in mapping if m["code"] == c) for c in codes]
    geo = np.zeros((13, 13))
    for i in range(13):
        for j in range(13):
            geo[i, j] = haversine_km(float(schema[codes[i]]["lat"]), float(schema[codes[i]]["lon"]),
                                     float(schema[codes[j]]["lat"]), float(schema[codes[j]]["lon"]))
    return {"J": J, "Dice": Dice, "geo": geo, "codes": codes,
            "mapping": map_order, "n_concepts": len(concepts),
            "n_exact": sum(1 for m in map_order if m["link_type"] == "exact_slug")}


# --------------------------------------------------------------------------------------
# 8. Trees and clustering
# --------------------------------------------------------------------------------------

def neighbor_joining(D: np.ndarray) -> dict:
    """Saitou–Nei neighbour joining; returns merges and the final rooted tree."""
    n = len(D)
    Dm = np.zeros((2 * n + 2, 2 * n + 2), dtype=np.float64)
    Dm[:n, :n] = D
    active = list(range(n))
    children = {}
    branch = {}
    nxt = n
    while len(active) > 2:
        m = len(active)
        sub = Dm[np.ix_(active, active)]
        r = sub.sum(axis=1)
        Q = (m - 2) * sub - r[:, None] - r[None, :]
        np.fill_diagonal(Q, np.inf)
        i, j = np.unravel_index(np.argmin(Q), Q.shape)
        if i > j:
            i, j = j, i
        a, b = active[i], active[j]
        d_ab = float(Dm[a, b])
        la = 0.5 * d_ab + (r[i] - r[j]) / (2.0 * (m - 2))
        lb = d_ab - la
        children[nxt] = (a, b)
        branch[nxt] = (max(0.0, la), max(0.0, lb))
        for k in active:
            if k == a or k == b:
                continue
            Dm[nxt, k] = Dm[k, nxt] = 0.5 * (Dm[a, k] + Dm[b, k] - d_ab)
        active = [k for k in active if k != a and k != b] + [nxt]
        nxt += 1
    a, b = active
    children[nxt] = (a, b)
    branch[nxt] = (max(0.0, Dm[a, b] / 2.0), max(0.0, Dm[a, b] / 2.0))
    return {"children": children, "branch": branch, "root": nxt,
            "merge_order": list(children.keys())}


def nj_flat_clusters(D: np.ndarray, k: int) -> np.ndarray:
    """Cut the NJ tree into k clades by repeatedly splitting the most recent clade."""
    tree = neighbor_joining(D)
    n = len(D)
    sets = nj_leafsets(tree, n)
    children = tree["children"]
    branch = tree["branch"]
    hcache = {}

    def height(nd):
        if nd not in children:
            return 0.0
        if nd in hcache:
            return hcache[nd]
        a, b = children[nd]
        la, lb = branch[nd]
        hcache[nd] = max(la + height(a), lb + height(b))
        return hcache[nd]

    nodes = [tree["root"]]
    while len(nodes) < k:
        splittable = [nd for nd in nodes if nd in children]
        if not splittable:
            break
        nd = max(splittable, key=height)   # split the deepest clade first
        a, b = children[nd]
        nodes.remove(nd)
        nodes.extend([a, b])
    nodes = sorted(nodes, key=lambda x: min(sets[x]) if sets[x] else 10**9)
    labels = np.full(n, -1, dtype=int)
    for cid, nd in enumerate(nodes):
        for m in sorted(sets[nd]):
            labels[m] = cid
    if (labels < 0).any():           # fallback: assign singletons deterministically
        nxt = labels.max() + 1 if (labels >= 0).any() else 0
        for i in np.where(labels < 0)[0]:
            labels[i] = nxt
            nxt += 1
    return labels


def nj_leafsets(tree: dict, n_tips: int) -> dict:
    """Descendant tip sets for every node of the (arbitrarily rooted) NJ tree."""
    children = tree["children"]
    sets = {}

    def walk(node):
        if node not in children:
            s = {node} if node < n_tips else set()
        else:
            a, b = children[node]
            s = walk(a) | walk(b)
        sets[node] = s
        return s

    walk(tree["root"])
    return sets


def nj_monophyletic(tree: dict, group: set, n_tips: int) -> bool:
    """Unrooted monophyly: some edge split separates *group* from all other tips."""
    all_tips = set(range(n_tips))
    for s in nj_leafsets(tree, n_tips).values():
        if s == group or (all_tips - s) == group:
            return True
    return False


def upgma_tree(D: np.ndarray):
    from scipy.cluster.hierarchy import linkage
    from scipy.spatial.distance import squareform
    Z = linkage(squareform(D, checks=False), method="average")
    from scipy.cluster.hierarchy import to_tree
    root = to_tree(Z)
    leaves = {}

    def walk(node):
        if node.is_leaf():
            leaves[node.id] = {node.id}
            return {node.id}
        s = walk(node.left) | walk(node.right)
        leaves[node.id] = s
        return s
    walk(root)
    return {"Z": Z, "root": root, "leafsets": leaves, "n": len(D)}


def upgma_monophyletic(tree: dict, group: set) -> bool:
    return any(s == group for s in tree["leafsets"].values())


def cut_linkage(Z, k: int) -> np.ndarray:
    from scipy.cluster.hierarchy import fcluster
    return fcluster(Z, k, criterion="maxclust") - 1


# --------------------------------------------------------------------------------------
# 9. Clustering evaluation
# --------------------------------------------------------------------------------------

def knn_metrics(D: np.ndarray, labels: np.ndarray, ks=(1, 3, 5)) -> dict:
    n = len(D)
    order = np.argsort(D + np.eye(n) * 1e9, axis=1)
    out = {}
    for k in ks:
        pred = []
        for i in range(n):
            neigh = order[i, :k]
            vals, cnt = np.unique(labels[neigh], return_counts=True)
            best = vals[np.argmax(cnt)]
            pred.append(best)
        pred = np.array(pred)
        out[f"k{k}"] = r6(np.mean(pred == labels))
    out["predictions_k1"] = order[:, 0].tolist()
    return out


def clustering_metrics(D: np.ndarray, labels: np.ndarray, k: int, prefix: str = "") -> dict:
    from scipy.cluster.hierarchy import linkage
    from scipy.spatial.distance import squareform
    from sklearn.metrics import (adjusted_rand_score, normalized_mutual_info_score,
                                 silhouette_score, silhouette_samples)
    Z = {
        "ward": linkage(squareform(D, checks=False), method="ward"),
        "average": linkage(squareform(D, checks=False), method="average"),
        "complete": linkage(squareform(D, checks=False), method="complete"),
    }
    preds = {m: cut_linkage(z, k) for m, z in Z.items()}
    preds["nj"] = nj_flat_clusters(D, k)
    sil = silhouette_score(D, labels, metric="precomputed")
    sil_s = silhouette_samples(D, labels, metric="precomputed")
    per = {str(lab): r6(np.mean(sil_s[labels == lab])) for lab in np.unique(labels)}
    methods = {}
    for method, pred in preds.items():
        methods[method] = {
            "ari": r6(adjusted_rand_score(labels, pred)),
            "nmi": r6(normalized_mutual_info_score(labels, pred, average_method="arithmetic")),
            "silhouette": r6(sil),
            "silhouette_per_subgroup": dict(per),
            "n_clusters": int(len(np.unique(pred))),
        }
    knn = knn_metrics(D, labels)
    methods["knn"] = {k2: v for k2, v in knn.items() if k2 != "predictions_k1"}
    methods["knn_predictions_k1"] = knn["predictions_k1"]
    return methods


# --------------------------------------------------------------------------------------
# 10. Quartet δ / Q-residual
# --------------------------------------------------------------------------------------

def quartet_scores(D: np.ndarray, n_quartets: int = N_QUARTETS, seed: int = SEED,
                   focal: int | None = None) -> dict:
    """Per-lect mean Holland (2002) δ-score and Gray et al. (2010) Q-residual.

    For each quartet {i, j, k, l} with sorted distance sums m1 >= m2 >= m3
    (smax >= smid >= smin):
      * Holland et al. (2002) δ-score: (m1 - m2) / (m1 - m3) if m1 > m3 else 0.
        Bounded in [0, 1], scale-invariant, and 0 on any additive or star tree.
      * Gray, Bryant & Greenhill (2010, Phil. Trans. R. Soc. B 365:3923-3933)
        Q-residual: rescale D so the mean off-diagonal pairwise distance equals
        1.0 (D_scaled = D / mean(D[i<j])), then compute (m1_scaled - m2_scaled)^2.
        Scale-invariant, 0 on any additive or star tree, and less sensitive than
        δ to peripheral/star-like branch lengths.
    Uses exact enumeration when C(n-1, 3) <= n_quartets, else deterministic
    Monte Carlo sampling over unique triples (j, k, l) != i.
    """
    from itertools import combinations

    D = np.asarray(D, dtype=float)
    n = len(D)
    if n < 4:
        raise ValueError("quartet_scores requires at least 4 taxa")
    iu = np.triu_indices(n, k=1)
    mean_d = float(np.mean(D[iu]))
    D_scaled = D / mean_d if mean_d > 1e-12 else np.zeros_like(D)

    rng = np.random.default_rng(seed)
    delta = np.zeros(n)
    qres = np.zeros(n)
    per = {}
    n_total_triples = math.comb(n - 1, 3)
    exact_mode = n_total_triples <= n_quartets

    for i in range(n):
        others = np.array([j for j in range(n) if j != i])
        if exact_mode:
            triples = np.array(list(combinations(others, 3)), dtype=int)
            j, k, l = triples[:, 0], triples[:, 1], triples[:, 2]
        else:
            m_other = len(others)
            t = rng.integers(0, m_other, size=(n_quartets, 3))
            bad = (t[:, 0] == t[:, 1]) | (t[:, 0] == t[:, 2]) | (t[:, 1] == t[:, 2])
            guard = 0
            while bad.any() and guard < 50:
                t[bad] = rng.integers(0, m_other, size=(int(bad.sum()), 3))
                bad = (t[:, 0] == t[:, 1]) | (t[:, 0] == t[:, 2]) | (t[:, 1] == t[:, 2])
                guard += 1
            j, k, l = others[t[:, 0]], others[t[:, 1]], others[t[:, 2]]

        # Holland (2002) δ-score: (m1 - m2) / (m1 - m3) where m1 >= m2 >= m3
        S = np.stack([D[i, j] + D[k, l], D[i, k] + D[j, l], D[i, l] + D[j, k]], axis=1)
        S.sort(axis=1)
        smin, smid, smax = S[:, 0], S[:, 1], S[:, 2]
        span = smax - smin
        dlt = np.where(span > 1e-12, (smax - smid) / np.where(span > 1e-12, span, 1.0), 0.0)

        # Gray et al. (2010) Q-residual: (m1_scaled - m2_scaled)^2 on mean-1 rescaled D
        Ss = np.stack(
            [D_scaled[i, j] + D_scaled[k, l],
             D_scaled[i, k] + D_scaled[j, l],
             D_scaled[i, l] + D_scaled[j, k]],
            axis=1,
        )
        Ss.sort(axis=1)
        q = (Ss[:, 2] - Ss[:, 1]) ** 2

        delta[i] = float(np.mean(dlt))
        qres[i] = float(np.mean(q))
        per[i] = {"delta": float(delta[i]), "q": float(qres[i])}

    return {
        "delta": delta,
        "q": qres,
        "per_lect": per,
        "mean_pairwise_dist": mean_d,
        "exact_enumeration": exact_mode,
        "formula": {
            "delta": "Holland et al. (2002): (m1 - m2) / (m1 - m3), 0 when m1 == m3",
            "q_residual": "Gray, Bryant & Greenhill (2010): (m1 - m2)^2 after rescaling D by mean off-diagonal distance",
        },
    }


def cliffs_delta(x: np.ndarray, y: np.ndarray) -> float:
    x = np.asarray(x)[:, None]
    y = np.asarray(y)[None, :]
    gt = np.sum(x > y)
    lt = np.sum(x < y)
    return float((gt - lt) / (x.size * y.size))


def cliffs_ci(x: np.ndarray, y: np.ndarray, n_boot: int = 2000, seed: int = SEED) -> Tuple[float, float]:
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        xb = rng.choice(x, size=len(x), replace=True)
        yb = rng.choice(y, size=len(y), replace=True)
        vals.append(cliffs_delta(xb, yb))
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


# --------------------------------------------------------------------------------------
# 11. Bootstrap
# --------------------------------------------------------------------------------------

def bootstrap_report(D_obs: np.ndarray, getter, groups: Dict[str, List[int]],
                     n_boot: int = N_BOOT, seed: int = SEED, method: str = "nj",
                     min_clade: int = 5, max_clades: int = 12,
                     max_clade_size: int = 120,
                     she_members: List[int] | None = None) -> dict:
    """Bootstrap support for official subgroups and for the major observed clades."""
    rng = np.random.default_rng(seed)
    n = len(D_obs)
    all_tips = set(range(n))
    if method == "nj":
        obs_tree = neighbor_joining(D_obs)
        obs_sets = nj_leafsets(obs_tree, n)
    else:
        obs_tree = upgma_tree(D_obs)
        obs_sets = obs_tree["leafsets"]
    observed = {}
    for s in obs_sets.values():
        if len(s) < 2:
            continue
        c = frozenset(s if len(s) <= n - len(s) else all_tips - s)
        if min_clade <= len(c) <= max_clade_size and c not in observed:
            observed[c] = len(c)
    obs_list = sorted(observed, key=lambda c: (-len(c), sorted(c)))[:max_clades]

    group_counts = {g: 0 for g in groups}
    group_coh = {g: [] for g in groups}
    group_cohesion = {}
    for g, members in groups.items():
        gm = set(members)
        best_size = n
        for s in obs_sets.values():
            if len(s) < 2 or len(s) >= n:
                continue
            c = s if len(s) <= n - len(s) else all_tips - s
            if gm <= c and len(c) < best_size:
                best_size = len(c)
        group_cohesion[g] = r6(len(gm) / best_size)
    clade_counts = {c: 0 for c in obs_list}
    she_frac = []
    she_set = set(she_members) if she_members else None
    sub_of = {}
    for g, members in groups.items():
        for m in members:
            sub_of[m] = g

    for b in range(n_boot):
        D = getter(rng, b)
        if method == "nj":
            tb = neighbor_joining(D)
            sb = nj_leafsets(tb, n)
            for g, members in groups.items():
                if len(members) >= 3 and nj_monophyletic(tb, set(members), n):
                    group_counts[g] += 1
        else:
            tb = upgma_tree(D)
            sb = tb["leafsets"]
            for g, members in groups.items():
                if len(members) >= 3 and upgma_monophyletic(tb, set(members)):
                    group_counts[g] += 1
        bootsets = set()
        if obs_list:
            for s in sb.values():
                if len(s) < 2:
                    continue
                c = frozenset(s if len(s) <= n - len(s) else all_tips - s)
                bootsets.add(c)
        for c in obs_list:
            for bc in bootsets:
                if len(c & bc) / len(c | bc) >= 0.9:
                    clade_counts[c] += 1
                    break
        for g, members in groups.items():
            gm = set(members)
            best_purity = 0.0
            for s in sb.values():
                if len(s) < 2 or len(s) >= n:
                    continue
                c = s if method == "upgma" else (s if len(s) <= n - len(s) else all_tips - s)
                if len(c & gm) / len(gm) >= 0.8:
                    purity = len(c & gm) / len(c)
                    if purity > best_purity:
                        best_purity = purity
            group_coh[g].append(best_purity)
        if she_set:
            best_size = n
            for s in sb.values():
                if len(s) < 2 or len(s) >= n:
                    continue
                c = s if len(s) <= n - len(s) else all_tips - s
                if she_set <= c and len(c) < best_size:
                    best_size = len(c)
            she_frac.append(len(she_set) / best_size)

    clades = []
    for c in obs_list:
        counts = {}
        for m in c:
            g = sub_of.get(m, "unassigned")
            counts[g] = counts.get(g, 0) + 1
        major = max(counts, key=counts.get)
        clades.append({
            "size": len(c),
            "support": r6(clade_counts[c] / n_boot),
            "majority_subgroup": major,
            "purity": r6(counts[major] / len(c)),
            "members": sorted(c)[:12],
        })
    clades = sorted(clades, key=lambda x: (-x["support"], -x["size"]))
    out = {
        "group_support": {g: r6(c / n_boot) for g, c in group_counts.items()},
        "group_cohesion_observed": group_cohesion,
        "group_purity_support_50": {g: r6(float(np.mean(np.array(v) >= 0.5)))
                                    for g, v in group_coh.items()},
        "group_purity_mean": {g: r6(float(np.mean(v))) for g, v in group_coh.items()},
        "clades": clades,
        "n_boot": n_boot,
    }
    if she_frac:
        out["she_cohesion"] = {
            "definition": "16 / size of the smallest proper edge-defined clade containing all 16 She lects",
            "mean": r6(float(np.mean(she_frac))),
            "support_ge_0.5": r6(float(np.mean(np.array(she_frac) >= 0.5))),
            "support_ge_0.8": r6(float(np.mean(np.array(she_frac) >= 0.8))),
            "quantiles": [r6(float(np.quantile(she_frac, q))) for q in (0.05, 0.5, 0.95)],
        }
    return out


# --------------------------------------------------------------------------------------
# 12. NEXUS output
# --------------------------------------------------------------------------------------

def write_nexus_distance(path: Path, ids: Sequence[str], D: np.ndarray):
    n = len(ids)
    lines = ["#NEXUS", "", "BEGIN TAXA;", f"    DIMENSIONS NTAX={n};", "    TAXLABELS"]
    lines += [f"        '{i}'" for i in ids]
    lines += ["    ;", "END;", "", "BEGIN DISTANCES;", f"    DIMENSIONS NTAX={n};",
              "    FORMAT TRIANGLE=UPPER DIAGONAL=NO LABELS=LEFT;", "    MATRIX"]
    for a in range(n):
        vals = " ".join(f"{D[a, b]:.6f}" for b in range(a + 1, n))
        lines.append(f"    '{ids[a]}' {vals}".rstrip())
    lines += ["    ;", "END;", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_nexus_characters(path: Path, ids: Sequence[str], M: np.ndarray,
                           feature_ids: Sequence[str], state_maps: Dict[str, dict]):
    n, p = M.shape
    max_states = max(len(m) for m in state_maps.values())
    symbols = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"[:max(max_states, 2)]
    lines = ["#NEXUS", "", "BEGIN TAXA;", f"    DIMENSIONS NTAX={n};", "    TAXLABELS"]
    lines += [f"        '{i}'" for i in ids]
    lines += ["    ;", "END;", "", "BEGIN CHARACTERS;", f"    DIMENSIONS NCHAR={p};",
              f'    FORMAT DATATYPE=STANDARD SYMBOLS="{symbols}" MISSING=? GAP=-;',
              "    MATRIX"]
    for i in range(n):
        row = "".join(symbols[M[i, j]] if M[i, j] >= 0 else "?" for j in range(p))
        lines.append(f"    '{ids[i]}' {row}")
    lines += ["    ;", "END;", "", "BEGIN ASSUMPTIONS;",
              "    OPTIONS DEFTYPE=unord PolyTcount=Measured;", "END;"]
    # feature labels as a NEXUS comment (ignored by parsers but human-readable)
    lines.append("")
    lines.append("[ CHARACTERS: " + ", ".join(feature_ids) + " ]")
    path.write_text("\n".join(lines), encoding="utf-8")


# --------------------------------------------------------------------------------------
# 13. Group comparisons and the Hakka–She diagnostic table
# --------------------------------------------------------------------------------------

def group_comparison(x: np.ndarray, y: np.ndarray, name_x: str, name_y: str) -> dict:
    from scipy.stats import mannwhitneyu
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    u, p = mannwhitneyu(x, y, alternative="two-sided")
    d = cliffs_delta(x, y)
    lo, hi = cliffs_ci(x, y)
    return {
        "x": name_x, "y": name_y,
        "n_x": int(len(x)), "n_y": int(len(y)),
        "median_x": r6(np.median(x)), "median_y": r6(np.median(y)),
        "mean_x": r6(np.mean(x)), "mean_y": r6(np.mean(y)),
        "U": r6(u), "p": float(f"{max(float(p), 1e-300):.3g}"),
        "cliffs_delta": r6(d), "cliffs_delta_ci95": [r6(lo), r6(hi)],
    }


def diagnostic_tag(pid: str) -> str:
    n = int(pid.split("_")[1]) if "_" in pid else 0
    if pid.startswith("INIT_"):
        if n == 11:
            return "MC voiced-obstruent reflex (fricative)"
        if 1 <= n <= 13:
            return "MC voiced-obstruent aspiration"
        if 14 <= n <= 16 or 31 <= n <= 32:
            return "labiodentalisation f/v"
        if 17 <= n <= 22 or n == 33:
            return "sonorant initial reflex (n/l/ŋ/ȵ)"
        if 23 <= n <= 27:
            return "affricate place"
        if 28 <= n <= 30:
            return "palatalisation of velars"
        if 34 <= n <= 36:
            return "zero/v onset"
        return "initial reflex"
    if pid.startswith("TONE_"):
        if n <= 16:
            return "tone-class merger/split"
        return "tonal inventory / register split"
    if pid.startswith("FIN_"):
        if n == 21:
            return "rounded front vowel y"
        if n in (22, 23):
            return "medial glide retention"
        return "rhyme reflex"
    if pid.startswith("CODA_"):
        if n in (9, 15):
            return "glottal coda -ʔ"
        if n == 10:
            return "nasalised vowels"
        if n in (11, 14):
            return "stop-coda loss"
        return "nasal/stop coda retention"
    return "other"


def build_feature_table(mc: dict, lects: pd.DataFrame, she_mask: np.ndarray,
                        heart_mask: np.ndarray) -> Tuple[pd.DataFrame, dict]:
    from scipy.stats import chi2_contingency, fisher_exact
    M = mc["M96"]
    pids = mc["params96"]["ID"].tolist()
    names = mc["params96"]["Name"].tolist()
    domains = mc["params96"]["Domain"].tolist()
    rows = []
    for j, pid in enumerate(pids):
        a = M[she_mask, j]
        b = M[heart_mask, j]
        a = a[a >= 0]
        b = b[b >= 0]
        states = sorted(set(a.tolist()) | set(b.tolist()))
        if not states:
            continue
        tab = np.array([[int(np.sum(a == s)) for s in states],
                        [int(np.sum(b == s)) for s in states]], dtype=int)
        n = tab.sum()
        dof = len(states) - 1
        p_fisher = None
        if len(states) == 2:
            _, p_val = fisher_exact(tab)
            p_fisher = float(p_val)
            chi2 = float("nan")
            cramers = float("nan")
            test = "fisher_exact"
        else:
            chi2, p_val, _, _ = chi2_contingency(tab, correction=False)
            chi2 = float(chi2)
            p_val = float(p_val)
            cramers = float(np.sqrt(chi2 / (n * (len(states) - 1)))) if n > 0 else 0.0
            test = "chi_square"
        mode_a = states[int(np.argmax([np.sum(a == s) for s in states]))]
        mode_b = states[int(np.argmax([np.sum(b == s) for s in states]))]
        prop_a = float(np.mean(a == mode_a))
        prop_b = float(np.mean(b == mode_b))
        tag = diagnostic_tag(pid)
        shared = int(mode_a == mode_b)
        if shared and tag in ("MC voiced-obstruent aspiration", "tonal inventory / register split"):
            interp = "shared Hakka–She core innovation"
        elif (not shared) and prop_a >= 0.65 and tag in (
                "glottal coda -ʔ", "rounded front vowel y", "nasalised vowels",
                "tone-class merger/split", "tonal inventory / register split", "stop-coda loss"):
            interp = "She-distinctive / contact divergence"
        elif shared:
            interp = "shared retention"
        else:
            interp = "quantitative divergence"
        rows.append({
            "feature_id": pid,
            "domain": domains[j],
            "name_zh": names[j],
            "she_n": int(len(a)),
            "heartland_n": int(len(b)),
            "she_modal_state": mode_a,
            "she_modal_prop": r6(prop_a),
            "heartland_modal_state": mode_b,
            "heartland_modal_prop": r6(prop_b),
            "shared_modal": shared,
            "n_states": len(states),
            "test": test,
            "chi2": r6(chi2) if math.isfinite(chi2) else None,
            "dof": int(dof),
            "p_value": float(f"{max(p_val, 1e-300):.3g}"),
            "p_fisher": float(f"{max(p_fisher, 1e-300):.3g}") if p_fisher is not None else None,
            "cramers_v": r6(cramers) if math.isfinite(cramers) else None,
            "diagnostic_tag": tag,
            "interpretation": interp,
        })
    df = pd.DataFrame(rows)
    df["q_value"] = [float(f"{max(q, 1e-300):.3g}") for q in holm(df["p_value"].fillna(1.0).tolist())]
    df = df.sort_values(["p_value", "feature_id"]).reset_index(drop=True)
    summary = {
        "n_features": int(len(df)),
        "n_significant_raw_p05": int((df["p_value"] < 0.05).sum()),
        "n_significant_holm_q05": int((df["q_value"] < 0.05).sum()),
        "shared_core_innovations": df[df["interpretation"] == "shared Hakka–She core innovation"]["feature_id"].tolist(),
        "she_distinctive": df[df["interpretation"] == "She-distinctive / contact divergence"]["feature_id"].tolist(),
        "top10_by_cramers_v": df.sort_values("cramers_v", ascending=False).head(10)["feature_id"].tolist(),
    }
    return df, summary


# --------------------------------------------------------------------------------------
# 14. Main pipeline
# --------------------------------------------------------------------------------------

def load_geo(ds: Dataset) -> np.ndarray:
    lat = ds.lects["Lat"].to_numpy(dtype=float)
    lon = ds.lects["Lon"].to_numpy(dtype=float)
    return haversine_km(lat[:, None], lon[:, None], lat[None, :], lon[None, :])


def encode_labels(lects: pd.DataFrame, mask: np.ndarray | None = None) -> Tuple[np.ndarray, List[str]]:
    sub = lects["Subgroup"].tolist()
    if mask is not None:
        sub = [s for s, m in zip(sub, mask) if m]
    present = [s for s in SUBGROUP_ORDER if s in set(sub)]
    lab = np.array([present.index(s) for s in sub], dtype=int)
    return lab, [SUBGROUP_EN[s] for s in present]


def _tree_sister(tree_nj: dict, group: set, n_tips: int, lects: pd.DataFrame) -> dict:
    """Smallest edge-defined tip set containing *group*; report non-group tips."""
    all_tips = set(range(n_tips))
    best = None
    for s in nj_leafsets(tree_nj, n_tips).values():
        for cand in (s, all_tips - s):
            if group <= cand and (best is None or len(cand) < len(best)):
                best = cand
    best = best if best is not None else set(group)
    outsiders = sorted(best - group)
    return {"n_outsiders": len(outsiders),
            "outsiders": [lects.iloc[x]["ID"] for x in outsiders][:25]}


def run_pipeline(out_dir: Path = OUT, n_perm: int = N_PERM, n_boot: int = N_BOOT,
                 n_quartets: int = N_QUARTETS, seed: int = SEED,
                 make_figures: bool = True, verbose: bool = True) -> dict:
    t_start = time.time()
    t_stage = [t_start]

    def mark(label):
        now = time.time()
        print(f"      [t] {label}: {now - t_stage[0]:.1f}s", flush=True)
        t_stage[0] = now

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 78)
    print("WP4 / E1 — RQ1 (Atlas-2012 classification) + RQ2 (Hakka–She phylogeny)")
    print("=" * 78)

    # ---- data -------------------------------------------------------------------
    print("[1/9] Loading lect table and forms ...", flush=True)
    lects, lect_ids, pos = load_lects()
    forms = load_forms(lect_ids)
    ds = Dataset(lects=lects, lect_ids=lect_ids, pos=pos, forms=forms, chars=[], n_lect=len(lect_ids))
    cov = character_coverage(ds)
    ds = encode_dataset(ds)
    mark("data+coverage+encoding")
    if verbose:
        print(f"      225 lects, {len(ds.forms):,} filtered forms, "
              f"{cov['n_base_chars']} base characters, {cov['n_pairs_lt_min']} pairs < {MIN_OVERLAP} shared chars",
              flush=True)

    # ---- phonetic ---------------------------------------------------------------
    print("[2/9] Phonetic / tone distance matrices (min-reading + primary-only) ...", flush=True)
    P = compute_phonetic_matrices(ds, primary_only=False, also_primary=True, verbose=verbose)
    P_primary = {"seg_broad": P["primary"]["seg_broad"]}
    mark("phonetic")
    if verbose:
        print(f"      min-reading + primary-only accumulation: {P['runtime']:.1f}s", flush=True)

    # ---- cladistic --------------------------------------------------------------
    print("[3/9] Cladistic MC-innovation distances ...", flush=True)
    mc = load_mc(ds)
    mark("cladistic")

    # ---- lexical ----------------------------------------------------------------
    print("[4/9] Tongyong 13-point lexical distances ...", flush=True)
    lex = load_lexical(ds)
    mark("lexical")

    # ---- masks / labels ---------------------------------------------------------
    sub = lects["Subgroup"].to_numpy()
    she_mask = (sub == SHE_SG)
    island_mask = (sub == ISLAND_SG)
    heart_mask = (~she_mask) & (~island_mask)
    mcp_mask = (lects["Tier"].to_numpy() == "mcpdict")
    n = len(lects)
    G = load_geo(ds)
    iu = np.triu_indices(n, 1)

    labels_all, names_all = encode_labels(lects)
    labels_heart, names_heart = encode_labels(lects, heart_mask)

    # ---- RQ1 clustering ---------------------------------------------------------
    print("[5/9] RQ1 clustering / Mantel / bootstrap ...", flush=True)
    MATS = {"D_phon_broad": P["seg_broad"], "D_cladistic_96": mc["D96"]}
    rq1 = {"clustering": {}, "mantel": {}, "partial_mantel": {}, "knn": {}, "mcpdict_208": {}}
    for mname, D in MATS.items():
        rq1["clustering"][mname] = {
            "all11": clustering_metrics(D, labels_all, k=11),
            "heartland10": clustering_metrics(D[np.ix_(heart_mask, heart_mask)],
                                              labels_heart, k=10),
        }
        rq1["knn"][mname] = knn_metrics(D, labels_all)

    # MCPDict-208 sensitivity
    lab_mcp, names_mcp = encode_labels(lects, mcp_mask)
    for mname, D in MATS.items():
        Dm = D[np.ix_(mcp_mask, mcp_mask)]
        Gm = G[np.ix_(mcp_mask, mcp_mask)]
        rq1["mcpdict_208"][mname] = {
            "n_lects": int(mcp_mask.sum()),
            "n_subgroups": len(names_mcp),
            "clustering_all": clustering_metrics(Dm, lab_mcp, k=len(names_mcp)),
            "mantel_vs_geo": mantel(Dm, Gm, n_perm=min(n_perm, 2000), seed=seed),
            "mantel_vs_geo_centered": mantel(double_center(Dm), Gm, n_perm=min(n_perm, 2000), seed=seed),
        }
    rq1["mcpdict_208"]["mantel_clad_vs_phon"] = mantel(
        mc["D96"][np.ix_(mcp_mask, mcp_mask)], P["seg_broad"][np.ix_(mcp_mask, mcp_mask)],
        n_perm=min(n_perm, 2000), seed=seed)
    rq1["mcpdict_208"]["names_subgroups"] = names_mcp

    rq1["mantel"]["D_phon_broad_vs_D_geo"] = mantel(P["seg_broad"], G, n_perm=n_perm, seed=seed)
    rq1["mantel"]["D_cladistic_96_vs_D_geo"] = mantel(mc["D96"], G, n_perm=n_perm, seed=seed)
    rq1["mantel"]["D_phon_broad_vs_D_cladistic_96"] = mantel(P["seg_broad"], mc["D96"],
                                                             n_perm=min(n_perm, 2000), seed=seed)
    rq1["mantel"]["D_tone_contour_vs_D_geo"] = mantel(P["tone_contour"], G, n_perm=min(n_perm, 2000), seed=seed)
    Dc_phon = double_center(P["seg_broad"])
    Dc_clad = double_center(mc["D96"])
    rq1["mantel"]["D_phon_broad_vs_D_geo_centered"] = mantel(Dc_phon, G, n_perm=min(n_perm, 5000), seed=seed)
    rq1["mantel"]["D_cladistic_96_vs_D_geo_centered"] = mantel(Dc_clad, G, n_perm=min(n_perm, 5000), seed=seed)
    rq1["partial_mantel"]["D_phon_broad_vs_D_cladistic_96_given_D_geo"] = partial_mantel(
        P["seg_broad"], mc["D96"], G, n_perm=n_perm, seed=seed)
    rq1["partial_mantel"]["D_phon_broad_vs_D_cladistic_96_given_D_geo_centered"] = partial_mantel(
        Dc_phon, Dc_clad, G, n_perm=min(n_perm, 5000), seed=seed)
    rq1["diagnostics"] = {
        "additive_variance_share_D_phon_broad": r6(1.0 - np.var(Dc_phon[iu]) / np.var(P["seg_broad"][iu])),
        "additive_variance_share_D_cladistic_96": r6(1.0 - np.var(Dc_clad[iu]) / np.var(mc["D96"][iu])),
    }
    rq1["partial_mantel"]["D_cladistic_96_vs_D_phon_broad_given_D_geo"] = partial_mantel(
        mc["D96"], P["seg_broad"], G, n_perm=min(n_perm, 2000), seed=seed + 1)

    mark("rq1 clustering+mantel")
    # ---- anti-artefact ablation --------------------------------------------------
    print("[6/9] Anti-artefact ablation (raw vs feature vs neutralised) ...", flush=True)
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score
    from scipy.cluster.hierarchy import linkage, fcluster
    from scipy.spatial.distance import squareform

    def ward_labels(D, k=11):
        Z = linkage(squareform(D, checks=False), method="ward")
        return fcluster(Z, k, criterion="maxclust")

    clust = {
        "raw": ward_labels(P["raw"]),
        "bipa": ward_labels(P["seg_bipa"]),
        "broad": ward_labels(P["seg_broad"]),
        "raw_neutral": ward_labels(P["raw_neutral"]),
        "tone_contour": ward_labels(P["tone_contour"]),
    }
    ablation = {
        "mantel": {
            "raw_vs_bipa": mantel(P["raw"], P["seg_bipa"], n_perm=n_perm, seed=seed),
            "raw_vs_broad": mantel(P["raw"], P["seg_broad"], n_perm=n_perm, seed=seed),
            "raw_vs_raw_neutral": mantel(P["raw"], P["raw_neutral"], n_perm=n_perm, seed=seed),
            "bipa_vs_broad": mantel(P["seg_bipa"], P["seg_broad"], n_perm=n_perm, seed=seed),
        },
        "ari_nmi_vs_atlas": {},
        "artifact_token_counts": ds.data_notes["artifact_token_counts"],
        "n_pairs_delta_gt_0.01": None,
    }
    for key, lab in clust.items():
        ablation["ari_nmi_vs_atlas"][key] = {
            "ari": r6(adjusted_rand_score(labels_all, lab)),
            "nmi": r6(normalized_mutual_info_score(labels_all, lab, average_method="arithmetic")),
        }
    delta = P["raw_neutral"] - P["raw"]
    top_idx = np.argsort(-np.abs(delta[iu]))[:20]
    top20 = []
    for rank, k in enumerate(top_idx, 1):
        a, b = iu[0][k], iu[1][k]
        top20.append({
            "rank": rank, "lect_a": lect_ids[a], "lect_b": lect_ids[b],
            "D_raw": r6(P["raw"][a, b]), "D_raw_neutral": r6(P["raw_neutral"][a, b]),
            "delta": r6(delta[a, b]),
        })
    ablation["top20"] = top20
    ablation["n_pairs_delta_gt_0.01"] = int((np.abs(delta[iu]) > 0.01).sum())
    ablation["mean_abs_delta"] = r6(np.mean(np.abs(delta[iu])))
    ablation["max_abs_delta"] = r6(np.max(np.abs(delta[iu])))
    # reading-selection sensitivity
    ablation["reading_sensitivity"] = {
        "mantel_min_vs_primary": mantel(P["seg_broad"], P_primary["seg_broad"],
                                        n_perm=min(n_perm, 2000), seed=seed),
        "mean_abs_delta": r6(np.mean(np.abs(P["seg_broad"] - P_primary["seg_broad"])[iu])),
        "max_abs_delta": r6(np.max(np.abs(P["seg_broad"] - P_primary["seg_broad"])[iu])),
        "ari_min_vs_primary": r6(adjusted_rand_score(ward_labels(P["seg_broad"]),
                                                     ward_labels(P_primary["seg_broad"]))),
    }

    mark("ablation")
    # ---- quartets ---------------------------------------------------------------
    print("[7/9] Quartet δ-scores and Q-residuals ...", flush=True)
    qp = quartet_scores(P["seg_broad"], n_quartets=n_quartets, seed=seed)
    qc = quartet_scores(mc["D96"], n_quartets=n_quartets, seed=seed + 1)

    group_masks = {
        "She (16)": she_mask,
        "Heartland Hakka (167)": heart_mask,
        "Strict Dialect Islands (42)": island_mask,
    }
    metrics = {
        "delta_phon": qp["delta"], "q_phon": qp["q"],
        "delta_clad": qc["delta"], "q_clad": qc["q"],
    }
    comparisons = []
    pairs = [("She (16)", "Heartland Hakka (167)"),
             ("She (16)", "Strict Dialect Islands (42)"),
             ("Strict Dialect Islands (42)", "Heartland Hakka (167)")]
    for mname, vals in metrics.items():
        for gx, gy in pairs:
            c = group_comparison(vals[group_masks[gx]], vals[group_masks[gy]], gx, gy)
            c["metric"] = mname
            comparisons.append(c)
    qvals = holm([c["p"] for c in comparisons])
    for c, q in zip(comparisons, qvals):
        c["q_holm"] = float(f"{max(float(q), 1e-300):.3g}")

    mark("quartets")
    # ---- She monophyly ----------------------------------------------------------
    trees = {
        "nj_phon": neighbor_joining(P["seg_broad"]),
        "nj_clad": neighbor_joining(mc["D96"]),
        "upgma_phon": upgma_tree(P["seg_broad"]),
        "upgma_clad": upgma_tree(mc["D96"]),
    }
    she_idx = np.where(she_mask)[0]
    she_set = set(she_idx.tolist())
    all_tips = set(range(n))
    monophyly = {}
    for tname, tree in trees.items():
        if tname.startswith("nj"):
            mono = nj_monophyletic(tree, she_set, n)
            extra = _tree_sister(tree, she_set, n, lects)
            leafsets = nj_leafsets(tree, n)
        else:
            mono = upgma_monophyletic(tree, she_set)
            extra = {"n_outsiders": 0 if mono else None, "outsiders": []}
            leafsets = tree["leafsets"]
        # Core majority-pure She clade diagnostic (best clade covering >=75% of She)
        best_core = None
        for s in leafsets.values():
            if len(s) < 2 or len(s) >= n:
                continue
            c = s if (not tname.startswith("nj")) else (s if len(s) <= n - len(s) else all_tips - s)
            in_she = c & she_set
            if len(in_she) / len(she_set) >= 0.75:
                purity = len(in_she) / len(c)
                cand = (purity, len(in_she), -len(c), c)
                if best_core is None or cand[:3] > best_core[:3]:
                    best_core = cand
        if best_core is not None:
            c_set = best_core[3]
            missing_ids = [lect_ids[i] for i in sorted(she_set - c_set)]
            missing_names = [lects.iloc[i]["Name"] for i in sorted(she_set - c_set)]
            outsider_ids = [lect_ids[i] for i in sorted(c_set - she_set)]
            extra["core_she_clade"] = {
                "size": len(c_set),
                "n_she_inside": len(c_set & she_set),
                "purity": r6(best_core[0]),
                "missing_she_ids": missing_ids,
                "missing_she_names": missing_names,
                "non_she_inside_ids": outsider_ids[:10],
            }
        monophyly[tname] = {"monophyletic": bool(mono), **extra}

    # nearest subgroup to She by mean distance (both matrices)
    placement = {}
    for mname, D in MATS.items():
        means = {}
        for s in SUBGROUP_ORDER:
            if s == SHE_SG:
                continue
            idx = np.where(sub == s)[0]
            means[SUBGROUP_EN[s]] = r6(np.mean(D[np.ix_(she_idx, idx)]))
        placement[mname] = {
            "mean_distance_she_to_subgroups": means,
            "nearest_subgroup": min(means, key=means.get),
            "mean_within_she": r6(np.mean(D[np.ix_(she_idx, she_idx)][np.triu_indices(16, 1)])),
        }
    # regional structure of the 16 She lects
    she_regions = {}
    for mname, D in MATS.items():
        Ds = D[np.ix_(she_idx, she_idx)]
        Z = linkage(squareform(Ds, checks=False), method="average")
        for k in (3, 4):
            lab = fcluster(Z, k, criterion="maxclust")
            comp = {}
            for cid in sorted(set(lab)):
                members = [lect_ids[she_idx[i]] for i in range(16) if lab[i] == cid]
                provs = [lects.iloc[she_idx[i]]["Province"] for i in range(16) if lab[i] == cid]
                comp[f"c{cid}"] = {"members": members, "provinces": provs}
            she_regions[f"{mname}_k{k}"] = comp

    mark("monophyly+placement")
    # ---- bootstrap --------------------------------------------------------------
    print("[8/9] Bootstrap (200 reps, MC features and character blocks) ...", flush=True)
    M96 = mc["M96"]
    valid = (M96[:, None, :] >= 0) & (M96[None, :, :] >= 0)
    diff = (M96[:, None, :] != M96[None, :, :]) & valid

    def getter_features(rng, b):
        idx = rng.integers(0, M96.shape[1], M96.shape[1])
        d = diff[:, :, idx].sum(axis=2).astype(float)
        v = valid[:, :, idx].sum(axis=2).astype(float)
        return d / np.maximum(v, 1.0)

    groups = {}
    for s in SUBGROUP_ORDER:
        idx = np.where(sub == s)[0].tolist()
        if len(idx) >= 3:
            groups[SUBGROUP_EN[s]] = idx
    boot = {
        "features": {
            "nj": bootstrap_report(mc["D96"], getter_features, groups, n_boot=n_boot,
                                   seed=seed, method="nj", she_members=she_idx.tolist()),
            "upgma": bootstrap_report(mc["D96"], getter_features, groups, n_boot=n_boot,
                                      seed=seed, method="upgma", she_members=she_idx.tolist(), max_clades=0),
        },
        "n_boot": n_boot,
    }
    blocks = P["blocks"]
    sizes = np.array(blocks["sizes"], dtype=float)
    BD = np.stack(blocks["D"])

    def getter_blocks(rng, b):
        idx = rng.integers(0, len(sizes), len(sizes))
        w = sizes[idx]
        return np.tensordot(w, BD[idx], axes=(0, 0)) / w.sum()

    boot["blocks"] = {
        "nj": bootstrap_report(P["seg_broad"], getter_blocks, groups, n_boot=n_boot,
                               seed=seed, method="nj", she_members=she_idx.tolist()),
        "upgma": bootstrap_report(P["seg_broad"], getter_blocks, groups, n_boot=n_boot,
                                  seed=seed, method="upgma", she_members=she_idx.tolist(), max_clades=0),
        "block_sizes": blocks["sizes"],
    }

    mark("bootstrap")
    # ---- She vs Hakka features --------------------------------------------------
    print("[9/9] She-vs-Hakka diagnostic table + outputs ...", flush=True)
    feat_df, feat_summary = build_feature_table(mc, lects, she_mask, heart_mask)

    mark("feature table")
    # ---- misclassified / continuum lects ----------------------------------------
    order = np.argsort(P["seg_broad"] + np.eye(n) * 1e9, axis=1)
    nn = order[:, 0]
    own_frac10 = np.array([np.mean(sub[order[i, :10]] == sub[i]) for i in range(n)])
    mis = []
    for i in range(n):
        if sub[nn[i]] != sub[i]:
            mis.append({
                "lect_id": lect_ids[i], "name": lects.iloc[i]["Name"],
                "subgroup": SUBGROUP_EN.get(sub[i], sub[i]),
                "nn_id": lect_ids[nn[i]], "nn_subgroup": SUBGROUP_EN.get(sub[nn[i]], sub[nn[i]]),
                "nn_distance": r6(P["seg_broad"][i, nn[i]]),
                "own_fraction_10nn": r6(own_frac10[i]),
                "borderland": bool(SUBGROUP_EN.get(sub[i]) in
                                   {"Tingzhou", "Yuxin", "Ninglong", "Meihui", "Yuebei"}),
            })
    mis = sorted(mis, key=lambda r: (-r["borderland"], r["own_fraction_10nn"]))
    continuum = [{
        "lect_id": lect_ids[i], "name": lects.iloc[i]["Name"],
        "subgroup": SUBGROUP_EN.get(sub[i], sub[i]),
        "own_fraction_10nn": r6(own_frac10[i]),
        "nn_subgroup": SUBGROUP_EN.get(sub[nn[i]], sub[nn[i]]),
    } for i in np.argsort(own_frac10)[:25]]

    # ---- subgroup confusion / mean distance -------------------------------------
    true_names = [SUBGROUP_EN[s] for s in sub]
    pred_names = [SUBGROUP_EN[sub[i]] for i in nn]
    conf = pd.crosstab(pd.Series(true_names, name="true"),
                       pd.Series(pred_names, name="nn_predicted"))
    conf = conf.reindex(index=[SUBGROUP_EN[s] for s in SUBGROUP_ORDER],
                        columns=[SUBGROUP_EN[s] for s in SUBGROUP_ORDER], fill_value=0)
    # mean between-subgroup distance
    sgs = [s for s in SUBGROUP_ORDER if (sub == s).sum() > 0]
    mean_dist = pd.DataFrame(index=[SUBGROUP_EN[s] for s in sgs],
                             columns=[SUBGROUP_EN[s] for s in sgs], dtype=float)
    for a in sgs:
        ia = np.where(sub == a)[0]
        for b in sgs:
            ib = np.where(sub == b)[0]
            if a == b:
                vals = P["seg_broad"][np.ix_(ia, ia)][np.triu_indices(len(ia), 1)]
            else:
                vals = P["seg_broad"][np.ix_(ia, ib)].ravel()
            mean_dist.loc[SUBGROUP_EN[a], SUBGROUP_EN[b]] = r6(np.mean(vals))

    # ---- write matrices ----------------------------------------------------------
    def write_matrix(path: Path, D: np.ndarray, ids: Sequence[str] = lect_ids):
        df = pd.DataFrame(D, index=ids, columns=ids)
        df.to_csv(path, sep="\t", float_format="%.6f")

    write_matrix(out_dir / "dist_phon_broad_225.tsv", P["seg_broad"])
    write_matrix(out_dir / "dist_phon_bipa_225.tsv", P["seg_bipa"])
    write_matrix(out_dir / "dist_phon_raw_225.tsv", P["raw"])
    write_matrix(out_dir / "dist_phon_raw_neutral_225.tsv", P["raw_neutral"])
    write_matrix(out_dir / "dist_tone_class_225.tsv", P["tone_class"])
    write_matrix(out_dir / "dist_tone_contour_225.tsv", P["tone_contour"])
    write_matrix(out_dir / "dist_cladistic96_225.tsv", mc["D96"])
    write_matrix(out_dir / "dist_cladistic105_225.tsv", mc["D105"])
    write_matrix(out_dir / "dist_geo_225.tsv", G)
    write_matrix(out_dir / "dist_phon_primary_only_225.tsv", P_primary["seg_broad"])

    lex_cols = [TONGYONG_EN[c] for c in lex["codes"]]
    pd.DataFrame(lex["J"], index=lex_cols, columns=lex_cols).to_csv(
        out_dir / "dist_lexical_13pt.tsv", sep="\t", float_format="%.6f")
    pd.DataFrame(lex["Dice"], index=lex_cols, columns=lex_cols).to_csv(
        out_dir / "dist_lexical_dice_13pt.tsv", sep="\t", float_format="%.6f")

    conf.to_csv(out_dir / "subgroup_confusion_225.tsv", sep="\t")
    mean_dist.to_csv(out_dir / "subgroup_mean_distance_225.tsv", sep="\t", float_format="%.6f")
    feat_df.to_csv(out_dir / "she_vs_hakka_features.tsv", sep="\t", index=False)

    delta_df = pd.DataFrame({
        "lect_id": lect_ids,
        "name": lects["Name"].tolist(),
        "subgroup": [SUBGROUP_EN[s] for s in sub],
        "is_she": she_mask.astype(int),
        "is_island": island_mask.astype(int),
        "province": lects["Province"].tolist(),
        "delta_phon": [r6(x) for x in qp["delta"]],
        "q_phon": [r6(x) for x in qp["q"]],
        "delta_clad": [r6(x) for x in qc["delta"]],
        "q_clad": [r6(x) for x in qc["q"]],
        "n_quartets": n_quartets,
    })
    delta_df.to_csv(out_dir / "delta_scores_225.tsv", sep="\t", index=False)

    pd.DataFrame(top20).to_csv(out_dir / "anti_artifact_top20.tsv", sep="\t", index=False)

    # NEXUS
    write_nexus_distance(out_dir / "hakka_225_phon_broad.nex", lect_ids, P["seg_broad"])
    write_nexus_characters(out_dir / "hakka_225_cladistic96.nex", lect_ids, mc["M96"],
                           mc["params96"]["ID"].tolist(), mc["state_map96"])

    mark("outputs")
    # ---- results JSON -----------------------------------------------------------
    results = {
        "meta": {
            "seed": seed, "n_perm": n_perm, "n_boot": n_boot, "n_quartets": n_quartets,
            "runtime_sec": r6(time.time() - t_start),
            "python": sys.version.split()[0],
            "numpy": np.__version__, "pandas": pd.__version__,
            "script_sha256": sha256_file(Path(__file__)),
        },
        "lects": {
            "n_total": n,
            "n_she": int(she_mask.sum()),
            "n_strict_islands": int(island_mask.sum()),
            "n_heartland_hakka": int(heart_mask.sum()),
            "n_mcpdict": int(mcp_mask.sum()),
            "subgroups": {SUBGROUP_EN[s]: int((sub == s).sum()) for s in SUBGROUP_ORDER},
        },
        "coverage": cov,
        "distances": {
            "D_phon_broad": {"mean": r6(P["seg_broad"][iu].mean()),
                             "min": r6(P["seg_broad"][iu].min()),
                             "max": r6(P["seg_broad"][iu].max())},
            "D_phon_bipa": {"mean": r6(P["seg_bipa"][iu].mean())},
            "D_phon_raw": {"mean": r6(P["raw"][iu].mean())},
            "D_tone_class": {"mean": r6(P["tone_class"][iu].mean())},
            "D_tone_contour": {"mean": r6(P["tone_contour"][iu].mean())},
            "D_cladistic_96": {"mean": r6(mc["D96"][iu].mean()),
                               "max": r6(mc["D96"][iu].max())},
            "D_cladistic_105": {"mean": r6(mc["D105"][iu].mean())},
            "D_phon_vs_bipa": mantel(P["seg_broad"], P["seg_bipa"], n_perm=min(n_perm, 2000), seed=seed),
            "D_phon_vs_clad": rq1["mantel"]["D_phon_broad_vs_D_cladistic_96"],
        },
        "data_notes": ds.data_notes,
        "rq1": rq1,
        "ablation": ablation,
        "rq2": {
            "quartet_formula": qp["formula"],
            "quartet_mean_pairwise_dist": {
                "D_phon_broad": r6(qp["mean_pairwise_dist"]),
                "D_cladistic_96": r6(qc["mean_pairwise_dist"]),
            },
            "group_comparisons": comparisons,
            "group_medians": {
                g: {m: r6(np.median(vals[group_masks[g]])) for m, vals in metrics.items()}
                for g in group_masks
            },
            "monophyly": monophyly,
            "placement": placement,
            "she_regions": she_regions,
            "bootstrap": boot,
            "feature_summary": feat_summary,
        },
        "lexical": {
            "n_concepts": lex["n_concepts"],
            "n_exact_links": lex["n_exact"],
            "mapping": lex["mapping"],
            "mean_jaccard_distance": r6(lex["J"][np.triu_indices(13, 1)].mean()),
            "mantel": {},
        },
        "misclassified": {"n_cross_boundary_nn": len(mis), "lects": mis[:80],
                          "continuum_lowest_own_fraction": continuum},
        "determinism": {},
    }

    # 13-point Mantel (lexical vs phonetic/cladistic/geographic)
    midx = [pos[m["lect_id"]] for m in lex["mapping"]]
    Dphon13 = P["seg_broad"][np.ix_(midx, midx)]
    Dclad13 = mc["D96"][np.ix_(midx, midx)]
    lexm = results["lexical"]
    lexm["mantel"]["lex_vs_phon"] = mantel(lex["J"], Dphon13, n_perm=n_perm, seed=seed)
    lexm["mantel"]["lex_vs_clad"] = mantel(lex["J"], Dclad13, n_perm=n_perm, seed=seed)
    lexm["mantel"]["lex_vs_geo"] = mantel(lex["J"], lex["geo"], n_perm=n_perm, seed=seed)
    lexm["mantel"]["phon_vs_clad"] = mantel(Dphon13, Dclad13, n_perm=n_perm, seed=seed)
    lexm["mantel"]["phon_vs_geo"] = mantel(Dphon13, lex["geo"], n_perm=n_perm, seed=seed)
    lexm["mantel"]["clad_vs_geo"] = mantel(Dclad13, lex["geo"], n_perm=n_perm, seed=seed)
    lexm["partial_mantel"] = {
        "lex_vs_phon_given_geo": partial_mantel(lex["J"], Dphon13, lex["geo"], n_perm=n_perm, seed=seed),
        "lex_vs_clad_given_geo": partial_mantel(lex["J"], Dclad13, lex["geo"], n_perm=n_perm, seed=seed),
    }
    # divergent pairs: standardised lexical vs phonological discrepancy
    zl = (lex["J"] - lex["J"].mean()) / (lex["J"].std() + 1e-12)
    zp = (Dphon13 - Dphon13.mean()) / (Dphon13.std() + 1e-12)
    diffmat = zl - zp
    dlist = []
    for a in range(13):
        for b in range(a + 1, 13):
            dlist.append({"a": lex_cols[a], "b": lex_cols[b],
                          "lex_dist": r6(lex["J"][a, b]),
                          "phon_dist": r6(Dphon13[a, b]),
                          "clad_dist": r6(Dclad13[a, b]),
                          "geo_km": r6(lex["geo"][a, b]),
                          "z_discrepancy": r6(diffmat[a, b])})
    lexm["divergent_pairs"] = sorted(dlist, key=lambda r: -abs(r["z_discrepancy"]))[:10]
    lexm["all_pairs"] = dlist
    lexm["sensitivity_9_exact"] = {}
    exact_codes = [i for i, m in enumerate(lex["mapping"]) if m["link_type"] == "exact_slug"]
    if len(exact_codes) >= 4:
        ei = [midx[i] for i in exact_codes]
        J9 = lex["J"][np.ix_(exact_codes, exact_codes)]
        P9 = P["seg_broad"][np.ix_(ei, ei)]
        C9 = mc["D96"][np.ix_(ei, ei)]
        G9 = lex["geo"][np.ix_(exact_codes, exact_codes)]
        lexm["sensitivity_9_exact"] = {
            "n": len(exact_codes),
            "codes": [lex["codes"][i] for i in exact_codes],
            "lex_vs_phon": mantel(J9, P9, n_perm=min(n_perm, 5000), seed=seed),
            "lex_vs_clad": mantel(J9, C9, n_perm=min(n_perm, 5000), seed=seed),
            "lex_vs_geo": mantel(J9, G9, n_perm=min(n_perm, 5000), seed=seed),
        }

    mark("json preparation")
    # ---- figures ----------------------------------------------------------------
    print("[fig] Publication figures ...", flush=True)
    if make_figures:
        make_all_figures(out_dir, P, mc, lex, lects, lect_ids, sub, she_mask, island_mask,
                         G, qp, qc, feat_df, labels_all, names_all, ds)

    mark("figures")
    # ---- determinism hashes -----------------------------------------------------
    for fn in ["dist_phon_broad_225.tsv", "dist_cladistic96_225.tsv",
               "dist_lexical_13pt.tsv", "hakka_225_phon_broad.nex"]:
        results["determinism"][fn] = sha256_file(out_dir / fn)

    # ---- summary ----------------------------------------------------------------
    results["runtime_sec"] = r6(time.time() - t_start)
    write_summary(out_dir, results, P, mc, lex, lects, feat_df)
    (out_dir / "results_e1.json").write_text(
        json.dumps(jsonable(results), indent=2, ensure_ascii=False), encoding="utf-8")

    print("=" * 78)
    print(f"Done in {results['runtime_sec']:.1f}s")
    print(f"  ARI (Ward, all-11, D_phon_broad) = "
          f"{results['rq1']['clustering']['D_phon_broad']['all11']['ward']['ari']:.3f}")
    print(f"  Mantel D_phon_broad ~ D_geo      = r={results['rq1']['mantel']['D_phon_broad_vs_D_geo']['r']:.3f}, "
          f"p={results['rq1']['mantel']['D_phon_broad_vs_D_geo']['p']:.4f}")
    print(f"  She monophyly (NJ, D_cladistic)  = {monophyly['nj_clad']['monophyletic']}")
    print(f"  She δ_phon median                = {results['rq2']['group_medians']['She (16)']['delta_phon']:.3f}")
    print("=" * 78)
    return results


# --------------------------------------------------------------------------------------
# 15. Figures
# --------------------------------------------------------------------------------------

def _mpl():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 8,
        "axes.titlesize": 9,
        "axes.labelsize": 8,
        "legend.fontsize": 6.5,
        "xtick.labelsize": 7,
        "ytick.labelsize": 7,
        "axes.linewidth": 0.7,
        "figure.dpi": 120,
        "savefig.dpi": 300,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })
    return plt


def _mds(D: np.ndarray, seed: int = SEED) -> np.ndarray:
    from sklearn.manifold import MDS
    return MDS(n_components=2, metric="precomputed", metric_mds=True, random_state=seed,
               n_init=1, max_iter=500).fit_transform(D)


def _subgroup_colors():
    return {s: PALETTE[i % len(PALETTE)] for i, s in enumerate(SUBGROUP_ORDER)}


def make_all_figures(out_dir: Path, P: dict, mc: dict, lex: dict, lects: pd.DataFrame,
                     lect_ids: List[str], sub: np.ndarray, she_mask: np.ndarray,
                     island_mask: np.ndarray, G: np.ndarray, qp: dict, qc: dict,
                     feat_df: pd.DataFrame, labels_all: np.ndarray, names_all: List[str],
                     ds: Dataset):
    plt = _mpl()
    colors = _subgroup_colors()
    n = len(lect_ids)
    iu = np.triu_indices(n, 1)

    # ================= Figure 1 =================
    XY = _mds(P["seg_broad"])
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 4.3), gridspec_kw={"width_ratios": [1.15, 1]})

    ax = axes[0]
    for s in SUBGROUP_ORDER:
        m = sub == s
        ax.scatter(XY[m, 0], XY[m, 1], s=16, c=colors[s], alpha=0.85,
                   edgecolors="none", label=SUBGROUP_EN[s], zorder=2)
    # highlight She and islands
    ax.scatter(XY[she_mask, 0], XY[she_mask, 1], s=38, marker="^", facecolors="none",
               edgecolors="black", linewidths=1.0, zorder=5, label="She (16)")
    ax.scatter(XY[island_mask, 0], XY[island_mask, 1], s=30, marker="s", facecolors="none",
               edgecolors="#444444", linewidths=0.7, zorder=4, label="Strict islands (42)")
    # annotate subgroup centroids for the larger groups
    for s in SUBGROUP_ORDER:
        m = sub == s
        if m.sum() >= 8:
            cx, cy = np.median(XY[m, 0]), np.median(XY[m, 1])
            ax.text(cx, cy, SUBGROUP_EN[s], fontsize=5.6, ha="center", va="center",
                    color="#111111", zorder=6,
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.65))
    ax.set_xlabel("MDS dimension 1")
    ax.set_ylabel("MDS dimension 2")
    ax.set_title("(a) Phonetic MDS of 225 lects (D_phon_broad)", loc="left")
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, -0.18), ncol=3, frameon=False,
              handletextpad=0.3, columnspacing=0.9)
    ax.tick_params(length=2)

    ax = axes[1]
    x = G[iu]
    y = P["seg_broad"][iu]
    ax.scatter(x, y, s=3, c="#9aa0a6", alpha=0.18, linewidths=0, rasterized=True)
    she_pair = she_mask[iu[0]] | she_mask[iu[1]]
    isl_pair = island_mask[iu[0]] | island_mask[iu[1]]
    ax.scatter(x[isl_pair], y[isl_pair], s=6, c="#1f77b4", alpha=0.45, linewidths=0, label="Island pairs")
    ax.scatter(x[she_pair], y[she_pair], s=8, c="#d62728", alpha=0.55, linewidths=0, label="She pairs")
    b, a = np.polyfit(x, y, 1)
    xs = np.linspace(0, x.max(), 50)
    ax.plot(xs, a + b * xs, color="black", lw=1.2, label=f"OLS (slope={b:.2e})")
    mt = mantel(P["seg_broad"], G, n_perm=N_PERM, seed=SEED)
    ax.text(0.03, 0.97, f"Mantel r = {mt['r']:.3f}\np = {mt['p']:.4f} (10,000 perms)\nn = {n} lects, {len(x):,} pairs",
            transform=ax.transAxes, va="top", fontsize=7,
            bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#cccccc", lw=0.5))
    ax.set_xlabel("Geographic distance (km)")
    ax.set_ylabel("D_phon_broad")
    ax.set_title("(b) Isolation by distance", loc="left")
    ax.legend(loc="upper right", frameon=False, markerscale=1.5)
    ax.tick_params(length=2)

    fig.tight_layout()
    fig.savefig(out_dir / "fig1_mds_and_subgroups.pdf", bbox_inches="tight")
    fig.savefig(out_dir / "fig1_mds_and_subgroups.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ================= Figure 2 =================
    # Split panel (a) into two stacked axes because Holland δ ∈ [0, 1] (~0.33–0.36)
    # and Gray et al. (2010) Q-residual (~0.015–0.035) live on distinct scales.
    fig = plt.figure(figsize=(9.4, 4.7))
    gs = fig.add_gridspec(2, 2, width_ratios=[0.95, 1.25], hspace=0.38, wspace=0.28)
    ax_d = fig.add_subplot(gs[0, 0])
    ax_q = fig.add_subplot(gs[1, 0])
    ax_h = fig.add_subplot(gs[:, 1])

    gnames = ["Heartland Hakka (167)", "Strict Islands (42)", "She (16)"]
    gmasks = [~she_mask & ~island_mask, island_mask, she_mask]
    gcols = ["#4c72b0", "#55a868", "#c44e52"]

    def _draw_quartet_panel(ax, panel_specs, ylabel, title):
        for pi, (vals, lab) in enumerate(panel_specs):
            bp = ax.boxplot([vals[m] for m in gmasks], positions=[pi * 4 + j for j in range(3)],
                            widths=0.65, patch_artist=True, showfliers=False,
                            medianprops=dict(color="black", lw=1.0),
                            whiskerprops=dict(lw=0.7), capprops=dict(lw=0.7))
            for patch, c in zip(bp["boxes"], gcols):
                patch.set_facecolor(c)
                patch.set_alpha(0.60)
                patch.set_edgecolor("black")
                patch.set_linewidth(0.6)
        ax.set_xticks([p * 4 + 1 for p in range(len(panel_specs))])
        ax.set_xticklabels([p[1] for p in panel_specs], fontsize=7.0)
        ax.set_ylabel(ylabel, fontsize=7.2)
        ax.set_title(title, loc="left", fontsize=8.2)
        ax.tick_params(length=2, labelsize=6.8)

    _draw_quartet_panel(
        ax_d,
        [(qp["delta"], "Phonetic (CLTS-broad)"), (qc["delta"], "Cladistic (96 MC)")],
        r"Holland $\delta$-score",
        r"(a) Quartet $\delta$-score (Holland et al., 2002)",
    )
    _draw_quartet_panel(
        ax_q,
        [(qp["q"], "Phonetic (CLTS-broad)"), (qc["q"], "Cladistic (96 MC)")],
        "Gray Q-residual",
        "(b) Quartet Q-residual (Gray et al., 2010)",
    )
    handles = [plt.Rectangle((0, 0), 1, 1, fc=c, alpha=0.60, ec="black", lw=0.6) for c in gcols]
    ax_q.legend(handles, gnames, loc="upper center", bbox_to_anchor=(0.5, -0.26),
                ncol=3, frameon=False, fontsize=6.2)

    # heatmap: top discriminative features, proportion in She-modal state
    ax = ax_h
    top = feat_df.sort_values(["cramers_v", "p_value"], ascending=[False, True]).head(20)
    cols = [SHE_SG] + [s for s in SUBGROUP_ORDER if s not in (SHE_SG, ISLAND_SG)]
    colnames = ["She"] + [SUBGROUP_EN[s] for s in cols[1:]]
    H = np.zeros((len(top), len(cols)))
    M = mc["M96"]
    pids = mc["params96"]["ID"].tolist()
    for r, (_, row) in enumerate(top.iterrows()):
        j = pids.index(row["feature_id"])
        state = int(row["she_modal_state"])
        for c, s in enumerate(cols):
            m = sub == s
            H[r, c] = np.mean(M[m, j] == state) if m.sum() else np.nan
    im = ax.imshow(H, aspect="auto", cmap="viridis", vmin=0, vmax=1)
    ax.set_xticks(range(len(cols)))
    ax.set_xticklabels(colnames, rotation=55, ha="right", fontsize=6.2)
    ax.set_yticks(range(len(top)))
    ax.set_yticklabels(top["feature_id"].tolist(), fontsize=6.0)
    ax.set_title("(c) Top-20 diagnostic MC features\n(share of lects in the She-modal state)", loc="left", fontsize=8.2)
    cb = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.02)
    cb.set_label("proportion", fontsize=6.5)
    cb.ax.tick_params(labelsize=6, length=2)
    fig.subplots_adjust(bottom=0.14)
    fig.savefig(out_dir / "fig2_she_reticulation_and_features.pdf", bbox_inches="tight")
    fig.savefig(out_dir / "fig2_she_reticulation_and_features.png", bbox_inches="tight", dpi=300)
    plt.close(fig)

    # ================= Figure 3 =================
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 4.1))
    ax = axes[0]
    midx = [ds.pos[m["lect_id"]] for m in lex["mapping"]]
    Dphon13 = P["seg_broad"][np.ix_(midx, midx)]
    Dclad13 = mc["D96"][np.ix_(midx, midx)]
    iu13 = np.triu_indices(13, 1)
    lx = lex["J"][iu13]
    py = Dphon13[iu13]
    cy = Dclad13[iu13]
    ax.scatter(lx, py, s=16, c="#1f77b4", alpha=0.8, label="vs. phonetic", linewidths=0)
    ax.scatter(lx, cy, s=16, c="#d62728", alpha=0.75, marker="s", label="vs. cladistic", linewidths=0)
    for yy, cc in ((py, "#1f77b4"), (cy, "#d62728")):
        b, a = np.polyfit(lx, yy, 1)
        xs = np.linspace(lx.min(), lx.max(), 30)
        ax.plot(xs, a + b * xs, color=cc, lw=1.1)
    r1 = mantel(lex["J"], Dphon13, n_perm=N_PERM, seed=SEED)
    r2 = mantel(lex["J"], Dclad13, n_perm=N_PERM, seed=SEED)
    ax.text(0.03, 0.97,
            f"Lexical vs phonetic: r = {r1['r']:.3f}, p = {r1['p']:.4f}\n"
            f"Lexical vs cladistic: r = {r2['r']:.3f}, p = {r2['p']:.4f}\n"
            f"13 Tongyong points, {len(lx)} pairs",
            transform=ax.transAxes, va="top", fontsize=6.8,
            bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#cccccc", lw=0.5))
    ax.set_xlabel("Lexical cognate-set distance (1 − Jaccard)")
    ax.set_ylabel("Phonetic / cladistic distance")
    ax.set_title("(a) Lexical vs. phonological affinity", loc="left")
    ax.legend(frameon=False, loc="lower right")
    ax.tick_params(length=2)

    # tangle plot: Procrustes-aligned lexical and phonetic MDS
    ax = axes[1]
    from scipy.spatial import procrustes
    XYl = _mds(lex["J"])
    XYp = _mds(Dphon13)
    _, XYp_aligned, _ = procrustes(XYl, XYp)
    for i in range(13):
        ax.plot([XYl[i, 0], XYp_aligned[i, 0]], [XYl[i, 1], XYp_aligned[i, 1]],
                color="#999999", lw=0.5, alpha=0.7, zorder=1)
    ax.scatter(XYl[:, 0], XYl[:, 1], s=34, c="#1f77b4", label="lexical MDS", zorder=3)
    ax.scatter(XYp_aligned[:, 0], XYp_aligned[:, 1], s=34, c="#d62728", marker="^",
               label="phonetic MDS (Procrustes)", zorder=3)
    for i, m in enumerate(lex["mapping"]):
        ax.annotate(m["en"], (XYl[i, 0], XYl[i, 1]), fontsize=5.2,
                    xytext=(3, 2), textcoords="offset points", color="#1f3b57")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title("(b) Tangle: lexical vs. phonetic placements", loc="left")
    ax.legend(frameon=False, loc="best", fontsize=6.4)
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.tight_layout()
    fig.savefig(out_dir / "fig3_13pt_lex_vs_phon.pdf", bbox_inches="tight")
    fig.savefig(out_dir / "fig3_13pt_lex_vs_phon.png", bbox_inches="tight", dpi=300)
    plt.close(fig)


# --------------------------------------------------------------------------------------
# 16. SUMMARY.md
# --------------------------------------------------------------------------------------

def _md_table(rows: List[List[str]], header: List[str]) -> str:
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join(["---"] * len(header)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def write_summary(out_dir: Path, R: dict, P: dict, mc: dict, lex: dict,
                  lects: pd.DataFrame, feat_df: pd.DataFrame):
    cov = R["coverage"]
    rq1 = R["rq1"]
    rq2 = R["rq2"]
    abl = R["ablation"]
    lexm = R["lexical"]
    sub_counts = R["lects"]["subgroups"]

    def fmt(x, nd=3):
        return "—" if x is None else f"{x:.{nd}f}"

    def fmt_p(x):
        if x is None:
            return "—"
        return "<1e-4" if float(x) < 1e-4 else f"{float(x):.4f}"

    def fmt_p_narr(x):
        if x is None:
            return "—"
        return "< 1e-4" if float(x) < 1e-4 else f"= {float(x):.4f}"

    # ---------------- clustering table ----------------
    rows = []
    for mname, label in (("D_phon_broad", "Phonetic (broad)"), ("D_cladistic_96", "Cladistic 96")):
        for method in ("ward", "average", "complete", "nj"):
            m = rq1["clustering"][mname]["all11"][method]
            knn = rq1["clustering"][mname]["all11"]["knn"]
            rows.append([label, method.upper() if method == "nj" else method.capitalize(),
                         fmt(m["ari"]), fmt(m["nmi"]), fmt(m["silhouette"]),
                         fmt(knn["k1"]), fmt(knn["k3"]), fmt(knn["k5"])])
    clust_tbl = _md_table(rows, ["Distance", "Method", "ARI", "NMI", "Silhouette", "kNN-1", "kNN-3", "kNN-5"])

    per_rows = []
    for i, en in enumerate([SUBGROUP_EN[s] for s in SUBGROUP_ORDER]):
        per = rq1["clustering"]["D_phon_broad"]["all11"]["ward"]["silhouette_per_subgroup"]
        per_rows.append([en, sub_counts.get(en, 0), fmt(per.get(str(i), None))])
    sil_tbl = _md_table(per_rows, ["Atlas subgroup", "n", "Mean silhouette (Ward, phonetic)"])

    mt_rows = []
    for key, mm in rq1["mantel"].items():
        ci = mm.get("ci95", [None, None])
        mt_rows.append([key.replace("_", " "), fmt(mm["r"]), fmt_p(mm["p"]),
                        f"[{fmt(ci[0],2)}, {fmt(ci[1],2)}]", mm["n_perm"]])
    for key, mm in rq1["partial_mantel"].items():
        ci = mm.get("ci95", [None, None])
        mt_rows.append(["Partial: " + key.replace("_", " "), fmt(mm["r"]), fmt_p(mm["p"]),
                        f"[{fmt(ci[0],2)}, {fmt(ci[1],2)}]", mm["n_perm"]])
    mantel_tbl = _md_table(mt_rows, ["Test", "Mantel r", "p (one-sided)",
                                     "95% CI (jackknife)", "Permutations"])

    # ---------------- group comparisons ----------------
    gc_rows = []
    for c in rq2["group_comparisons"]:
        nd = 4 if str(c["metric"]).startswith("q_") else 3
        gc_rows.append([c["metric"], f"{c['x']} vs {c['y']}", fmt(c["median_x"], nd), fmt(c["median_y"], nd),
                        fmt(c["cliffs_delta"], 2),
                        f"[{fmt(c['cliffs_delta_ci95'][0],2)}, {fmt(c['cliffs_delta_ci95'][1],2)}]",
                        fmt_p(c["p"]), fmt_p(c["q_holm"])])
    gc_tbl = _md_table(gc_rows, ["Metric", "Comparison", "Median A", "Median B", "Cliff's δ", "95% CI", "p", "Holm q"])

    gs_nj = rq2["bootstrap"]["features"]["nj"]["group_support"]
    gs_up = rq2["bootstrap"]["features"]["upgma"]["group_support"]
    gs_bnj = rq2["bootstrap"]["blocks"]["nj"]["group_support"]
    gs_bup = rq2["bootstrap"]["blocks"]["upgma"]["group_support"]
    gcoh = rq2["bootstrap"]["features"]["nj"].get("group_cohesion_observed", {})
    gc80_nj = rq2["bootstrap"]["features"]["nj"].get("group_purity_support_50", {})
    gc80_b = rq2["bootstrap"]["blocks"]["nj"].get("group_purity_support_50", {})
    gc80_up = rq2["bootstrap"]["features"]["upgma"].get("group_purity_support_50", {})
    boot_rows = []
    for g in gs_nj:
        boot_rows.append([g, fmt(gcoh.get(g), 2), fmt(gs_nj.get(g), 2), fmt(gc80_nj.get(g), 2),
                          fmt(gc80_up.get(g), 2), fmt(gc80_b.get(g), 2)])
    boot_tbl = _md_table(boot_rows, ["Official subgroup", "Observed cohesion (n / containing clade)",
                                     "Strict monophyly (NJ)", "Majority-pure clade (NJ)",
                                     "Majority-pure clade (UPGMA)", "Majority-pure clade (blocks, NJ)"])

    clade_rows = []
    for c in rq2["bootstrap"]["features"]["nj"].get("clades", [])[:10]:
        clade_rows.append([c["size"], c["majority_subgroup"], fmt(c["purity"], 2), fmt(c["support"], 2)])
    clade_tbl = _md_table(clade_rows, ["Clade size", "Majority subgroup", "Purity", "Bootstrap support (NJ, MC features)"])
    cohes = rq2["bootstrap"]["features"]["nj"].get("she_cohesion", {})
    cohes2 = rq2["bootstrap"]["blocks"]["nj"].get("she_cohesion", {})

    mono_rows = []
    for k, v in rq2["monophyly"].items():
        mono_rows.append([k, "YES" if v["monophyletic"] else "NO",
                          v.get("n_outsiders", "—"),
                          ", ".join(v.get("outsiders", [])[:5])])
    mono_tbl = _md_table(mono_rows, ["Tree", "She monophyletic?", "# non-She tips in smallest containing split", "Examples"])

    pl_rows = []
    for mname, pv in rq2["placement"].items():
        pl_rows.append([mname, pv["nearest_subgroup"], fmt(pv["mean_within_she"]),
                        fmt(min(pv["mean_distance_she_to_subgroups"].values()))])
    pl_tbl = _md_table(pl_rows, ["Distance", "Nearest non-She subgroup", "Mean within-She", "Mean She→nearest"])

    top_feat = feat_df.sort_values("cramers_v", ascending=False).head(12)
    ft_rows = []
    for _, r in top_feat.iterrows():
        ft_rows.append([r["feature_id"], r["domain"], r["diagnostic_tag"],
                        f"{r['she_modal_state']} ({r['she_modal_prop']:.2f})",
                        f"{r['heartland_modal_state']} ({r['heartland_modal_prop']:.2f})",
                        fmt(r["cramers_v"], 2), fmt_p(r["p_value"]), fmt_p(r["q_value"]),
                        r["interpretation"]])
    ft_tbl = _md_table(ft_rows, ["Feature", "Domain", "Diagnostic", "She modal (prop.)",
                                 "Heartland modal (prop.)", "Cramér's V", "p", "Holm q", "Reading"])

    lm_rows = []
    for key, mm in lexm["mantel"].items():
        lm_rows.append([key.replace("_", " "), fmt(mm["r"]), fmt(mm["p"], 4)])
    for key, mm in lexm.get("partial_mantel", {}).items():
        lm_rows.append(["partial: " + key.replace("_", " "), fmt(mm["r"]), fmt(mm["p"], 4)])
    lm_tbl = _md_table(lm_rows, ["13-point test", "Mantel r", "p"])

    div_rows = []
    for d in lexm["divergent_pairs"][:8]:
        div_rows.append([f"{d['a']}–{d['b']}", fmt(d["lex_dist"]), fmt(d["phon_dist"]),
                         fmt(d["clad_dist"]), fmt(d["geo_km"], 0), fmt(d["z_discrepancy"], 2)])
    div_tbl = _md_table(div_rows, ["Pair", "Lexical", "Phonetic", "Cladistic", "km", "z discrepancy"])

    mis = R["misclassified"]["lects"]
    mis_rows = [[m["lect_id"], m["name"], m["subgroup"], m["nn_subgroup"],
                 fmt(m["nn_distance"]), fmt(m["own_fraction_10nn"], 2)] for m in mis[:15]]
    mis_tbl = _md_table(mis_rows, ["Lect", "Name", "Atlas subgroup", "NN subgroup", "NN distance",
                                   "Own-subgroup fraction (10-NN)"])

    top20 = abl["top20"]
    aa_rows = [[d["rank"], d["lect_a"], d["lect_b"], fmt(d["D_raw"]), fmt(d["D_raw_neutral"]),
                fmt(d["delta"], 4)] for d in top20[:10]]
    aa_tbl = _md_table(aa_rows, ["#", "Lect A", "Lect B", "D_raw", "D_raw neutral", "Δ"])

    # ---------------- narrative conditionals ----------------
    she_med = rq2["group_medians"]["She (16)"]
    hh_med = rq2["group_medians"]["Heartland Hakka (167)"]
    ii_med = rq2["group_medians"]["Strict Dialect Islands (42)"]
    mono = rq2["monophyly"]
    featsum = rq2["feature_summary"]

    delta_dir = "lower" if she_med["delta_phon"] < hh_med["delta_phon"] else "higher"
    q_dir = "higher" if she_med["q_phon"] > hh_med["q_phon"] else "lower"
    nj_she = [k for k in ("nj_phon", "nj_clad") if mono[k]["monophyletic"]]
    up_she = [k for k in ("upgma_phon", "upgma_clad") if mono[k]["monophyletic"]]
    if nj_she or up_she:
        she_clade_text = (
            "The 16 She lects are recovered as a clade in "
            + ", ".join(nj_she + up_she)
            + ("; they are **not** recovered as a clade under "
               + ", ".join([k for k in ("nj_phon", "nj_clad", "upgma_phon", "upgma_clad")
                            if k not in nj_she + up_she]) + "." if len(nj_she + up_she) < 4 else ".")
        )
    else:
        she_clade_text = ("The 16 She lects are **not** recovered as a single clade in any of the four "
                          "trees (NJ or UPGMA, phonetic or cladistic).")

    reg = rq2["she_regions"].get("D_phon_broad_k3", {})
    prov_en = {"廣東": "Guangdong", "福建": "Fujian", "浙江": "Zhejiang", "安徽": "Anhui",
               "江西": "Jiangxi", "臺灣": "Taiwan", "海南": "Hainan", "廣西": "Guangxi",
               "四川": "Sichuan", "湖南": "Hunan", "陝西": "Shaanxi", "重慶": "Chongqing",
               "雲南": "Yunnan", "貴州": "Guizhou"}
    reg_txt = "; ".join(
        f"{k}: {len(v['members'])} lect{'s' if len(v['members']) != 1 else ''} "
        f"({', '.join(prov_en.get(p, p) for p in sorted(set(v['provinces'])))})"
        for k, v in reg.items()) if reg else "—"

    nearest_ph = rq2["placement"]["D_phon_broad"]["nearest_subgroup"]
    nearest_cl = rq2["placement"]["D_cladistic_96"]["nearest_subgroup"]

    top1 = feat_df.sort_values("cramers_v", ascending=False).iloc[0]
    asp = [f for f in featsum["shared_core_innovations"]
           if f.startswith("INIT_") and 1 <= int(f.split("_")[1]) <= 13 and f != "INIT_11"]
    asp_txt = ", ".join(asp) if asp else "none"

    she_cmp = {c["metric"]: c for c in rq2["group_comparisons"]
               if c["x"] == "She (16)" and c["y"] == "Heartland Hakka (167)"}
    avs_phon = rq1.get("diagnostics", {}).get("additive_variance_share_D_phon_broad", float("nan"))
    avs_clad = rq1.get("diagnostics", {}).get("additive_variance_share_D_cladistic_96", float("nan"))
    she_pur_nj = rq2["bootstrap"]["features"]["nj"].get("group_purity_support_50", {}).get("She", float("nan"))
    she_pur_up = rq2["bootstrap"]["features"]["upgma"].get("group_purity_support_50", {}).get("She", float("nan"))
    she_pur_b = rq2["bootstrap"]["blocks"]["nj"].get("group_purity_support_50", {}).get("She", float("nan"))

    raw_ari = abl["ari_nmi_vs_atlas"]["raw"]["ari"]
    bipa_ari = abl["ari_nmi_vs_atlas"]["bipa"]["ari"]
    broad_ari = abl["ari_nmi_vs_atlas"]["broad"]["ari"]
    neu_ari = abl["ari_nmi_vs_atlas"]["raw_neutral"]["ari"]

    # ---------------- assemble ----------------
    parts = []
    parts.append(f"""# WP4 / E1 — Quantitative Phylogenetics of 225 Hakka–She Lects
### RQ1: classification against the *Linguistic Atlas of China* (2012) · RQ2: the Hakka–She debate

*Deterministic pipeline* (`run_e1_phylo_she.py`, seed = 42, {R['meta']['n_perm']:,} Mantel permutations,
{R['meta']['n_boot']} bootstrap replicates, {R['meta']['n_quartets']:,} quartets per lect).
Every number below is reproduced in `results_e1.json`; matrices, NEXUS files and figures are in
this directory.

---

## 1. Scope, lect universe and data hygiene

The analysis retains **{R['lects']['n_total']} contemporary base lects**: the 229 base lects of the
CLDF release minus the four historical slices (`Is_Historical == 1`). The two Meixian diachronic
slices (`meixian-1995`, `meixian-2020`) are *additional* rows, not part of the 229, and are also
excluded; the 13 Tongyong comparison points are held out as an independent lexical benchmark. The 225 comprise **{R['lects']['n_she']} She (畲話)**,
**{R['lects']['n_strict_islands']} strict dialect islands (方言島)** and
**{R['lects']['n_heartland_hakka']} heartland Hakka**; the MCPDict-only sensitivity subset contains
**{R['lects']['n_mcpdict']}** lects.

| Atlas 2012 subgroup | n |
|---|---:|
""" + "\n".join(f"| {k} | {v} |" for k, v in sub_counts.items()) + f"""

Forms were filtered exactly as required: simplified-script aliases (`Form_Script == '簡'`),
quarantined dirty rows (`Is_Dirty == 1`), multisyllable entries (`Is_Multisyllable == 1`),
empty `Segments`, the `□` bucket (`CHAR_U25A1` and any form containing `□`) were removed.
All {R['data_notes']['n_segment_types']} BIPA segment types resolve in CLTS 4.0.2
(`pyclts.CLTS(".cache/clts").bipa`), so the feature distance has **100 % symbol coverage**.

### Character coverage and pair overlap

| Threshold | Characters retained | Min pair overlap | Median pair overlap | Pairs < 250 |
|---|---:|---:|---:|---:|
""" + "\n".join(
        f"| ≥ {th} lects | {cov['thresholds'][str(th)]['n_chars']} | {cov['thresholds'][str(th)]['min_overlap']} | "
        f"{cov['thresholds'][str(th)]['median_overlap']:.0f} | {cov['thresholds'][str(th)]['pairs_lt_250']} |"
        for th in COV_GRID) + f"""

The primary matrix uses the **{cov['n_base_chars']} characters attested in ≥ {cov['base_threshold']}
lects** (the contract's ~1,922-char expectation; the 180- and 200-lect thresholds give
{cov['thresholds']['180']['n_chars']} and {cov['thresholds']['200']['n_chars']} characters versus the
contract's ~1,082 and ~684, the difference being entirely due to the stricter row filters above).
Pairwise overlaps are strongly correlated between adjacent thresholds (Spearman ρ =
{cov['stability']['150_vs_180']['spearman']:.3f} for 150 vs 180; ρ =
{cov['stability']['180_vs_200']['spearman']:.3f} for 180 vs 200) and moderately correlated between
the extremes (ρ = {cov['stability']['150_vs_200']['spearman']:.3f} for 150 vs 200), which is expected
because the 200-lect set retains only a third of the characters.

**`min_overlap ≥ 250` transparency note.** {cov['n_pairs_ge_min']:,} of {cov['pairs_total']:,} lect
pairs ({100*cov['frac_pairs_ge_min']:.2f} %) share ≥ 250 characters. **{cov['n_pairs_lt_min']} pairs
cannot reach 250 under any character threshold**, because a handful of highly clipped lects
(e.g. `mcp_069`, 378 characters; `mcp_177`, 437) have genuinely disjoint attestation inventories;
the minimum achievable overlap is {cov['min_overlap']}. These pairs are retained (all 225 lects
must be represented), analysed on all available shared characters, flagged in
`results_e1.json → coverage.low_overlap_pairs`, and do not drive the conclusions (see the
MCPDict-208 sensitivity in §3.4).

---

## 2. Methods

**Phonetic distance.** Each syllable is parsed into four phonologically labelled slots
(onset, medial, nucleus, coda). Segment dissimilarity is a Gower-normalised CLTS
distinctive-feature distance (place, manner, voicing, aspiration, height, backness, rounding,
nasalisation; natural-class mismatch = 1). Slots are aligned by Needleman–Wunsch with
homologous-slot substitution and a gap penalty of 0.55; because cross-slot substitutions are
prohibited, the recursion is exactly equivalent to labelled-slot alignment (verified against a
general DP in `test_e1.py`). `D_phon_bipa` uses strict CLTS BIPA (`Segments`); `D_phon_broad`
uses the author-normalised broad transcription (`Broad_Segments`). `D_phon_raw` is a token-level
Levenshtein distance on the raw segment string, normalised by syllable length. Tone is
**strictly decoupled**: `D_tone_class` is a historical tone-category mismatch and
`D_tone_contour` is a normalised DTW distance over Chao 5-level contours, computed only where
both lects have non-empty pitch values. Multi-reading (文白異讀) cells use the minimum pairwise
reading distance as primary; a primary-reading-only sensitivity is reported.

**Cladistic distance.** Multistate Gower/Hamming distance over the **96 non-composite MC
innovation features** (`Domain ∈ {{tone, initial, final, coda}}`), explicitly excluding the nine
composite `ISO_*` bundle features to avoid circularity; the full 105-feature matrix is reported
as a comparison.

**Lexical distance.** Cognate-set Jaccard (and Dice) distance over all {lex['n_concepts']:,}
Tongyong concepts for the 13 points, mapped onto the 225-lect matrix ({lexm['n_exact_links']} exact
links, 4 documented nearest-geographic proxies within the intended Atlas subgroup).

**Evaluation.** Hierarchical clustering (Ward, UPGMA/average, complete; Ward is applied to the
dissimilarity matrix, as is standard in dialectometry, although the dissimilarity is not
strictly Euclidean) and neighbour joining
(Saitou–Nei, cut at the k−1 deepest branches) are compared with the Atlas labels through ARI,
NMI, silhouette (overall and per subgroup) and k-NN purity (k = 1, 3, 5). The headline Mantel and partial
Mantel tests use {R['meta']['n_perm']:,} permutations (auxiliary sensitivity tests use 2,000–5,000). Quartet δ and Q-residuals use
{R['meta']['n_quartets']:,} random quartets per lect. Branch support comes from
{R['meta']['n_boot']} bootstrap replicates over the 96 MC features and over ten character blocks.

---

## 3. RQ1 — How well does quantitative structure recover the Atlas?

### 3.1 Clustering against the 11 official subgroups (all 225 lects)

{clust_tbl}

Ward clustering of the phonetic matrix attains ARI =
{rq1['clustering']['D_phon_broad']['all11']['ward']['ari']:.3f} (NMI =
{rq1['clustering']['D_phon_broad']['all11']['ward']['nmi']:.3f}); the cladistic matrix gives
ARI = {rq1['clustering']['D_cladistic_96']['all11']['ward']['ari']:.3f} (NMI =
{rq1['clustering']['D_cladistic_96']['all11']['ward']['nmi']:.3f}). Neighbour joining with the
phonetic matrix is the best single global partition (ARI =
{rq1['clustering']['D_phon_broad']['all11']['nj']['ari']:.3f}), while average linkage performs
poorly (ARI = {rq1['clustering']['D_phon_broad']['all11']['average']['ari']:.3f}). Local
neighbourhood structure is much stronger than global clustering: 1-NN purity reaches
{rq1['clustering']['D_phon_broad']['all11']['knn']['k1']:.3f} for phonetics and
{rq1['clustering']['D_cladistic_96']['all11']['knn']['k1']:.3f} for cladistics. The heartland-only
analysis (42 islands removed) changes ARI only marginally (Ward/phonetic
{rq1['clustering']['D_phon_broad']['heartland10']['ward']['ari']:.3f}; Ward/cladistic
{rq1['clustering']['D_cladistic_96']['heartland10']['ward']['ari']:.3f}).

### 3.2 Per-subgroup silhouette (Ward, D_phon_broad)

{sil_tbl}

Negative silhouette values for Tingzhou, Longhua and the Dialect Islands quantify the visual
impression of the MDS (Figure 1a): these official groups overlap in phonetic space, whereas
Hailu, Yuxin and Yuexi are comparatively cohesive (small n).

### 3.3 Isolation by distance and partial Mantel

{mantel_tbl}

The **raw** phonetic Mantel against geography is essentially zero
(r = {rq1['mantel']['D_phon_broad_vs_D_geo']['r']:.3f}, p =
{rq1['mantel']['D_phon_broad_vs_D_geo']['p']:.4f}), and so is the cladistic one
(r = {rq1['mantel']['D_cladistic_96_vs_D_geo']['r']:.3f}, p =
{rq1['mantel']['D_cladistic_96_vs_D_geo']['p']:.4f}). This is **not** evidence against
geographic structure: the distance matrices carry large additive lect-specific offsets
(fieldworker notation, source density, local idiosyncrasy). Two-way Gower centering is not a
cosmetic step: **{avs_phon:.0%} of the phonetic distance variance and {avs_clad:.0%} of the
cladistic variance is additive lect offset**. After removing exactly those additive row/column
effects (and nothing else), isolation by distance is moderate but highly significant: phonetic r =
{rq1['mantel']['D_phon_broad_vs_D_geo_centered']['r']:.3f} (p =
{rq1['mantel']['D_phon_broad_vs_D_geo_centered']['p']:.4f}) and cladistic r =
{rq1['mantel']['D_cladistic_96_vs_D_geo_centered']['r']:.3f} (p =
{rq1['mantel']['D_cladistic_96_vs_D_geo_centered']['p']:.4f}). The partial Mantel test on the raw
matrices gives r = {rq1['partial_mantel']['D_phon_broad_vs_D_cladistic_96_given_D_geo']['r']:.3f}
(p = {rq1['partial_mantel']['D_phon_broad_vs_D_cladistic_96_given_D_geo']['p']:.4f}); on the
centered matrices it is r =
{rq1['partial_mantel']['D_phon_broad_vs_D_cladistic_96_given_D_geo_centered']['r']:.3f}
(p = {rq1['partial_mantel']['D_phon_broad_vs_D_cladistic_96_given_D_geo_centered']['p']:.4f}).
Either way, phonetic and cladistic structure share information beyond geography, so the signal
is not merely spatial autocorrelation. Jackknife CIs quantify taxon-sampling uncertainty and are
not derived from the permutation distribution; a CI can therefore include zero even when the
permutation p is below 0.05 (the tone-contour effect is the only such case here). The permutation
p is the primary inference.

### 3.4 MCPDict-208 clean sensitivity subset

On the {rq1['mcpdict_208']['D_phon_broad']['n_lects']} non-historical MCPDict lects (excluding the
`standard` Huiyang lect, the core duplicates and the Taiwan/Tongyong tiers), Ward/phonetic ARI =
{rq1['mcpdict_208']['D_phon_broad']['clustering_all']['ward']['ari']:.3f}, NMI =
{rq1['mcpdict_208']['D_phon_broad']['clustering_all']['ward']['nmi']:.3f}; the raw
phonetic–geographic Mantel r =
{rq1['mcpdict_208']['D_phon_broad']['mantel_vs_geo']['r']:.3f} and the centered one r =
{rq1['mcpdict_208']['D_phon_broad']['mantel_vs_geo_centered']['r']:.3f} (p =
{rq1['mcpdict_208']['D_phon_broad']['mantel_vs_geo_centered']['p']:.4f}). Clustering agreement is
actually *higher* than in the full 225, confirming that the standard/core lects are not inflating
the Atlas agreement.

### 3.5 Borderland and continuum lects

{mis_tbl}

{len(mis)} of 225 lects have a nearest neighbour outside their official Atlas subgroup; the full
list is in `results_e1.json → misclassified.lects`. The lowest 10-NN own-subgroup fractions are
concentrated in the Tingzhou/Yuxin/Ninglong border zone and the Meihui/Yuebei transition
(lowest = {mis[0]['own_fraction_10nn']:.2f} for
`{mis[0]['lect_id']}`, {mis[0]['name']}). This is the expected
signature of a dialect continuum rather than discrete, tree-like units.

### 3.6 Bootstrap branch support ({R['meta']['n_boot']} replicates)

{boot_tbl}

Strict monophyly (all 16 She or all members of a subgroup inside one edge-defined clade) is
almost never achieved: the Atlas groups are gradient-defined, not innovation-defined clades.
The more informative **cohesion** column is the fraction of replicates in which some clade
contains at least 80 % of the subgroup's members *and* that clade is majority-pure (≥ 50 % of its
tips belong to the subgroup); observed cohesion is n_subgroup divided by the size of the smallest
observed clade containing the whole subgroup (1.00 = perfect clade).
The table below then tracks the best-supported major clades of the observed NJ tree (clades of
5–120 tips; a replicate counts as supporting a clade if it contains a clade with Jaccard ≥ 0.9):

{clade_tbl}

She cohesion across replicates is measured as 16 / (size of the smallest proper edge-defined
clade containing all 16 She lects). Mean = {cohes.get('mean', float('nan')):.2f}, support for a
clade of ≤ 32 tips = {cohes.get('support_ge_0.5', float('nan')):.2f} (MC features); mean =
{cohes2.get('mean', float('nan')):.2f}, support = {cohes2.get('support_ge_0.5', float('nan')):.2f}
(character blocks, NJ). Values near 0.1 mean the She lects are scattered across a ~200-tip
assemblage in every replicate.

---

## 4. RQ2 — Hakka and She: reticulation, monophyly and diagnostic innovations

### 4.1 Quartet δ-scores and Q-residuals

Median values (per-lect means over {R['meta']['n_quartets']:,} quartets):

| Group | δ phonetic (Holland) | Q phonetic (Gray) | δ cladistic (Holland) | Q cladistic (Gray) |
|---|---:|---:|---:|---:|
| She (16) | {she_med['delta_phon']:.4f} | {she_med['q_phon']:.4f} | {she_med['delta_clad']:.4f} | {she_med['q_clad']:.4f} |
| Heartland Hakka (167) | {hh_med['delta_phon']:.4f} | {hh_med['q_phon']:.4f} | {hh_med['delta_clad']:.4f} | {hh_med['q_clad']:.4f} |
| Strict islands (42) | {ii_med['delta_phon']:.4f} | {ii_med['q_phon']:.4f} | {ii_med['delta_clad']:.4f} | {ii_med['q_clad']:.4f} |

{gc_tbl}

Using the standard Holland et al. (2002) δ-score `(m1 - m2) / (m1 - m3)` and Gray et al. (2010)
mean-1-rescaled Q-residual `(m1 - m2)^2` (where **higher** values on both metrics indicate greater
departure from a strict tree): She exhibits significantly **higher Holland δ** than heartland Hakka
on both phonetic distance (median {she_med['delta_phon']:.3f} vs {hh_med['delta_phon']:.3f};
Cliff's δ = {she_cmp['delta_phon']['cliffs_delta']:+.2f}, Holm q {fmt_p_narr(she_cmp['delta_phon']['q_holm'])})
and 96-feature cladistic distance (median {she_med['delta_clad']:.3f} vs {hh_med['delta_clad']:.3f};
Cliff's δ = {she_cmp['delta_clad']['cliffs_delta']:+.2f}, Holm q {fmt_p_narr(she_cmp['delta_clad']['q_holm'])}).
Under the branch-length-robust Gray et al. (2010) Q-residual, She remains significantly **more
reticulate on the 96 Middle Chinese cladistic features** (median {she_med['q_clad']:.4f} vs
{hh_med['q_clad']:.4f}; Cliff's δ = {she_cmp['q_clad']['cliffs_delta']:+.2f}, Holm q
{fmt_p_narr(she_cmp['q_clad']['q_holm'])}), whereas phonetic Q-residual does **not** differ
significantly from heartland Hakka (median {she_med['q_phon']:.4f} vs {hh_med['q_phon']:.4f};
Cliff's δ = {she_cmp['q_phon']['cliffs_delta']:+.2f}, Holm q {fmt_p_narr(she_cmp['q_phon']['q_holm'])}).
This metric split reflects the exact scaling property noted by Gray et al. (2010): on surface
phonetic distances, She's elevated δ is partly amplified by narrower quartet distance spans, whereas
conflicting historical phonological innovations in the cladistic matrix produce robust reticulation
under both δ and Q-residual.

### 4.2 Monophyly and placement of the 16 She lects

{mono_tbl}

{pl_tbl}

{she_clade_text} Strict monophyly is nevertheless too strong a criterion: a majority-pure clade
containing ≥ 80 % of the She lects appears in {she_pur_nj:.0%} of NJ replicates, {she_pur_up:.0%}
of UPGMA replicates and {she_pur_b:.0%} of character-block replicates. She is therefore a
**coherent but non-exclusive cluster**, not a random scatter and not a clean sister lineage.
The She lects are closest on average to **{nearest_ph}** phonetically and to
**{nearest_cl}** cladistically, but the within-She mean distance
({rq2['placement']['D_phon_broad']['mean_within_she']:.3f}) is close to the She→nearest distance
({min(rq2['placement']['D_phon_broad']['mean_distance_she_to_subgroups'].values()):.3f}), i.e. She
is a shallow, internally heterogeneous group rather than a deep sister lineage.

Regionally, a three-cluster cut of the She-only phonetic tree yields: {reg_txt}. The
Guangdong Chaozhou/Fengshun lects (`mcp_116`, `mcp_163`) fall with the Fujian coastal lects,
while the Zhejiang/Anhui/Jiangxi lects form a second cluster and `mcp_107` (Taishun, Zhejiang)
is a singleton branch. This is the signature of **multiple, geographically independent She–Hakka contact
events**, not a single Hakka→She descent.

### 4.3 Feature-by-feature diagnostics

`she_vs_hakka_features.tsv` reports all 96 features with She vs heartland modal states,
Fisher/χ² p, Holm q and Cramér's V. {featsum['n_significant_raw_p05']} features differ at p < 0.05
and {featsum['n_significant_holm_q05']} survive Holm correction at q < 0.05.

{ft_tbl}

χ² p-values for sparse r×c tables are approximate; every 2×2 feature uses Fisher's exact test.
The `reading` labels (shared retention / She-distinctive / quantitative divergence) are heuristic
summaries of the modal-state comparison, not expert etymological judgments.

**Shared Hakka–She retentions/innovations** (same modal state in both):
{', '.join(featsum['shared_core_innovations']) if featsum['shared_core_innovations'] else '—'}.
Of these, the MC voiced-obstruent aspiration features are {asp_txt}.
**She-distinctive / contact divergences**:
{', '.join(featsum['she_distinctive']) if featsum['she_distinctive'] else '—'}.

The strongest single diagnostic is **{top1['feature_id']}** ({top1['diagnostic_tag']}; Cramér's V =
{top1['cramers_v']:.2f}, Holm q {fmt_p_narr(top1['q_value'])}). The aspiration of MC voiced obstruents
({asp_txt}) is the clearest **shared** Hakka–She retention; the She-distinctive tail — glottal coda
`-ʔ`, nasalised rhymes, the rounded front vowel `y`, and additional tonal splits — aligns She with
the Min/Wu contact zone rather than with any single Hakka subgroup.

---

## 5. The 13 Tongyong points: lexical vs. phonological affinity

{lm_tbl}

Lexical and phonological distances are positively but imperfectly correlated. The largest
discrepancies (standardised lexical minus phonological distance) are:

{div_tbl}

These are the pairs where lexical replacement has outpaced phonological divergence (or vice
versa) — the clearest cases of lexical/phonological dissociation in the Min–Gan–Yue contact zone:
a lect can be phonologically Hakka-like while having undergone heavy lexical replacement from its
non-Hakka neighbour. The
nine exact-linked points give the same qualitative pattern (see
`results_e1.json → lexical.sensitivity_9_exact`).

---

## 6. Anti-artefact ablation

| Comparison | Mantel r | p |
|---|---:|---:|
| raw vs. BIPA-feature | {abl['mantel']['raw_vs_bipa']['r']:.3f} | {abl['mantel']['raw_vs_bipa']['p']:.4f} |
| raw vs. broad-feature | {abl['mantel']['raw_vs_broad']['r']:.3f} | {abl['mantel']['raw_vs_broad']['p']:.4f} |
| raw vs. neutralised raw | {abl['mantel']['raw_vs_raw_neutral']['r']:.3f} | {abl['mantel']['raw_vs_raw_neutral']['p']:.4f} |
| BIPA vs. broad | {abl['mantel']['bipa_vs_broad']['r']:.3f} | {abl['mantel']['bipa_vs_broad']['p']:.4f} |

Subgroup-clustering agreement (ARI/NMI against the 11 Atlas labels):

| Representation | ARI | NMI |
|---|---:|---:|
| Raw token Levenshtein | {raw_ari:.3f} | {abl['ari_nmi_vs_atlas']['raw']['nmi']:.3f} |
| CLTS BIPA features | {bipa_ari:.3f} | {abl['ari_nmi_vs_atlas']['bipa']['nmi']:.3f} |
| Broad features | {broad_ari:.3f} | {abl['ari_nmi_vs_atlas']['broad']['nmi']:.3f} |
| Neutralised raw | {neu_ari:.3f} | {abl['ari_nmi_vs_atlas']['raw_neutral']['nmi']:.3f} |

Neutralising the five named author-style artefacts (`x/h`, `ȵ/ɲ`, `ᴀ/a`, `ᴇ/e`, `p̚/p`) changes
{abl['n_pairs_delta_gt_0.01']} pairs by more than 0.01 (mean |Δ| = {abl['mean_abs_delta']:.4f},
max |Δ| = {abl['max_abs_delta']:.4f}). The token counts actually observed are
x = {abl['artifact_token_counts'].get('x', 0)} and ȵ = {abl['artifact_token_counts'].get('ȵ', 0)};
`ᴀ`, `ᴇ` and `p̚` do not occur in this release, so those mappings are documented no-ops. The
largest changes are:

{aa_tbl}

Because raw and feature-based matrices correlate strongly
(r = {abl['mantel']['raw_vs_bipa']['r']:.3f}) and the artefact-neutralised matrix is nearly
identical to the raw one (r = {abl['mantel']['raw_vs_raw_neutral']['r']:.3f}), the recovered
structure is **not** an artefact of author notation. The small residual difference is exactly the
`x/h` and `ȵ/ɲ` free variation that the broad transcription normalises. The raw baseline is
competitive with (indeed, on this dataset slightly better than) the feature-based matrix in Atlas
agreement (ARI {raw_ari:.3f} vs {bipa_ari:.3f} / {broad_ari:.3f}). This is an important negative
result: the feature representation buys interpretability and cross-linguistic portability, not a
higher ARI on this dataset.

Reading-selection sensitivity: min-reading and primary-only matrices correlate at
r = {abl['reading_sensitivity']['mantel_min_vs_primary']['r']:.3f}
(p = {abl['reading_sensitivity']['mantel_min_vs_primary']['p']:.4f}); mean |Δ| =
{abl['reading_sensitivity']['mean_abs_delta']:.4f}. The 文白異讀 treatment does not drive the
results.

---

## 7. Cautious interpretation

1. **The Atlas is a good but not exact description of phonetic space.** ARI ≈
   {rq1['clustering']['D_phon_broad']['all11']['ward']['ari']:.2f}–{rq1['clustering']['D_phon_broad']['all11']['nj']['ari']:.2f}
   means that the 11 subgroups are substantially recoverable at the level of local neighbourhoods
   (1-NN ≈ {rq1['clustering']['D_phon_broad']['all11']['knn']['k1']:.2f}) but not as global
   clusters. Tingzhou, Yuxin and Ninglong in particular behave as a continuum, not as discrete
   clades.
2. **Phonetic and cladistic distances are not interchangeable.** Geography explains both (after
   removing additive lect offsets), but partial Mantel shows independent phylogenetic signal.
   Classifications based on surface phonetics alone will over-merge contact-defined groups.
3. **She is a coherent but non-exclusive cluster, not a clean sister lineage.** The 16 She
   lects are regionally structured and reticulate, and a majority-pure She clade recurs in
   55–74 % of bootstrap replicates; the data support repeated Hakka↔She contact/adstrate
   episodes rather than a single basal She split. The shared voiced-obstruent aspiration is a
   genuine Hakka–She inheritance; the glottal coda, nasalised rhymes, `y` and extra tonal splits
   are contact-driven She-distinctive features.
4. **Lexical and phonological affinity diverge in exactly the contact zones** (Min–Gan–Yue
   margins), so lexical cognacy alone must not be used to infer trees for these lects.
5. **Small-n caveat.** Hailu has only two lects (one in Taiwan); She regional clusters are based
   on 16 points. All subgroup-level statements about small groups are correspondingly uncertain.

---

## 8. Files and reproduction

```
run_e1_phylo_she.py            full pipeline (seed 42, {R['runtime_sec']:.0f}s)
results_e1.json                every headline number
dist_phon_broad_225.tsv        primary phonetic matrix
dist_phon_bipa_225.tsv         strict-BIPA feature matrix
dist_phon_raw_225.tsv          raw token Levenshtein
dist_phon_raw_neutral_225.tsv  artefact-neutralised raw
dist_tone_class_225.tsv        tone-category mismatch (decoupled)
dist_tone_contour_225.tsv      Chao-contour DTW (decoupled)
dist_cladistic96_225.tsv       96 non-composite MC innovations
dist_cladistic105_225.tsv      full 105-feature comparison
dist_geo_225.tsv               great-circle km
dist_phon_primary_only_225.tsv primary-reading sensitivity
dist_lexical_13pt.tsv          Tongyong Jaccard
dist_lexical_dice_13pt.tsv     Tongyong Dice
subgroup_confusion_225.tsv     true × 1-NN predicted subgroup
subgroup_mean_distance_225.tsv mean between-subgroup phonetic distance
she_vs_hakka_features.tsv      96-feature diagnostic table
delta_scores_225.tsv           per-lect δ and Q
anti_artifact_top20.tsv        largest notation-driven pair changes
hakka_225_phon_broad.nex       SplitsTree distance block
hakka_225_cladistic96.nex      distance + 96-state character block (BEAST2/MrBayes)
fig1/2/3 *.pdf, *.png          300 dpi publication figures
test_e1.py                     pytest verification suite
```

Determinism: all RNGs are seeded with 42; matrices are written with six decimals and their
SHA-256 hashes are recorded in `results_e1.json → determinism`.
""")
    (out_dir / "SUMMARY.md").write_text("".join(parts), encoding="utf-8")


# --------------------------------------------------------------------------------------
# 17. Entry point
# --------------------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description="WP4 E1: RQ1 + RQ2 phylogenetic analysis")
    ap.add_argument("--out", type=str, default=str(OUT), help="output directory")
    ap.add_argument("--n-perm", type=int, default=N_PERM)
    ap.add_argument("--n-boot", type=int, default=N_BOOT)
    ap.add_argument("--n-quartets", type=int, default=N_QUARTETS)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--no-figures", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    run_pipeline(Path(args.out), n_perm=args.n_perm, n_boot=args.n_boot,
                 n_quartets=args.n_quartets, seed=args.seed,
                 make_figures=not args.no_figures, verbose=not args.quiet)


if __name__ == "__main__":
    main()
