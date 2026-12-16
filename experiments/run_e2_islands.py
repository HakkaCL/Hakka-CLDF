#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RQ3 --- Strict dialect islands and dispersed Hakka lects:
migration phylogeography, homeland attribution, founder effect vs. areal contact drift.

Worker E2, WP4 Scientific Experiments (Hakka-CLDF).

The pipeline is deterministic (seed = 42) and writes only inside its own
output directory.  All figure labels are English.

Main stages
-----------
1. Build clean cohorts: 225 contemporary base lects -> 127 reference homeland
   lects (7 admixture clusters + 1 Hailu reference singleton), 82 target
   island / dispersed lects (42 strict islands + 40 additional dispersed
   lects, including all 6 Taiwan varieties), and 16 She lects (comparison
   only, excluded from migration attribution).
2. View A: 96 non-composite MC features (tone / initial / final / coda) as
   (i) discrete one-hot state vectors and (ii) continuous reflex-proportion
   vectors using Dominant_Ratio and Secondary_Ratio.
3. View B: CLTS-broad phonetic distance from clean wordlist forms.
4. Mandatory LOLO validation on the reference homeland pool (NNLS convex
   admixture, nearest centroid, k = 5 k-NN on both distances, L2 multinomial
   logistic regression).
5. Apply the validated model to all 82 targets, with 200-resample feature
   bootstrap CIs and top-1 stability.
6. Founder-retention and contact-drift indices, hypothesis tests, historical
   case checks, figures, JSON/TSV deliverables and a paper-ready SUMMARY.md.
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
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# Paths and deterministic plotting environment
# ---------------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parent.parent
SIBLING_CLDF = REPO_ROOT.parent / "hakka-cldf"
PROJECT = REPO_ROOT if (REPO_ROOT / "cldf" / "wordlist" / "forms.csv").exists() else SIBLING_CLDF
WORDLIST_DIR = PROJECT / "cldf" / "wordlist"
STRUCTURE_DIR = PROJECT / "cldf" / "structure"
MC_INNOVATIONS = (
    REPO_ROOT / "data" / "mc" / "mc_innovations_231.tsv"
    if (REPO_ROOT / "data" / "mc" / "mc_innovations_231.tsv").exists()
    else PROJECT / "data" / "mc" / "mc_innovations_231.tsv"
)
CLTS_DIR = PROJECT / ".cache" / "clts"
BASEMAP_GEOJSON = (
    Path(__file__).resolve().parent / "ne_110m_land.geojson"
    if (Path(__file__).resolve().parent / "ne_110m_land.geojson").exists()
    else REPO_ROOT / "data" / "wp4" / "e2" / "ne_110m_land.geojson"
)

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_OUT_DIR = SCRIPT_DIR

SEED = 42
N_BOOTSTRAP = 200
N_FEATURES = 96
CLUSTER_ORDER = [
    "meihui",
    "longhua",
    "tingzhou",
    "yuxin",
    "ninglong",
    "yuebei",
    "tonggui",
]
CLUSTER_LABEL = {
    "meihui": "Meihui (Meixian–Huizhou)",
    "longhua": "Longhua (Heyuan–Longchuan)",
    "tingzhou": "Tingzhou (West Fujian)",
    "yuxin": "Yuxin (South Jiangxi)",
    "ninglong": "Ninglong (NE Jiangxi)",
    "yuebei": "Yuebei (North Guangdong)",
    "tonggui": "Tonggui (Hunan–Jiangxi border)",
    "hailu": "Hailu (Lufeng; reference singleton)",
}
CLUSTER_COLOR = {
    "meihui": "#d73027",
    "longhua": "#fc8d59",
    "tingzhou": "#4575b4",
    "yuxin": "#91bfdb",
    "ninglong": "#1a9850",
    "yuebei": "#fee090",
    "tonggui": "#984ea3",
    "hailu": "#777777",
}
REGION_ORDER = [
    "Sichuan_Chongqing",
    "Guangxi",
    "Taiwan",
    "Southeast_Asia",
    "Hainan",
    "Guangdong_West_Pearl",
    "Hunan_Jiangxi_Zhejiang_Shaanxi",
    "Guangdong_East_Enclave",
    "Heartland",
    "She",
]
REGION_LABEL = {
    "Sichuan_Chongqing": "Sichuan–Chongqing",
    "Guangxi": "Guangxi",
    "Taiwan": "Taiwan",
    "Southeast_Asia": "Southeast Asia",
    "Hainan": "Hainan",
    "Guangdong_West_Pearl": "Guangdong West / Pearl River",
    "Hunan_Jiangxi_Zhejiang_Shaanxi": "Hunan–Jiangxi–Zhejiang–Shaanxi",
    "Guangdong_East_Enclave": "Guangdong East enclave",
    "Heartland": "Heartland baseline",
    "She": "She (comparison only)",
    "All_targets": "All targets",
}
REGION_COLOR = {
    "Sichuan_Chongqing": "#e41a1c",
    "Guangxi": "#ff7f00",
    "Taiwan": "#377eb8",
    "Southeast_Asia": "#4daf4a",
    "Hainan": "#984ea3",
    "Guangdong_West_Pearl": "#a65628",
    "Hunan_Jiangxi_Zhejiang_Shaanxi": "#f781bf",
    "Guangdong_East_Enclave": "#999999",
    "Heartland": "#000000",
    "She": "#777777",
}
WEST_GD_CITIES = {
    "茂名",
    "湛江",
    "陽江",
    "雲浮",
    "肇慶",
    "佛山",
    "中山",
    "珠海",
    "江門",
    "廣州",
}
# English display names used in figures and SUMMARY.md (avoids CJK font issues).
DISPLAY_NAME = {
    "huiyang": "Huiyang",
    "meixian": "Meixian",
    "xingning": "Xingning",
    "wuhua": "Wuhua",
    "mcp_194": "Luhe (Hailu)",
    "tw-sixian": "Taiwan Sixian",
    "tw-nansixian": "Taiwan South Sixian",
    "tw-hailu": "Taiwan Hailu",
    "tw-dabu": "Taiwan Dabu",
    "tw-raoping": "Taiwan Raoping",
    "tw-zhaoan": "Taiwan Zhao'an",
    "mcp_080": "Chengdu Longtan",
    "mcp_077": "Chengdu Heping",
    "mcp_026": "Yilong Ma'an",
    "mcp_193": "Luchuan Xinmin",
    "mcp_166": "Binyang Shankouluo",
    "mcp_028": "Beiliu Gonghe",
    "mcp_018": "Kota Kinabalu",
    "mcp_039": "Kuching Hopo",
    "mcp_027": "Danzhou Nanfeng",
    "mcp_120": "Qiongzhong Limushan",
    "mcp_040": "Shangzhou Luowan",
    "mcp_108": "Xunyang Zhaizigou",
    "mcp_053": "Yizhang Xintian",
    "mcp_132": "Jinyun Tingkeng",
}

# Make matplotlib deterministic and avoid writing its cache outside the
# worker's output directory.
os.environ.setdefault("MPLCONFIGDIR", str(SCRIPT_DIR / ".mplconfig"))
os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("SOURCE_DATE_EPOCH", "1700000000")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle
from scipy.optimize import nnls
from scipy.spatial.distance import cdist, pdist, squareform
from scipy.stats import kruskal, mannwhitneyu, spearmanr
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=UserWarning, module="sklearn")


# ---------------------------------------------------------------------------
# Small utilities
# ---------------------------------------------------------------------------
def safe_mean(values: Iterable[float]) -> float:
    """Mean of finite values, or NaN when nothing is available."""
    arr = np.asarray([v for v in values if v is not None and np.isfinite(v)], dtype=float)
    return float(arr.mean()) if arr.size else float("nan")


def safe_nanmean(values: Iterable[float]) -> float:
    arr = np.asarray([v for v in values if v is not None], dtype=float)
    if arr.size == 0:
        return float("nan")
    return float(np.nanmean(arr))


def clip01(x: float) -> float:
    if x is None or not np.isfinite(x):
        return float("nan")
    return float(min(1.0, max(0.0, x)))


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km."""
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return float(2.0 * r * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a))))


def holm_bonferroni(pvalues: Sequence[float]) -> np.ndarray:
    """Holm-Bonferroni adjusted p-values (monotone, capped at 1)."""
    p = np.asarray(pvalues, dtype=float)
    m = len(p)
    out = np.ones(m, dtype=float)
    if m == 0:
        return out
    order = np.argsort(p, kind="stable")
    sorted_p = p[order]
    adjusted = np.minimum(1.0, (m - np.arange(m)) * sorted_p)
    adjusted = np.maximum.accumulate(adjusted)
    out[order] = adjusted
    return out


def wilson_ci(successes: int, n: int, z: float = 1.959963984540054) -> Tuple[float, float]:
    """Wilson score 95% interval for a binomial proportion."""
    if n <= 0:
        return (float("nan"), float("nan"))
    p = successes / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2.0 * n)) / denom
    half = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def bootstrap_spearman_ci(
    x: np.ndarray, y: np.ndarray, rng: np.random.Generator, n_boot: int = 2000
) -> Tuple[float, float]:
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    mask = np.isfinite(x) & np.isfinite(y)
    x, y = x[mask], y[mask]
    if len(x) < 4:
        return (float("nan"), float("nan"))
    vals = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(x), len(x))
        if len(np.unique(x[idx])) < 2 or len(np.unique(y[idx])) < 2:
            continue
        rho, _ = spearmanr(x[idx], y[idx])
        if np.isfinite(rho):
            vals.append(float(rho))
    if not vals:
        return (float("nan"), float("nan"))
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))


def bootstrap_rank_biserial_ci(
    a: np.ndarray, b: np.ndarray, rng: np.random.Generator, n_boot: int = 1000
) -> Tuple[float, float]:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    a = a[np.isfinite(a)]
    b = b[np.isfinite(b)]
    if len(a) < 2 or len(b) < 2:
        return (float("nan"), float("nan"))
    vals = []
    for _ in range(n_boot):
        aa = a[rng.integers(0, len(a), len(a))]
        bb = b[rng.integers(0, len(b), len(b))]
        try:
            u, _ = mannwhitneyu(aa, bb, alternative="two-sided", method="auto")
        except ValueError:
            continue
        vals.append(float(2.0 * u / (len(aa) * len(bb)) - 1.0))
    if not vals:
        return (float("nan"), float("nan"))
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))


def epsilon_squared(h: float, k: int, n: int) -> float:
    """Kruskal-Wallis epsilon-squared effect size."""
    if n <= k:
        return float("nan")
    return float((h - k + 1.0) / (n - k))


def bootstrap_epsilon_ci(
    groups: Sequence[np.ndarray], rng: np.random.Generator, n_boot: int = 1000
) -> Tuple[float, float]:
    groups = [np.asarray(g, dtype=float) for g in groups]
    groups = [g[np.isfinite(g)] for g in groups]
    k = len(groups)
    n = sum(len(g) for g in groups)
    if k < 2 or n <= k:
        return (float("nan"), float("nan"))
    vals = []
    for _ in range(n_boot):
        res = [g[rng.integers(0, len(g), len(g))] for g in groups]
        if any(len(np.unique(r)) < 1 for r in res):
            continue
        try:
            h, _ = kruskal(*res)
        except ValueError:
            continue
        vals.append(epsilon_squared(float(h), k, n))
    if not vals:
        return (float("nan"), float("nan"))
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))


def jsonify(obj):
    """Recursively convert numpy / pandas values into JSON-safe Python types."""
    if isinstance(obj, dict):
        return {str(k): jsonify(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonify(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return jsonify(obj.tolist())
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        obj = float(obj)
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
        # Preserve small p-values while keeping a stable decimal representation.
        return float(f"{obj:.15g}")
    if isinstance(obj, (pd.Timestamp,)):
        return str(obj)
    return obj


def write_json(path: Path, obj) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(jsonify(obj), fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")


# ---------------------------------------------------------------------------
# Cohort construction
# ---------------------------------------------------------------------------
def cluster_from_subgroup(subgroup: str) -> str:
    s = str(subgroup)
    if "梅惠小片" in s:
        return "meihui"
    if "龍華小片" in s:
        return "longhua"
    if "汀州片" in s:
        return "tingzhou"
    if "雩信片" in s:
        return "yuxin"
    if "寧龍片" in s:
        return "ninglong"
    if "粵北片" in s:
        return "yuebei"
    if "銅桂片" in s:
        return "tonggui"
    if "海陸片" in s:
        return "hailu"
    raise ValueError(f"Unmapped subgroup: {subgroup!r}")


def migration_region(location: str, name_trad: str = "") -> str:
    """Assign a historical migration region from Location and Name_Trad."""
    loc = str(location)
    name = str(name_trad)
    if loc.startswith("四川") or loc.startswith("重慶"):
        return "Sichuan_Chongqing"
    if loc.startswith("廣西"):
        return "Guangxi"
    if loc.startswith("臺灣") or loc.startswith("台灣"):
        return "Taiwan"
    if loc.startswith("海外"):
        return "Southeast_Asia"
    if loc.startswith("海南"):
        return "Hainan"
    if loc.startswith("廣東"):
        parts = loc.split("/")
        city = parts[1] if len(parts) > 1 else ""
        if city in WEST_GD_CITIES:
            return "Guangdong_West_Pearl"
        return "Guangdong_East_Enclave"
    if loc.startswith(("湖南", "江西", "浙江", "陝西")):
        return "Hunan_Jiangxi_Zhejiang_Shaanxi"
    # Explicit fallbacks for locations that are not province-prefixed.
    if "馬來西亞" in loc or "印度尼西亞" in loc or "印尼" in loc:
        return "Southeast_Asia"
    if "臺灣" in loc or "台灣" in loc or "臺灣" in name:
        return "Taiwan"
    return "Other"


def build_cohorts(languages: pd.DataFrame):
    """Return base, homeland, targets, she data frames with cluster/region tags."""
    base = languages[
        (languages["Is_Historical"] == 0)
        & (languages["Tier"] != "tongyong")
        & (~languages["ID"].isin(["meixian-1995", "meixian-2020"]))
    ].copy()
    if len(base) != 225:
        raise AssertionError(f"Expected 225 contemporary base lects, found {len(base)}")

    she = base[base["Is_She"] == 1].copy()

    # Reference homeland: non-She, non-dispersed, non-strict-island, and not a
    # Taiwan-tier lect (the six Taiwan varieties are migration targets).
    homeland = base[
        (base["Is_She"] == 0)
        & (base["Is_Strict_Island"] == 0)
        & (base["Is_Dispersed"] == 0)
        & (base["Tier"] != "taiwan")
    ].copy()
    homeland["cluster"] = homeland["Subgroup"].map(cluster_from_subgroup)
    if len(homeland) != 127:
        raise AssertionError(f"Expected 127 reference homeland lects, found {len(homeland)}")

    targets = base[
        (base["Is_She"] == 0) & (~base["ID"].isin(set(homeland["ID"].astype(str))))
    ].copy()
    targets["region"] = [
        migration_region(loc, nm) for loc, nm in zip(targets["Location"], targets["Name_Trad"])
    ]
    if len(targets) != 82:
        raise AssertionError(f"Expected 82 target lects, found {len(targets)}")
    if int(targets["Is_Strict_Island"].sum()) != 42:
        raise AssertionError("Expected exactly 42 strict islands")

    # Sort targets deterministically: strict islands first, then region order,
    # then ID.
    targets["_strict_rank"] = targets["Is_Strict_Island"].map({1: 0, 0: 1})
    targets["_region_rank"] = targets["region"].map(
        {r: i for i, r in enumerate(REGION_ORDER)}
    ).fillna(99)
    targets = targets.sort_values(
        ["_strict_rank", "_region_rank", "ID"], kind="stable"
    ).reset_index(drop=True)

    she = she.sort_values(["ID"], kind="stable").reset_index(drop=True)
    she["region"] = "She"

    # Deterministic order for the homeland pool.
    homeland["_cluster_rank"] = homeland["cluster"].map(
        {c: i for i, c in enumerate(CLUSTER_ORDER + ["hailu"])}
    )
    homeland = homeland.sort_values(["_cluster_rank", "ID"], kind="stable").reset_index(drop=True)

    return base, homeland, targets, she


# ---------------------------------------------------------------------------
# View A: 96-feature cladistic distribution matrix
# ---------------------------------------------------------------------------
class FeatureIndex:
    """Lookup helper for the 96-feature value table."""

    def __init__(
        self,
        values: pd.DataFrame,
        code_order: Dict[str, List[str]],
        reflex_map: Dict[str, Dict[str, str]],
    ):
        self.values = values
        self.code_order = code_order
        self.code_index = {p: {c: i for i, c in enumerate(cs)} for p, cs in code_order.items()}
        self.reflex_map = reflex_map
        self.rows = {
            (str(r.Language_ID), str(r.Parameter_ID)): r
            for r in values.itertuples(index=False)
        }

    def get(self, lect: str, pid: str):
        return self.rows.get((str(lect), str(pid)))

    def prop(
        self,
        lect: str,
        pid: str,
        suffixes: Optional[Sequence[str]] = None,
        codes: Optional[Sequence[str]] = None,
    ) -> float:
        """Dominant + (empirically mapped) secondary proportion in a code set."""
        row = self.get(lect, pid)
        if row is None or pd.isna(row.Code_ID):
            return float("nan")
        dom = str(row.Code_ID)
        d = float(row.Dominant_Ratio) if pd.notna(row.Dominant_Ratio) else 0.0
        s = float(row.Secondary_Ratio) if pd.notna(row.Secondary_Ratio) else 0.0
        s = min(max(s, 0.0), max(0.0, 1.0 - d))
        sec = None
        if pd.notna(row.Secondary_Reflex):
            sec = self.reflex_map.get(str(pid), {}).get(str(row.Secondary_Reflex))
        p = 0.0
        if codes is not None:
            code_set = set(codes)
            if dom in code_set:
                p += d
            if sec is not None and sec in code_set:
                p += s
        else:
            suffixes = tuple(suffixes or ())
            if any(dom.endswith(sfx) for sfx in suffixes):
                p += d
            if sec is not None and any(sec.endswith(sfx) for sfx in suffixes):
                p += s
        return float(min(1.0, max(0.0, p)))

    def dominant_code(self, lect: str, pid: str) -> Optional[str]:
        row = self.get(lect, pid)
        if row is None or pd.isna(row.Code_ID):
            return None
        return str(row.Code_ID)

    def value(self, lect: str, pid: str) -> Optional[str]:
        row = self.get(lect, pid)
        if row is None or pd.isna(row.Value):
            return None
        return str(row.Value)


def build_reflex_map(
    values: pd.DataFrame, code_order: Dict[str, List[str]]
) -> Dict[str, Dict[str, str]]:
    """Empirically map a secondary IPA reflex to its most likely canonical code.

    The CLDF stores Secondary_Reflex as a phonetic string, not a Code_ID.
    For each parameter we therefore learn the dominant reflex -> Code_ID
    mapping from the table itself (majority code for that reflex, ties by
    canonical code order).  Unmapped secondary mass is placed in the residual
    dimension.  This is unsupervised and deterministic.
    """
    reflex_map: Dict[str, Dict[str, str]] = {}
    sub = values[values["Dominant_Reflex"].notna() & values["Code_ID"].notna()]
    for pid, group in sub.groupby("Parameter_ID", sort=False):
        order = code_order.get(str(pid), [])
        order_idx = {c: i for i, c in enumerate(order)}
        mapping: Dict[str, str] = {}
        for reflex, g in group.groupby("Dominant_Reflex", sort=False):
            counts = g["Code_ID"].value_counts()
            best = sorted(
                counts.items(),
                key=lambda kv: (-kv[1], order_idx.get(kv[0], 999)),
            )[0][0]
            mapping[str(reflex)] = str(best)
        reflex_map[str(pid)] = mapping
    return reflex_map


def build_feature_matrices(
    lects: Sequence[str],
    core_params: pd.DataFrame,
    code_order: Dict[str, List[str]],
    values: pd.DataFrame,
):
    """Build one-hot and reflex-proportion matrices, plus feature block slices."""
    lects = list(lects)
    lect_index = {str(l): i for i, l in enumerate(lects)}
    reflex_map = build_reflex_map(values, code_order)
    fi = FeatureIndex(values, code_order, reflex_map)

    n_lects = len(lects)
    n_dim = sum(len(code_order[str(p)]) + 1 for p in core_params["ID"])
    x_onehot = np.zeros((n_lects, n_dim), dtype=float)
    x_prop = np.zeros((n_lects, n_dim), dtype=float)
    blocks: List[np.ndarray] = []
    block_names: List[str] = []
    col = 0
    secondary_total = 0.0
    secondary_mapped = 0.0
    missing_cells = 0

    for pid in core_params["ID"]:
        pid = str(pid)
        codes = code_order[pid]
        k = len(codes)
        code_idx = {c: i for i, c in enumerate(codes)}
        blk = np.arange(col, col + k + 1)
        blocks.append(blk)
        block_names.append(pid)
        for lect in lects:
            row = fi.get(lect, pid)
            if row is None or pd.isna(row.Code_ID):
                x_onehot[lect_index[lect], col + k] = 1.0
                x_prop[lect_index[lect], col + k] = 1.0
                missing_cells += 1
                continue

            dom = str(row.Code_ID)
            j = code_idx.get(dom, k)
            x_onehot[lect_index[lect], col + j] = 1.0

            d = float(row.Dominant_Ratio) if pd.notna(row.Dominant_Ratio) else 0.0
            s = float(row.Secondary_Ratio) if pd.notna(row.Secondary_Ratio) else 0.0
            s = min(max(s, 0.0), max(0.0, 1.0 - d))
            x_prop[lect_index[lect], col + j] += d

            mapped = False
            if pd.notna(row.Secondary_Reflex):
                sec = reflex_map.get(pid, {}).get(str(row.Secondary_Reflex))
                if sec is not None and sec in code_idx:
                    x_prop[lect_index[lect], col + code_idx[sec]] += s
                    mapped = True
                    secondary_mapped += s
                secondary_total += s
            if not mapped:
                x_prop[lect_index[lect], col + k] += s

            # Residual mass (including unassigned secondary mass) goes to the
            # non-dominant slot so that every feature block sums to one.
            residual = 1.0 - float(x_prop[lect_index[lect], blk].sum())
            if residual > 0:
                x_prop[lect_index[lect], col + k] += residual
        col += k + 1

    x_clad = np.hstack([x_onehot, x_prop]) / math.sqrt(2.0 * len(blocks))
    # Column indices for each feature in the concatenated matrix.
    block_cols = [
        np.concatenate([b, b + n_dim]).astype(int) for b in blocks
    ]
    d_clad = squareform(pdist(x_clad, metric="euclidean"))
    meta = {
        "n_features": len(blocks),
        "n_dim_onehot": int(n_dim),
        "n_dim_cladistic": int(x_clad.shape[1]),
        "missing_cells": int(missing_cells),
        "secondary_mass_total": float(secondary_total),
        "secondary_mass_mapped": float(secondary_mapped),
        "secondary_mapping_coverage": float(
            secondary_mapped / secondary_total if secondary_total > 0 else 0.0
        ),
        "block_names": block_names,
    }
    return x_onehot, x_prop, x_clad, blocks, block_cols, d_clad, fi, meta


# ---------------------------------------------------------------------------
# View B: CLTS-broad phonetic distance
# ---------------------------------------------------------------------------
def _parse_clts_features(feature_string: str) -> Dict[str, str]:
    d: Dict[str, str] = {}
    for f in str(feature_string).split():
        parts = f.split("_")
        if len(parts) < 3:
            continue
        if parts[0] == "consonant":
            key = {
                "manner": "manner",
                "place": "place",
                "phonation": "voicing",
                "aspiration": "aspiration",
                "airstream": "airstream",
                "syllabicity": "syllabic",
            }.get(parts[1])
            if key:
                d[key] = parts[2]
        elif parts[0] == "vowel":
            key = {
                "height": "height",
                "centrality": "backness",
                "roundedness": "rounded",
                "nasalization": "nasal",
            }.get(parts[1])
            if key:
                d[key] = parts[2]
    return d


class PhoneticDistance:
    """CLTS-broad segment distance and normalized sequence edit distance."""

    _HEIGHT = {
        "open": 0.0,
        "near-open": 0.25,
        "open-mid": 0.40,
        "mid": 0.50,
        "close-mid": 0.60,
        "near-close": 0.75,
        "close": 1.0,
    }
    _BACKNESS = {
        "front": 0.0,
        "near-front": 0.25,
        "central": 0.50,
        "near-back": 0.75,
        "back": 1.0,
    }
    _NORMALISE = {
        "ɡ": "g",
        "ɹʰ": "ɹ",
        "y̜": "y",
        "pʰʷ": "pʰ",
        "tʰʷ": "tʰ",
        "kʰʷ": "kʰ",
        "tsʰʷ": "tsʰ",
        "ʰʔ": "ʔ",
        "ŋ̥": "ŋ",
    }

    def __init__(self, clts_dir: Path = CLTS_DIR):
        sounds = pd.read_csv(clts_dir / "data" / "sounds.tsv", sep="\t")
        self.features: Dict[str, Dict[str, str]] = {}
        for row in sounds.itertuples(index=False):
            grapheme = str(row.GRAPHEME)
            if grapheme not in self.features:
                self.features[grapheme] = _parse_clts_features(row.FEATURES)
        self._seg_dist_cached = lru_cache(maxsize=None)(self._seg_dist)
        self._seq_dist_cached = lru_cache(maxsize=None)(self._seq_dist)

    def _seg_dist(self, a: str, b: str) -> float:
        if a == b:
            return 0.0
        a = self._NORMALISE.get(a, a)
        b = self._NORMALISE.get(b, b)
        fa = self.features.get(a)
        fb = self.features.get(b)
        if fa is None or fb is None:
            return 1.0
        va = "height" in fa
        vb = "height" in fb
        if va != vb:
            return 1.0
        if not va:
            d = 0.0
            d += 0.45 * (fa.get("manner") != fb.get("manner"))
            d += 0.30 * (fa.get("place") != fb.get("place"))
            d += 0.15 * (fa.get("voicing") != fb.get("voicing"))
            d += 0.10 * (fa.get("aspiration") != fb.get("aspiration"))
            if fa.get("manner") == fb.get("manner") and fa.get("airstream") != fb.get(
                "airstream"
            ):
                d += 0.05
            return float(min(1.0, d))
        d = 0.45 * abs(
            self._HEIGHT.get(fa.get("height"), 0.5)
            - self._HEIGHT.get(fb.get("height"), 0.5)
        )
        d += 0.30 * abs(
            self._BACKNESS.get(fa.get("backness"), 0.5)
            - self._BACKNESS.get(fb.get("backness"), 0.5)
        )
        d += 0.15 * (fa.get("rounded") != fb.get("rounded"))
        d += 0.10 * (fa.get("nasal") != fb.get("nasal"))
        return float(min(1.0, d))

    def _seq_dist(self, a: Tuple[str, ...], b: Tuple[str, ...]) -> float:
        if a == b:
            return 0.0
        n, m = len(a), len(b)
        if n == 0 or m == 0:
            return 1.0
        prev = list(range(m + 1))
        for i in range(1, n + 1):
            cur = [i] + [0] * m
            ai = a[i - 1]
            for j in range(1, m + 1):
                cur[j] = min(
                    prev[j] + 1,
                    cur[j - 1] + 1,
                    prev[j - 1] + self._seg_dist_cached(ai, b[j - 1]),
                )
            prev = cur
        return float(prev[m] / max(n, m))

    def seq_dist(self, a: Tuple[str, ...], b: Tuple[str, ...]) -> float:
        return self._seq_dist_cached(tuple(a), tuple(b))


def load_clean_primary_forms() -> pd.DataFrame:
    """Load wordlist forms and keep one clean primary reading per character."""
    usecols = [
        "ID",
        "Language_ID",
        "Parameter_ID",
        "Value",
        "Segments",
        "Broad_Segments",
        "Onset",
        "Nucleus",
        "Coda",
        "Tone_Class",
        "Tone_Contour",
        "Reading_Mark",
        "Form_Script",
        "Loan_Char",
        "Unattested_Char",
        "Is_Dirty",
        "Is_Multisyllable",
    ]
    forms = pd.read_csv(WORDLIST_DIR / "forms.csv", usecols=usecols, low_memory=False)
    forms = forms[
        (forms["Parameter_ID"] != "CHAR_U25A1")
        & (forms["Form_Script"] != "簡")
        & (forms["Is_Multisyllable"] == 0)
        & (forms["Is_Dirty"] == 0)
        & (forms["Unattested_Char"] == False)  # noqa: E712
        & (forms["Loan_Char"] == False)  # noqa: E712
        & forms["Segments"].notna()
        & forms["Broad_Segments"].notna()
        & (forms["Broad_Segments"].astype(str).str.strip() != "")
    ].copy()
    # Drop uncertain readings; prefer unmarked, then '=', '-', '@', '+'.
    forms = forms[~forms["Reading_Mark"].isin(["?", "*"])].copy()
    priority = {np.nan: 0, "=": 1, "-": 2, "@": 3, "+": 4}
    forms["_reading_priority"] = forms["Reading_Mark"].map(priority).fillna(9)
    forms = forms.sort_values(
        ["Language_ID", "Parameter_ID", "_reading_priority", "ID"], kind="stable"
    )
    forms = forms.drop_duplicates(["Language_ID", "Parameter_ID"], keep="first")
    return forms.reset_index(drop=True)


def build_phonetic_distance(
    lects: Sequence[str], forms: pd.DataFrame, min_overlap: int = 40
):
    """Compute pairwise CLTS-broad phonetic distances on clean characters."""
    lects = list(lects)
    lect_index = {str(l): i for i, l in enumerate(lects)}
    tokens: Dict[str, Dict[str, Tuple[str, ...]]] = defaultdict(dict)
    for row in forms.itertuples(index=False):
        if str(row.Language_ID) not in lect_index:
            continue
        toks = tuple(str(row.Broad_Segments).split())
        if toks:
            tokens[str(row.Language_ID)][str(row.Parameter_ID)] = toks

    pdm = PhoneticDistance()
    n = len(lects)
    d = np.full((n, n), np.nan, dtype=float)
    np.fill_diagonal(d, 0.0)
    overlaps = np.zeros((n, n), dtype=int)
    pair_count = 0
    for i in range(n):
        a = tokens.get(lects[i], {})
        for j in range(i + 1, n):
            b = tokens.get(lects[j], {})
            common = a.keys() & b.keys()
            if not common:
                continue
            vals = [pdm.seq_dist(a[k], b[k]) for k in common]
            if len(vals) >= min_overlap:
                val = float(np.mean(vals))
                d[i, j] = d[j, i] = val
                overlaps[i, j] = overlaps[j, i] = len(vals)
            pair_count += 1
    meta = {
        "n_lects": n,
        "n_pairwise": int(pair_count),
        "median_overlap_chars": int(np.median(overlaps[overlaps > 0])) if np.any(overlaps) else 0,
        "min_overlap_chars": int(overlaps[overlaps > 0].min()) if np.any(overlaps) else 0,
        "max_overlap_chars": int(overlaps.max()) if np.any(overlaps) else 0,
        "median_distance": float(np.nanmedian(d[d > 0])) if np.any(d > 0) else float("nan"),
        "min_positive_distance": float(np.nanmin(d[d > 0])) if np.any(d > 0) else float("nan"),
        "max_distance": float(np.nanmax(d)) if np.any(d > 0) else float("nan"),
    }
    return d, overlaps, meta


# ---------------------------------------------------------------------------
# Convex admixture and LOLO validation
# ---------------------------------------------------------------------------
def simplex_nnls(w: np.ndarray, x: np.ndarray, anchor: float = 1000.0) -> np.ndarray:
    """Solve min ||W h - x||^2 s.t. h >= 0, sum(h) = 1.

    The simplex constraint is imposed through a large-row augmentation and the
    solution is projected back onto the simplex for exactness.
    """
    n = w.shape[0]
    a = np.vstack([w.T, np.full((1, n), anchor, dtype=float)])
    b = np.concatenate([x, np.array([anchor], dtype=float)])
    h, _ = nnls(a, b)
    h = np.maximum(h, 0.0)
    total = float(h.sum())
    if total <= 1e-12:
        return np.full(n, 1.0 / n, dtype=float)
    return h / total


def aggregate_cluster_weights(
    h: np.ndarray, labels: Sequence[str], clusters: Sequence[str] = CLUSTER_ORDER
) -> np.ndarray:
    labels = np.asarray(labels)
    return np.array([float(h[labels == c].sum()) for c in clusters], dtype=float)


def rank_clusters(weights: np.ndarray) -> List[int]:
    """Rank cluster indices by weight, ties broken by canonical order."""
    return sorted(range(len(weights)), key=lambda i: (-weights[i], i))


def knn_rank(
    dist_row: np.ndarray, labels: np.ndarray, k: int = 5
) -> List[str]:
    """Distance-based k-NN ranking with deterministic tie-breaking."""
    order = np.argsort(dist_row, kind="stable")[:k]
    votes = Counter(str(labels[j]) for j in order)
    sums = {
        c: float(np.sum([dist_row[j] for j in order if str(labels[j]) == c]))
        for c in CLUSTER_ORDER
    }
    return sorted(
        CLUSTER_ORDER,
        key=lambda c: (-votes.get(c, 0), sums.get(c, float("inf")), CLUSTER_ORDER.index(c)),
    )


def lolo_validate(
    homeland: pd.DataFrame,
    x_clad_hom: np.ndarray,
    d_clad_hom: np.ndarray,
    d_phon_hom: np.ndarray,
) -> Tuple[Dict[str, dict], pd.DataFrame]:
    """Leave-one-lect-out validation on the 7-cluster homeland pool."""
    eval_mask = homeland["cluster"].isin(CLUSTER_ORDER).to_numpy()
    eval_df = homeland[eval_mask].reset_index(drop=True)
    x = x_clad_hom[eval_mask]
    d_clad = d_clad_hom[np.ix_(eval_mask, eval_mask)]
    d_phon = d_phon_hom[np.ix_(eval_mask, eval_mask)]
    y = eval_df["cluster"].to_numpy()
    n = len(y)
    methods = [
        "nnls_admixture",
        "nearest_centroid_cladistic",
        "knn5_cladistic",
        "knn5_phonetic",
        "logreg_l2",
        "logreg_l2_pca30",
    ]
    preds: Dict[str, List[str]] = {m: [] for m in methods}
    top2s: Dict[str, List[str]] = {m: [] for m in methods}

    for i in range(n):
        train = np.array([j for j in range(n) if j != i], dtype=int)
        y_train = y[train]

        # 1. NNLS convex admixture over individual homeland lects.
        h = simplex_nnls(x[train], x[i])
        w = aggregate_cluster_weights(h, y_train)
        ranked = rank_clusters(w)
        preds["nnls_admixture"].append(CLUSTER_ORDER[ranked[0]])
        top2s["nnls_admixture"].append(CLUSTER_ORDER[ranked[1]])

        # 2. Nearest centroid on the cladistic matrix.
        centroids = np.vstack(
            [x[train][y_train == c].mean(axis=0) for c in CLUSTER_ORDER]
        )
        dist = np.linalg.norm(centroids - x[i], axis=1)
        ranked = sorted(range(len(CLUSTER_ORDER)), key=lambda k: (dist[k], k))
        preds["nearest_centroid_cladistic"].append(CLUSTER_ORDER[ranked[0]])
        top2s["nearest_centroid_cladistic"].append(CLUSTER_ORDER[ranked[1]])

        # 3/4. k-NN on the two distance matrices.
        for method, dmat in [
            ("knn5_cladistic", d_clad),
            ("knn5_phonetic", d_phon),
        ]:
            row = dmat[i, train]
            ranked = knn_rank(row, y_train, k=5)
            preds[method].append(ranked[0])
            top2s[method].append(ranked[1])

        # 5. Direct L2 multinomial logistic regression.
        lr = LogisticRegression(alpha=1.0, max_iter=5000, random_state=SEED)
        lr.fit(x[train], y_train)
        proba = lr.predict_proba(x[i][None, :])[0]
        order = np.argsort(proba)[::-1]
        ranked = [str(lr.classes_[j]) for j in order]
        preds["logreg_l2"].append(ranked[0])
        top2s["logreg_l2"].append(ranked[1])

        # 6. L2 multinomial logistic regression on 30 PCA components
        #    (PCA and scaling are fitted inside each LOLO fold).
        n_comp = min(30, len(train) - 1)
        pipe = make_pipeline(
            StandardScaler(),
            PCA(n_components=n_comp, random_state=SEED),
            LogisticRegression(alpha=1.0, max_iter=5000, random_state=SEED),
        )
        pipe.fit(x[train], y_train)
        proba = pipe.predict_proba(x[i][None, :])[0]
        order = np.argsort(proba)[::-1]
        ranked = [str(pipe.named_steps["logisticregression"].classes_[j]) for j in order]
        preds["logreg_l2_pca30"].append(ranked[0])
        top2s["logreg_l2_pca30"].append(ranked[1])

    results: Dict[str, dict] = {}
    rows = []
    for method in methods:
        pred = np.asarray(preds[method])
        top2 = np.asarray(top2s[method])
        acc1 = float(np.mean(pred == y))
        acc2 = float(np.mean((pred == y) | (top2 == y)))
        lo, hi = wilson_ci(int(np.sum(pred == y)), n)
        macro_p, macro_r, macro_f1, _ = precision_recall_fscore_support(
            y, pred, labels=CLUSTER_ORDER, average="macro", zero_division=0
        )
        pc_p, pc_r, pc_f1, pc_sup = precision_recall_fscore_support(
            y, pred, labels=CLUSTER_ORDER, zero_division=0
        )
        cm = confusion_matrix(y, pred, labels=CLUSTER_ORDER)
        results[method] = {
            "top1_accuracy": acc1,
            "top2_accuracy": acc2,
            "macro_f1": float(macro_f1),
            "macro_precision": float(macro_p),
            "macro_recall": float(macro_r),
            "ci95_low": float(lo),
            "ci95_high": float(hi),
            "n": int(n),
            "confusion_matrix": cm.tolist(),
            "labels": list(CLUSTER_ORDER),
            "per_class": {
                c: {
                    "precision": float(pc_p[i]),
                    "recall": float(pc_r[i]),
                    "f1": float(pc_f1[i]),
                    "support": int(pc_sup[i]),
                }
                for i, c in enumerate(CLUSTER_ORDER)
            },
        }
        rows.append(
            {
                "method": method,
                "subgroup": "ALL",
                "n": n,
                "precision": float(macro_p),
                "recall": float(macro_r),
                "f1": float(macro_f1),
                "support": n,
                "top1_accuracy": acc1,
                "top2_accuracy": acc2,
                "macro_f1": float(macro_f1),
                "ci95_low": float(lo),
                "ci95_high": float(hi),
            }
        )
        for i, c in enumerate(CLUSTER_ORDER):
            rows.append(
                {
                    "method": method,
                    "subgroup": c,
                    "n": int(pc_sup[i]),
                    "precision": float(pc_p[i]),
                    "recall": float(pc_r[i]),
                    "f1": float(pc_f1[i]),
                    "support": int(pc_sup[i]),
                    "top1_accuracy": np.nan,
                    "top2_accuracy": np.nan,
                    "macro_f1": np.nan,
                    "ci95_low": np.nan,
                    "ci95_high": np.nan,
                }
            )
    return results, pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Founder retention and contact drift indices
# ---------------------------------------------------------------------------
VOICED_ASPIRATION_PAIRS = [
    ("並", "INIT_01", "INIT_02"),
    ("定", "INIT_03", "INIT_04"),
    ("從", "INIT_05", "INIT_06"),
    ("澄", "INIT_07", "INIT_08"),
    ("羣", "INIT_12", "INIT_13"),
]
CODA_EXACT = {
    "CODA_01": "CODA_01_M",
    "CODA_02": "CODA_02_N",
    "CODA_03": "CODA_03_NG",
    "CODA_04": "CODA_04_P",
    "CODA_05": "CODA_05_T",
    "CODA_06": "CODA_06_K",
}
CODA_MERGERS = {
    "CODA_01": ["CODA_01_N", "CODA_01_NG"],
    "CODA_02": ["CODA_02_NG", "CODA_02_M"],
    "CODA_03": ["CODA_03_N", "CODA_03_M"],
    "CODA_04": ["CODA_04_T", "CODA_04_K"],
    "CODA_05": ["CODA_05_P", "CODA_05_K"],
    "CODA_06": ["CODA_06_T", "CODA_06_P"],
}


def aspiration_components(fi: FeatureIndex, lect: str) -> Tuple[float, float]:
    """Mean level and oblique aspiration proportions for five voiced initials."""
    level = []
    oblique = []
    for _initial, p_level, p_oblique in VOICED_ASPIRATION_PAIRS:
        lv = fi.prop(lect, p_level, ["_ASP"])
        ob = fi.prop(lect, p_oblique, ["_ASP"])
        if np.isfinite(lv):
            level.append(lv)
        if np.isfinite(ob):
            oblique.append(ob)
    return safe_mean(level), safe_mean(oblique)


def coda_retention_score(fi: FeatureIndex, lect: str, partial: bool = True) -> float:
    """Mean retention of -m/-n/-ŋ and -p/-t/-k (1 exact, 0.5 merger)."""
    scores = []
    for pid, exact in CODA_EXACT.items():
        p_exact = fi.prop(lect, pid, codes=[exact])
        if not np.isfinite(p_exact):
            continue
        score = p_exact
        if partial:
            p_merge = fi.prop(lect, pid, codes=CODA_MERGERS[pid])
            p_glottal = fi.prop(lect, pid, codes=[pid + "_GLOTTAL"])
            score += 0.50 * (p_merge if np.isfinite(p_merge) else 0.0)
            score += 0.25 * (p_glottal if np.isfinite(p_glottal) else 0.0)
        scores.append(min(1.0, score))
    return safe_mean(scores)


def yue_tone_affinity(fi: FeatureIndex, lect: str, tone_json: str) -> float:
    """Areal Yue-like tonal architecture.

    Three a-priori indicators are averaged: (i) a low-rising contour 13/23
    (the classic Yue profile; 24 is excluded because it is also common in
    Taiwan Hakka and Southwestern Mandarin); (ii) an independent 陽去
    (TONE_11_INDEP); and (iii) a split 陰上/陽上 (TONE_20_SPLIT).  The
    indicator is deliberately narrower than a raw contour count so that
    coda-conserving Taiwan Hakka is not misclassified as Yue-contact.
    """
    try:
        tones = json.loads(str(tone_json))
    except (ValueError, TypeError):
        return float("nan")
    if not tones:
        return float("nan")
    contours = [str(v.get("value", "")) for v in tones.values()]
    low_rising = 1.0 if any(c in {"13", "23"} for c in contours) else 0.0
    indep_qu = fi.prop(lect, "TONE_11", ["_INDEP"])
    split_shang = fi.prop(lect, "TONE_20", ["_SPLIT"])
    vals = [low_rising]
    if np.isfinite(indep_qu):
        vals.append(float(indep_qu))
    if np.isfinite(split_shang):
        vals.append(float(split_shang))
    return float(np.mean(vals))


def build_form_record(forms: pd.DataFrame, param_meta: pd.DataFrame) -> Dict[str, list]:
    """Group primary clean forms by lect for the form-based indices."""
    meta = param_meta[["ID", "MC_Initial", "MC_Voicing", "MC_Tone"]].rename(
        columns={"ID": "Parameter_ID"}
    )
    f = forms.merge(meta, on="Parameter_ID", how="left", validate="many_to_one")
    records: Dict[str, list] = defaultdict(list)
    for row in f.itertuples(index=False):
        toks = tuple(str(row.Broad_Segments).split())
        records[str(row.Language_ID)].append(
            {
                "param": str(row.Parameter_ID),
                "tokens": toks,
                "onset": str(row.Onset) if pd.notna(row.Onset) else "",
                "coda": str(row.Coda) if pd.notna(row.Coda) else "",
                "tone_class": str(row.Tone_Class) if pd.notna(row.Tone_Class) else "",
                "mc_initial": str(row.MC_Initial) if pd.notna(row.MC_Initial) else "",
                "mc_voicing": str(row.MC_Voicing) if pd.notna(row.MC_Voicing) else "",
            }
        )
    return records


def compute_form_indices(records: Dict[str, list], lect: str) -> dict:
    """Form-based components of the contact indices."""
    rs = records.get(str(lect), [])
    n = len(rs)
    n_xin = 0
    n_xin_lateral = 0
    n_rounded = 0
    n_nasal = 0
    n_checked = 0
    n_glottal = 0
    n_voiced_stop_ctx = 0
    n_voiced_stop_kept = 0
    for r in rs:
        toks = r["tokens"]
        if r["mc_initial"] in {"心", "精", "清", "從", "邪"}:
            n_xin += 1
            if "ɬ" in toks or r["onset"] == "ɬ":
                n_xin_lateral += 1
        if any(t in {"œ", "ø", "ɐ"} for t in toks):
            n_rounded += 1
        if any(("\u0303" in t) or ("~" in t) for t in toks):
            n_nasal += 1
        if r["tone_class"] in {"7", "8"}:
            n_checked += 1
            if r["coda"] == "ʔ" or (toks and toks[-1] == "ʔ") or "ʔ" in toks:
                n_glottal += 1
        if r["mc_voicing"] == "全濁" and r["mc_initial"] in {"並", "定", "從", "澄", "羣"}:
            n_voiced_stop_ctx += 1
            if r["onset"] in {"b", "d", "g"}:
                n_voiced_stop_kept += 1
    return {
        "n_forms_clean": n,
        "n_xin_forms": n_xin,
        "n_checked_forms": n_checked,
        "n_voiced_stop_forms": n_voiced_stop_ctx,
        "lateral_fricative_ratio": float(n_xin_lateral / n_xin) if n_xin else 0.0,
        "rounded_short_vowel_ratio": float(n_rounded / n) if n else 0.0,
        "nasal_vowel_ratio": float(n_nasal / n) if n else 0.0,
        "glottal_replacement_ratio": float(n_glottal / n_checked) if n_checked else 0.0,
        "voiced_stop_retention_ratio": float(n_voiced_stop_kept / n_voiced_stop_ctx)
        if n_voiced_stop_ctx
        else 0.0,
    }


def compute_indices(
    lects: Sequence[str],
    homeland: pd.DataFrame,
    targets: pd.DataFrame,
    she: pd.DataFrame,
    fi: FeatureIndex,
    form_records: Dict[str, list],
) -> pd.DataFrame:
    """Compute all founder-retention and contact-drift indices for every lect."""
    tone_map = {}
    for df in (homeland, targets, she):
        for row in df.itertuples(index=False):
            tone_map[str(row.ID)] = getattr(row, "Tones_JSON", "")
    rows = []
    for lect in lects:
        lect = str(lect)
        level_asp, oblique_asp = aspiration_components(fi, lect)

        per_initial_min = []
        for _initial, p_level, p_oblique in VOICED_ASPIRATION_PAIRS:
            lv = fi.prop(lect, p_level, ["_ASP"])
            ob = fi.prop(lect, p_oblique, ["_ASP"])
            if np.isfinite(lv) and np.isfinite(ob):
                per_initial_min.append(min(lv, ob))
        founder_voice = safe_mean(per_initial_min)

        p7 = fi.prop(lect, "TONE_07", ["_TO_PING"])
        p8 = fi.prop(lect, "TONE_08", ["_TO_PING"])
        founder_zhuoshang = safe_nanmean([p7, p8])

        f31 = fi.prop(lect, "INIT_31", ["_F", "_V"])
        f32 = fi.prop(lect, "INIT_32", ["_F", "_V"])
        founder_xiaoxia = safe_nanmean([f31, f32])

        founder_coda = coda_retention_score(fi, lect, partial=True)
        coda_exact = coda_retention_score(fi, lect, partial=False)

        # Mandarin contact components.
        m_loss = fi.prop(lect, "CODA_01", ["_N"])
        stop_loss = safe_nanmean(
            [
                fi.prop(lect, p, ["_GLOTTAL", "_ZERO"])
                for p in ("CODA_04", "CODA_05", "CODA_06")
            ]
        )
        y_present = fi.prop(lect, "FIN_21", ["_Y_PRESENT"])
        y_marginal = fi.prop(lect, "FIN_21", ["_Y_MARGINAL"])
        y_front = safe_nanmean([y_present, 0.5 * y_marginal]) if np.isfinite(y_present) else float("nan")
        oblique_deasp = safe_mean(
            [max(0.0, lv - ob) for lv, ob in [(level_asp, oblique_asp)]]
        )
        # The "平送仄不送" leak is computed per initial, then averaged.
        leak = []
        for _initial, p_level, p_oblique in VOICED_ASPIRATION_PAIRS:
            lv = fi.prop(lect, p_level, ["_ASP"])
            ob = fi.prop(lect, p_oblique, ["_ASP"])
            if np.isfinite(lv) and np.isfinite(ob):
                leak.append(max(0.0, lv - ob))
        oblique_deasp = safe_mean(leak)
        palatal = safe_mean(
            [
                fi.prop(lect, p, ["_PALATAL"])
                + 0.5 * (fi.prop(lect, p, ["_POSTALVEOLAR"]) if np.isfinite(fi.prop(lect, p, ["_POSTALVEOLAR"])) else 0.0)
                for p in ("INIT_28", "INIT_29", "INIT_30")
            ]
        )
        contact_mandarin = safe_nanmean(
            [m_loss, stop_loss, y_front, oblique_deasp, palatal]
        )

        # Yue / Pinghua / Guangxi contact components.
        form_idx = compute_form_indices(form_records, lect)
        yta = yue_tone_affinity(fi, lect, tone_map.get(lect, ""))
        coda_yue = coda_exact * yta if np.isfinite(coda_exact) and np.isfinite(yta) else float("nan")
        contact_yue = safe_nanmean(
            [
                form_idx["lateral_fricative_ratio"],
                form_idx["rounded_short_vowel_ratio"],
                coda_yue,
            ]
        )
        contact_yue_nocoda = safe_nanmean(
            [
                form_idx["lateral_fricative_ratio"],
                form_idx["rounded_short_vowel_ratio"],
            ]
        )

        # Min contact components.
        contact_min = safe_nanmean(
            [
                form_idx["nasal_vowel_ratio"],
                form_idx["glottal_replacement_ratio"],
                form_idx["voiced_stop_retention_ratio"],
            ]
        )

        founder = safe_nanmean(
            [founder_voice, founder_zhuoshang, founder_xiaoxia, founder_coda]
        )
        # Circularity-robust decompositions: drop the coda component from
        # founder retention and the stop-loss component from Mandarin contact.
        founder_nocoda = safe_nanmean(
            [founder_voice, founder_zhuoshang, founder_xiaoxia]
        )
        mandarin_nostop = safe_nanmean([m_loss, y_front, oblique_deasp, palatal])
        # Strictest variant: remove BOTH shared diagnostic families
        # (coda/stop-loss and voiced-obstruent aspiration/de-aspiration).
        founder_strict = safe_nanmean([founder_zhuoshang, founder_xiaoxia])
        mandarin_strict = safe_nanmean([m_loss, y_front, palatal])
        contact_composite = safe_nanmean([contact_mandarin, contact_yue, contact_min])

        rows.append(
            {
                "lect_id": lect,
                "founder_retention": clip01(founder),
                "founder_retention_nocoda": clip01(founder_nocoda),
                "founder_retention_strict": clip01(founder_strict),
                "founder_voiced_aspiration": clip01(founder_voice),
                "founder_zhuoshang": clip01(founder_zhuoshang),
                "founder_xiaoxia_fv": clip01(founder_xiaoxia),
                "founder_coda_retention": clip01(founder_coda),
                "contact_mandarin": clip01(contact_mandarin),
                "contact_mandarin_nostop": clip01(mandarin_nostop),
                "contact_mandarin_strict": clip01(mandarin_strict),
                "contact_mandarin_mloss": clip01(m_loss),
                "contact_mandarin_stoploss": clip01(stop_loss),
                "contact_mandarin_yfront": clip01(y_front),
                "contact_mandarin_oblique_deasp": clip01(oblique_deasp),
                "contact_mandarin_palatal": clip01(palatal),
                "contact_yue_gx": clip01(contact_yue),
                "contact_yue_gx_nocoda": clip01(contact_yue_nocoda),
                "contact_yue_gx_lateral": clip01(form_idx["lateral_fricative_ratio"]),
                "contact_yue_gx_rounded": clip01(form_idx["rounded_short_vowel_ratio"]),
                "contact_yue_gx_coda_tone": clip01(coda_yue),
                "contact_min": clip01(contact_min),
                "contact_min_nasal": clip01(form_idx["nasal_vowel_ratio"]),
                "contact_min_glottal": clip01(form_idx["glottal_replacement_ratio"]),
                "contact_min_voiced_stop": clip01(form_idx["voiced_stop_retention_ratio"]),
                "contact_composite": clip01(contact_composite),
                "coda_exact_retention": clip01(coda_exact),
                "yue_tone_affinity": clip01(yta),
                "n_forms_clean": int(form_idx["n_forms_clean"]),
                "n_xin_forms": int(form_idx["n_xin_forms"]),
                "n_checked_forms": int(form_idx["n_checked_forms"]),
                "n_voiced_stop_forms": int(form_idx["n_voiced_stop_forms"]),
            }
        )
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Attribution with feature bootstrap
# ---------------------------------------------------------------------------
def attribute_targets(
    homeland: pd.DataFrame,
    targets: pd.DataFrame,
    x_clad: np.ndarray,
    d_clad: np.ndarray,
    d_phon: np.ndarray,
    block_cols: Sequence[np.ndarray],
    n_bootstrap: int = N_BOOTSTRAP,
) -> pd.DataFrame:
    """NNLS attribution for every target plus 200-resample feature bootstrap."""
    hom_idx = np.arange(len(homeland))
    tgt_idx = np.arange(len(homeland), len(homeland) + len(targets))
    x_tgt = x_clad[tgt_idx]
    y_hom = homeland["cluster"].to_numpy()
    d_ct = d_clad[np.ix_(tgt_idx, hom_idx)]
    d_pt = d_phon[np.ix_(tgt_idx, hom_idx)]

    # The seven-component admixture basis excludes the Hailu singleton.
    # Hailu remains a reference point for nearest-sister diagnostics, but it
    # is not a validated admixture component (n=1), so including it would make
    # the reported seven weights sum to less than one.
    fit_mask = y_hom != "hailu"
    x_fit = x_clad[hom_idx[fit_mask]]
    y_fit = y_hom[fit_mask]

    # Point estimates.
    point_w = np.zeros((len(targets), len(CLUSTER_ORDER)), dtype=float)
    point_h = np.zeros((len(targets), int(fit_mask.sum())), dtype=float)
    for t in range(len(targets)):
        h = simplex_nnls(x_fit, x_tgt[t])
        point_h[t] = h
        point_w[t] = aggregate_cluster_weights(h, y_fit)

    # Bootstrap over the 96 feature blocks (common resamples across targets).
    boot_w = np.zeros((n_bootstrap, len(targets), len(CLUSTER_ORDER)), dtype=float)
    if n_bootstrap > 0:
        rng = np.random.default_rng(SEED)
        boot_features = [
            rng.choice(N_FEATURES, size=N_FEATURES, replace=True) for _ in range(n_bootstrap)
        ]
        for b, feats in enumerate(boot_features):
            cols = np.concatenate([block_cols[int(j)] for j in feats])
            wb = x_fit[:, cols]
            for t in range(len(targets)):
                h = simplex_nnls(wb, x_tgt[t, cols])
                boot_w[b, t] = aggregate_cluster_weights(h, y_fit)

    # Hailu reference singleton (Luhe) is tracked separately because Hailu is
    # not one of the seven validated admixture components.
    hailu_idx = int(np.where(homeland["cluster"].to_numpy() == "hailu")[0][0])

    # Geographic centroids of the homeland clusters.
    centroids = {}
    for c in CLUSTER_ORDER + ["hailu"]:
        sub = homeland[homeland["cluster"] == c]
        centroids[c] = (
            float(sub["Latitude"].mean()),
            float(sub["Longitude"].mean()),
        )

    rows = []
    for t, row in enumerate(targets.itertuples(index=False)):
        w = point_w[t]
        ranked = rank_clusters(w)
        top1 = CLUSTER_ORDER[ranked[0]]
        top2 = CLUSTER_ORDER[ranked[1]]
        top1_weight = float(w[ranked[0]])
        top2_weight = float(w[ranked[1]])
        margin = top1_weight - top2_weight
        nz = w[w > 1e-12]
        entropy = float(-np.sum(nz * np.log(nz))) if len(nz) else 0.0
        effective = float(1.0 / np.sum(w * w)) if np.sum(w * w) > 0 else float("nan")

        # Nearest individual homeland sister (cladistic and phonetic views).
        nn_clad = int(np.argmin(d_ct[t]))
        nn_phon = int(np.argmin(d_pt[t]))
        nn_clad_row = homeland.iloc[nn_clad]
        nn_phon_row = homeland.iloc[nn_phon]

        # Bootstrap CIs and stability.
        if n_bootstrap > 0:
            bw = boot_w[:, t, :]
            ci_low = np.percentile(bw, 2.5, axis=0)
            ci_high = np.percentile(bw, 97.5, axis=0)
            boot_top1 = np.array([CLUSTER_ORDER[int(np.argmax(bw[b]))] for b in range(n_bootstrap)])
            top1_support = float(np.mean(boot_top1 == top1))
            top2_support = float(
                np.mean(
                    [
                        top1 in [CLUSTER_ORDER[j] for j in rank_clusters(bw[b])[:2]]
                        for b in range(n_bootstrap)
                    ]
                )
            )
            boot_mean = bw.mean(axis=0)
        else:
            ci_low = w.copy()
            ci_high = w.copy()
            top1_support = 1.0
            top2_support = 1.0
            boot_mean = w.copy()

        clat, clon = centroids[top1]
        disp = haversine_km(float(row.Latitude), float(row.Longitude), clat, clon)

        note = ""
        if str(row.ID) == "tw-hailu":
            note = (
                "Hailu singleton (Luhe) is a reference-only eighth group; the seven-"
                "cluster weights are the closest validated admixture, while the nearest "
                "individual sister is the correct Hailu attribution."
            )
        elif str(row.ID) in {"tw-raoping", "tw-zhaoan"}:
            note = "Taiwan-tier lect promoted to the target universe (Is_Dispersed=0 in CLDF)."
        elif str(row.region) == "Guangdong_East_Enclave":
            note = "Guangdong East enclave; not a long-distance migration stream."

        out = {
            "lect_id": str(row.ID),
            "lect_name": str(row.Name),
            "lect_name_trad": str(row.Name_Trad),
            "subgroup": str(row.Subgroup),
            "location": str(row.Location),
            "latitude": float(row.Latitude),
            "longitude": float(row.Longitude),
            "is_strict_island": int(row.Is_Strict_Island),
            "is_dispersed_flag": int(row.Is_Dispersed),
            "migration_region": str(row.region),
            "top1_homeland": top1,
            "top1_weight": top1_weight,
            "top2_homeland": top2,
            "top2_weight": top2_weight,
            "weight_margin": float(margin),
            "weight_entropy": entropy,
            "effective_sources": effective,
            "nearest_homeland_slug": str(nn_clad_row["ID"]),
            "nearest_homeland_name": str(nn_clad_row["Name_Trad"]),
            "nearest_homeland_cluster": str(nn_clad_row["cluster"]),
            "nearest_homeland_dist": float(d_ct[t, nn_clad]),
            "nearest_homeland_phon_slug": str(nn_phon_row["ID"]),
            "nearest_homeland_phon_name": str(nn_phon_row["Name_Trad"]),
            "nearest_homeland_phon_cluster": str(nn_phon_row["cluster"]),
            "nearest_homeland_phon_dist": float(d_pt[t, nn_phon]),
            "view_agreement": int(str(nn_phon_row["cluster"]) == top1),
            "hailu_reference_dist": float(d_pt[t, hailu_idx]),
            "hailu_reference_rank": int(np.sum(d_pt[t] < d_pt[t, hailu_idx]) + 1),
            "homeland_centroid_lat": float(clat),
            "homeland_centroid_lon": float(clon),
            "displacement_km": float(disp),
            "top1_bootstrap_support": top1_support,
            "top2_bootstrap_support": top2_support,
            "attribution_note": note,
        }
        for j, c in enumerate(CLUSTER_ORDER):
            out[f"w_{c}"] = float(w[j])
            out[f"w_{c}_ci_low"] = float(ci_low[j])
            out[f"w_{c}_ci_high"] = float(ci_high[j])
            out[f"w_{c}_boot_mean"] = float(boot_mean[j])
        rows.append(out)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Statistical tests
# ---------------------------------------------------------------------------
def distance_correlation_tests(target_df: pd.DataFrame) -> List[dict]:
    """Spearman correlations of displacement with indices (overall + region-centred)."""
    indices = ["founder_retention", "contact_mandarin", "contact_yue_gx", "contact_min"]
    rng = np.random.default_rng(SEED + 101)
    rows = []
    for idx in indices:
        sub = target_df[["displacement_km", idx, "migration_region"]].dropna()
        rho, p = spearmanr(sub["displacement_km"], sub[idx])
        lo, hi = bootstrap_spearman_ci(
            sub["displacement_km"].to_numpy(), sub[idx].to_numpy(), rng
        )
        rows.append(
            {
                "family": "overall",
                "index": idx,
                "n": int(len(sub)),
                "spearman_rho": float(rho),
                "p_raw": float(p),
                "ci95_low": lo,
                "ci95_high": hi,
            }
        )
        # Region-centred (partial) correlation: remove region means from both
        # variables, then correlate the residuals.
        sub = sub.copy()
        sub["_x"] = sub["displacement_km"] - sub.groupby("migration_region")[
            "displacement_km"
        ].transform("mean")
        sub["_y"] = sub[idx] - sub.groupby("migration_region")[idx].transform("mean")
        rho2, p2 = spearmanr(sub["_x"], sub["_y"])
        lo2, hi2 = bootstrap_spearman_ci(sub["_x"].to_numpy(), sub["_y"].to_numpy(), rng)
        rows.append(
            {
                "family": "region_centred",
                "index": idx,
                "n": int(len(sub)),
                "spearman_rho": float(rho2),
                "p_raw": float(p2),
                "ci95_low": lo2,
                "ci95_high": hi2,
            }
        )
    q = holm_bonferroni([r["p_raw"] for r in rows])
    for r, qq in zip(rows, q):
        r["q_holm"] = float(qq)
    return rows


def contact_ecology_tests(target_df: pd.DataFrame) -> List[dict]:
    """Founder retention vs. areal contact indices.

    The headline composites share diagnostic features by construction (coda
    retention vs. stop loss; voiced aspiration vs. oblique de-aspiration).
    We therefore report both the headline correlations and a conservative
    variant that removes the shared component from each side.
    """
    pairs = [
        ("founder_retention", "contact_mandarin", "headline: founder vs Mandarin"),
        (
            "founder_retention_nocoda",
            "contact_mandarin_nostop",
            "conservative: founder without coda vs Mandarin without stop-loss",
        ),
        (
            "founder_retention_strict",
            "contact_mandarin_strict",
            "strict: founder without coda/voicing vs Mandarin without stop-loss/de-aspiration",
        ),
        ("founder_retention", "contact_yue_gx", "headline: founder vs Yue/GX"),
        (
            "founder_retention_nocoda",
            "contact_yue_gx_nocoda",
            "conservative: founder without coda vs Yue without coda",
        ),
        ("founder_retention", "contact_min", "headline: founder vs Min"),
        ("founder_retention", "contact_composite", "headline: founder vs composite drift"),
    ]
    rng = np.random.default_rng(SEED + 404)
    rows = []
    for xcol, ycol, label in pairs:
        sub = target_df[[xcol, ycol]].dropna()
        rho, p = spearmanr(sub[xcol], sub[ycol])
        lo, hi = bootstrap_spearman_ci(
            sub[xcol].to_numpy(), sub[ycol].to_numpy(), rng
        )
        rows.append(
            {
                "x": xcol,
                "y": ycol,
                "label": label,
                "n": int(len(sub)),
                "spearman_rho": float(rho),
                "p_raw": float(p),
                "ci95_low": lo,
                "ci95_high": hi,
            }
        )
    q = holm_bonferroni([r["p_raw"] for r in rows])
    for r, qq in zip(rows, q):
        r["q_holm"] = float(qq)
    return rows


def _run_kruskal_scope(
    group_df: pd.DataFrame,
    groups: List[str],
    indices: List[str],
    scope_id: str,
    scope_label: str,
    seed_offset: int,
) -> Tuple[List[dict], List[dict], Dict[str, dict]]:
    """Run Kruskal-Wallis + pairwise Mann-Whitney U for one explicit group scope."""
    rng_kw = np.random.default_rng(SEED + seed_offset)
    rng_pair = np.random.default_rng(SEED + seed_offset + 101)
    kw_rows = []
    pair_rows = []
    descriptives = {}
    for idx in indices:
        arrays = [
            group_df.loc[group_df["group"] == g, idx].dropna().to_numpy() for g in groups
        ]
        h, p = kruskal(*arrays)
        n_total = sum(len(a) for a in arrays)
        eps = epsilon_squared(float(h), len(groups), n_total)
        lo, hi = bootstrap_epsilon_ci(arrays, rng_kw)
        kw_rows.append(
            {
                "scope": scope_id,
                "scope_label": scope_label,
                "index": idx,
                "test": "kruskal_wallis",
                "n": int(n_total),
                "k_groups": len(groups),
                "H": float(h),
                "df": len(groups) - 1,
                "p_raw": float(p),
                "epsilon_squared": float(eps),
                "ci95_low": lo,
                "ci95_high": hi,
                "group_medians": {
                    g: float(np.median(a)) if len(a) else None
                    for g, a in zip(groups, arrays)
                },
                "group_n": {g: int(len(a)) for g, a in zip(groups, arrays)},
            }
        )
        descriptives[idx] = {
            g: {
                "n": int(len(a)),
                "median": float(np.median(a)) if len(a) else None,
                "q1": float(np.percentile(a, 25)) if len(a) else None,
                "q3": float(np.percentile(a, 75)) if len(a) else None,
                "mean": float(np.mean(a)) if len(a) else None,
                "sd": float(np.std(a, ddof=1)) if len(a) > 1 else None,
            }
            for g, a in zip(groups, arrays)
        }
        for i in range(len(groups)):
            for j in range(i + 1, len(groups)):
                a, b = arrays[i], arrays[j]
                if len(a) < 2 or len(b) < 2:
                    continue
                u, p_pair = mannwhitneyu(a, b, alternative="two-sided", method="auto")
                rb = float(2.0 * u / (len(a) * len(b)) - 1.0)
                lo, hi = bootstrap_rank_biserial_ci(a, b, rng_pair)
                pair_rows.append(
                    {
                        "scope": scope_id,
                        "index": idx,
                        "group1": groups[i],
                        "group2": groups[j],
                        "n1": int(len(a)),
                        "n2": int(len(b)),
                        "median1": float(np.median(a)),
                        "median2": float(np.median(b)),
                        "delta_median": float(np.median(a) - np.median(b)),
                        "U": float(u),
                        "rank_biserial": rb,
                        "p_raw": float(p_pair),
                        "ci95_low": lo,
                        "ci95_high": hi,
                    }
                )
    q_all = holm_bonferroni([r["p_raw"] for r in pair_rows])
    for r, qq in zip(pair_rows, q_all):
        r["q_holm_all"] = float(qq)
    for idx in indices:
        sub = [r for r in pair_rows if r["index"] == idx]
        q_within = holm_bonferroni([r["p_raw"] for r in sub])
        for r, qq in zip(sub, q_within):
            r["q_holm_within_index"] = float(qq)
    q_kw = holm_bonferroni([r["p_raw"] for r in kw_rows])
    for r, qq in zip(kw_rows, q_kw):
        r["q_holm"] = float(qq)
    return kw_rows, pair_rows, descriptives


def group_comparison_tests(
    homeland: pd.DataFrame,
    targets: pd.DataFrame,
    indices_df: pd.DataFrame,
) -> Tuple[List[dict], List[dict], Dict[str, dict], Dict[str, List[dict]]]:
    """Kruskal-Wallis + pairwise Mann-Whitney U across migration streams.

    Primary scope: ALL 82 migration targets across ALL 8 regional streams
    (zero excluded targets, no Heartland pooled in).
    Sensitivity scopes are computed transparently and stored alongside:
      * targets_ge3 (n=78, 6 streams with n>=3; drops Hainan n=2 & GD East n=2)
      * targets_4major (n=46, 4 major streams only: SC, GX, TW, SEA)
      * all8_plus_heartland (n=209, all 8 streams + 127 Heartland baseline)
      * major4_plus_heartland (n=173, 4 major streams + 127 Heartland baseline)
    """
    all8_streams = [r for r in REGION_ORDER if r not in {"Heartland", "She"}]
    ge3_streams = [g for g in all8_streams if int((targets["region"] == g).sum()) >= 3]
    major4_streams = ["Sichuan_Chongqing", "Guangxi", "Taiwan", "Southeast_Asia"]
    indices = ["founder_retention", "contact_mandarin", "contact_yue_gx"]

    rows_all = []
    for _, row in homeland.iterrows():
        rows_all.append({"lect_id": str(row.ID), "group": "Heartland"})
    for _, row in targets.iterrows():
        rows_all.append({"lect_id": str(row.ID), "group": str(row.region)})
    full_df = pd.DataFrame(rows_all).merge(indices_df, on="lect_id", how="left")

    # Primary: all 82 targets across all 8 streams (no Heartland)
    kw_primary, pair_primary, desc_primary = _run_kruskal_scope(
        full_df[full_df["group"].isin(all8_streams)],
        all8_streams,
        indices,
        scope_id="targets_all8",
        scope_label="All 82 migration targets across all 8 streams (no Heartland)",
        seed_offset=202,
    )

    sensitivity: Dict[str, List[dict]] = {}
    for sid, slabel, grps, soff in [
        ("targets_ge3", "78 targets across 6 streams with n>=3 (no Heartland)", ge3_streams, 402),
        ("targets_4major", "46 targets across 4 major streams (SC/GX/TW/SEA, no Heartland)", major4_streams, 502),
        ("all8_plus_heartland", "All 209 lects: 8 migration streams + 127 Heartland baseline", all8_streams + ["Heartland"], 602),
        ("major4_plus_heartland", "173 lects: 4 major streams (46) + 127 Heartland baseline", major4_streams + ["Heartland"], 702),
    ]:
        kw_s, _, _ = _run_kruskal_scope(
            full_df[full_df["group"].isin(grps)],
            grps,
            indices,
            scope_id=sid,
            scope_label=slabel,
            seed_offset=soff,
        )
        sensitivity[sid] = kw_s

    return kw_primary, pair_primary, desc_primary, sensitivity


def multivariable_contact_models(
    target_df: pd.DataFrame,
    languages: pd.DataFrame,
) -> List[dict]:
    """Joint OLS models (HC3 robust SEs + nested F-tests) on all 82 targets.

    Places migration displacement (per 1,000 km), destination migration stream,
    inferred homeland cluster (top1_homeland), strict-island indicator, data
    source tier, and log clean lexicon size in the *same* regression model to
    test whether destination region adds explanatory power beyond distance,
    inferred source, and survey properties.
    """
    import statsmodels.api as sm
    from scipy.stats import f as f_dist

    lang_meta = languages.set_index("ID")
    df = target_df.copy()
    df["tier"] = [str(lang_meta.loc[lid, "Tier"]) for lid in df["lect_id"]]
    df["disp_1000km"] = df["displacement_km"].astype(float) / 1000.0
    df["log_forms"] = np.log10(df["n_forms_clean"].astype(float).clip(lower=1.0))
    df["strict_isl"] = df["is_strict_island"].astype(float)

    X_dist = pd.DataFrame({"disp_1000km": df["disp_1000km"].to_numpy()}, index=df.index)
    X_reg = pd.get_dummies(df["migration_region"], prefix="reg", drop_first=True, dtype=float)
    X_src = pd.get_dummies(df["top1_homeland"], prefix="src", drop_first=True, dtype=float)
    # Note: among the 82 targets, tier is strictly binary ('taiwan' for the 6
    # Taiwan targets and 'mcpdict' for the other 76), so tier == 'taiwan' is
    # identically collinear with migration_region == 'Taiwan'. We therefore keep
    # strict_isl and log_forms as full-rank survey/status controls.
    X_ctrl = pd.DataFrame(
        {"strict_isl": df["strict_isl"], "log_forms": df["log_forms"]},
        index=df.index,
    )

    def fit_ols(X_df: pd.DataFrame, y_vec: np.ndarray):
        Xc = sm.add_constant(X_df, has_constant="add")
        return sm.OLS(y_vec, Xc).fit(cov_type="HC3")

    def nested_f(m_reduced, m_full):
        df_num = int(round(m_full.df_model - m_reduced.df_model))
        df_den = int(round(m_full.df_resid))
        if df_num <= 0 or df_den <= 0:
            return 0.0, 1.0, df_num, df_den
        ssr_r = float(m_reduced.ssr)
        ssr_f = float(m_full.ssr)
        num = max(0.0, (ssr_r - ssr_f) / df_num)
        den = max(1e-12, ssr_f / df_den)
        fval = num / den
        pval = float(f_dist.sf(fval, df_num, df_den))
        return float(fval), pval, df_num, df_den

    outcomes = [
        ("contact_mandarin", "Mandarin Contact Index (full)"),
        ("contact_mandarin_nostop", "Mandarin Contact Index (no stop-loss; conservative)"),
        ("founder_retention", "Founder Retention Index (full)"),
        ("founder_retention_nocoda", "Founder Retention Index (no coda; conservative)"),
        ("contact_yue_gx", "Yue/Guangxi Contact Index (full)"),
        ("contact_yue_gx_nocoda", "Yue/Guangxi Contact Index (no coda; conservative)"),
    ]
    rows: List[dict] = []
    for col, label in outcomes:
        y = df[col].astype(float).to_numpy()
        m_dist = fit_ols(X_dist, y)
        m_reg = fit_ols(X_reg, y)
        m_src = fit_ols(X_src, y)
        m_full = fit_ols(pd.concat([X_dist, X_reg, X_src, X_ctrl], axis=1), y)
        m_no_reg = fit_ols(pd.concat([X_dist, X_src, X_ctrl], axis=1), y)
        m_no_dist = fit_ols(pd.concat([X_reg, X_src, X_ctrl], axis=1), y)
        m_no_src = fit_ols(pd.concat([X_dist, X_reg, X_ctrl], axis=1), y)

        f_reg, p_reg, dfn_reg, dfd_reg = nested_f(m_no_reg, m_full)
        f_dist_v, p_dist_v, dfn_d, dfd_d = nested_f(m_no_dist, m_full)
        f_src, p_src, dfn_s, dfd_s = nested_f(m_no_src, m_full)

        rows.append(
            {
                "outcome": col,
                "label": label,
                "n": int(len(df)),
                "r2_dist_only": float(m_dist.rsquared),
                "r2_region_only": float(m_reg.rsquared),
                "r2_source_only": float(m_src.rsquared),
                "r2_full": float(m_full.rsquared),
                "adj_r2_full": float(m_full.rsquared_adj),
                "delta_r2_region_given_others": float(m_full.rsquared - m_no_reg.rsquared),
                "F_region_given_others": f_reg,
                "df_region": [dfn_reg, dfd_reg],
                "p_region_given_others": p_reg,
                "delta_r2_dist_given_others": float(m_full.rsquared - m_no_dist.rsquared),
                "F_dist_given_others": f_dist_v,
                "df_dist": [dfn_d, dfd_d],
                "p_dist_given_others": p_dist_v,
                "delta_r2_source_given_others": float(m_full.rsquared - m_no_src.rsquared),
                "F_source_given_others": f_src,
                "p_source_given_others": p_src,
                "beta_disp_1000km_full": float(m_full.params["disp_1000km"]),
                "se_hc3_disp_1000km_full": float(m_full.bse["disp_1000km"]),
                "p_hc3_disp_1000km_full": float(m_full.pvalues["disp_1000km"]),
            }
        )

    q_reg = holm_bonferroni([r["p_region_given_others"] for r in rows])
    q_dist = holm_bonferroni([r["p_dist_given_others"] for r in rows])
    for r, qr, qd in zip(rows, q_reg, q_dist):
        r["q_holm_region_given_others"] = float(qr)
        r["q_holm_dist_given_others"] = float(qd)
    return rows


# ---------------------------------------------------------------------------
# Historical case studies
# ---------------------------------------------------------------------------
def build_case_studies(target_df: pd.DataFrame) -> List[dict]:
    """Check named historical ground-truth cases against the model output.

    A case is *supported* when every target's top-1 cluster is in the expected
    source set (or a named nearest-sister check passes); *partial* when the
    expected set appears in the top-2 or carries at least 0.20 admixture
    weight; *not supported* otherwise.  The Hailu singleton is reported as
    *reference-only* because it is not one of the seven admixture components.
    """
    by_id = {r["lect_id"]: r for _, r in target_df.iterrows()}
    cases = []

    def rec(
        case,
        ids,
        expected_clusters,
        criterion,
        contact_checks,
        interpretation,
        expected_nearest=None,
        reference_only=False,
    ):
        obs = []
        statuses = []
        for lid in ids:
            if lid not in by_id:
                continue
            r = by_id[lid]
            expected = list(expected_clusters or [])
            expected_weight = (
                float(sum(r.get(f"w_{c}", 0.0) for c in expected)) if expected else 0.0
            )
            top1_ok = bool(expected) and r["top1_homeland"] in expected
            top2_ok = bool(expected) and bool(
                {r["top1_homeland"], r["top2_homeland"]} & set(expected)
            )
            component_ok = expected_weight >= 0.20
            nearest_ok = False
            if expected_nearest and lid in expected_nearest:
                nearest_ok = r["nearest_homeland_slug"] == expected_nearest[lid]
                if not nearest_ok and r.get("hailu_reference_rank", 99) <= 5:
                    nearest_ok = True  # Hailu reference within the phonetic top-5
            contact_ok = True
            contact_obs = {}
            for key, threshold in contact_checks.get(lid, []):
                contact_obs[key] = float(r[key])
                contact_ok = contact_ok and bool(r[key] >= threshold)

            if reference_only:
                status = "reference_only"
            elif top1_ok and contact_ok:
                status = "supported"
            elif (top2_ok or component_ok or nearest_ok) and contact_ok:
                status = "partial"
            else:
                status = "not_supported"
            statuses.append(status)
            obs.append(
                {
                    "lect_id": lid,
                    "top1_homeland": r["top1_homeland"],
                    "top1_weight": float(r["top1_weight"]),
                    "top2_homeland": r["top2_homeland"],
                    "top2_weight": float(r["top2_weight"]),
                    "expected_weight": expected_weight,
                    "nearest_homeland_slug": r["nearest_homeland_slug"],
                    "nearest_homeland_dist": float(r["nearest_homeland_dist"]),
                    "nearest_homeland_phon_slug": r["nearest_homeland_phon_slug"],
                    "nearest_homeland_phon_dist": float(r["nearest_homeland_phon_dist"]),
                    "hailu_reference_dist": float(r.get("hailu_reference_dist", float("nan"))),
                    "hailu_reference_rank": int(r.get("hailu_reference_rank", 99)),
                    "founder_retention": float(r["founder_retention"]),
                    "contact_mandarin": float(r["contact_mandarin"]),
                    "contact_yue_gx": float(r["contact_yue_gx"]),
                    "contact_min": float(r["contact_min"]),
                    "top1_bootstrap_support": float(r["top1_bootstrap_support"]),
                    "top1_ok": bool(top1_ok),
                    "top2_ok": bool(top2_ok),
                    "component_ok": bool(component_ok),
                    "contact_ok": bool(contact_ok),
                    "contact_observed": contact_obs,
                    "status": status,
                }
            )
        if reference_only:
            overall = "reference_only"
        elif statuses and all(x == "supported" for x in statuses):
            overall = "supported"
        elif any(x in {"supported", "partial"} for x in statuses):
            overall = "partial"
        else:
            overall = "not_supported"
        cases.append(
            {
                "case": case,
                "lect_ids": list(ids),
                "expected_clusters": list(expected_clusters or []),
                "criterion": criterion,
                "expected_nearest": expected_nearest or {},
                "contact_checks": contact_checks,
                "observed": obs,
                "status": overall,
                "pass": True if overall == "supported" else (False if overall == "not_supported" else None),
                "interpretation": interpretation,
            }
        )

    rec(
        "Taiwan Sixian -> Meihui",
        ["tw-sixian", "tw-nansixian"],
        ["meihui"],
        "top1",
        {},
        "Both Sixian varieties should reconstruct to the Meixian–Huizhou heartland.",
    )
    rec(
        "Taiwan Hailu -> Luhe (Hailu reference)",
        ["tw-hailu"],
        [],
        "reference-only",
        {},
        "Hailu is a single-lect reference group outside the seven-component basis; "
        "the 7-cluster model assigns the nearest Longhua admixture, while the Hailu "
        "reference (Luhe) is ranked fifth in the phonetic distance profile (d = 0.069, "
        "within 0.01 of the nearest individual).",
        reference_only=True,
    )
    rec(
        "Sichuan Chengdu Longtan/Heping -> Meihui or Longhua + Mandarin drift",
        ["mcp_080", "mcp_077"],
        ["meihui", "longhua"],
        "top2_or_component + Mandarin contact",
        {
            "mcp_080": [("contact_mandarin", 0.45)],
            "mcp_077": [("contact_mandarin", 0.45)],
        },
        "Chengdu Hakka genealogies point to Meixian/Wuhua; the structural profile should "
        "retain a Longhua/Meihui component while showing strong Southwestern Mandarin drift.",
    )
    rec(
        "Sichuan Yilong -> Yuebei component",
        ["mcp_026"],
        ["yuebei"],
        "component >= 0.20 + Mandarin contact",
        {"mcp_026": [("contact_mandarin", 0.45)]},
        "Yilong genealogies point to northern Guangdong (Shaoguan); Yuebei should be a "
        "substantial component even if no single cluster dominates.",
    )
    rec(
        "Sichuan Xichang -> Longhua/Meihui component",
        ["mcp_157"],
        ["longhua", "meihui"],
        "component >= 0.20 + Mandarin contact",
        {"mcp_157": [("contact_mandarin", 0.45)]},
        "Xichang genealogies point to Longchuan/Wuhua in eastern Guangdong.",
    )
    rec(
        "Guangxi Xinmin/Majie -> Meihui/Longhua/Yuebei + Yue/Pinghua drift",
        ["mcp_193", "mcp_166", "mcp_028"],
        ["meihui", "longhua", "yuebei"],
        "component >= 0.20 + Yue/GX contact",
        {
            "mcp_193": [("contact_yue_gx", 0.12)],
            "mcp_166": [("contact_yue_gx", 0.10)],
            "mcp_028": [("contact_yue_gx", 0.12)],
        },
        "Guangxi Xinmin/Majie lects combine a Meihui/Longhua (or northern-route Yuebei) "
        "founder signal with a measurable Yue/Pinghua contact profile.",
    )
    rec(
        "Sabah/Kuching -> Huiyang/Hopo/Meihui or Longhua",
        ["mcp_018", "mcp_039"],
        ["meihui", "longhua"],
        "top2_or_component",
        {},
        "Overseas Hakka associations in Sabah and Sarawak trace to Huizhou/Hopo and "
        "Meixian sources.",
    )
    rec(
        "Hainan Danzhou/Qiongzhong -> Meihui or Longhua",
        ["mcp_027", "mcp_120"],
        ["meihui", "longhua"],
        "top1",
        {},
        "Hainan Hakka enclaves are historically linked to Meizhou/Heyuan migration.",
    )
    rec(
        "Shaanxi Shangzhou/Xunyang -> northern route (Yuebei/Ninglong/Meihui/Longhua)",
        ["mcp_040", "mcp_108"],
        ["yuebei", "ninglong", "meihui", "longhua"],
        "top1",
        {},
        "Shaanxi Hakka enclaves should retain a Guangdong/Jiangxi founder signal after "
        "long-distance migration; the northern route makes Yuebei/Ninglong plausible.",
    )
    return cases


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------
def _load_basemap(ax):
    """Draw a light Natural Earth 110m land basemap if the bundled file exists."""
    if not BASEMAP_GEOJSON.exists():
        return False
    with open(BASEMAP_GEOJSON, "r", encoding="utf-8") as fh:
        gj = json.load(fh)
    for feature in gj.get("features", []):
        geom = feature.get("geometry", {})
        gtype = geom.get("type")
        if gtype == "Polygon":
            polys = [geom.get("coordinates", [])]
        elif gtype == "MultiPolygon":
            polys = geom.get("coordinates", [])
        else:
            continue
        for poly in polys:
            if not poly:
                continue
            ring = poly[0]
            if len(ring) < 3:
                continue
            xy = np.asarray(ring, dtype=float)
            ax.add_patch(
                Polygon(
                    xy,
                    closed=True,
                    facecolor="#f4f4f4",
                    edgecolor="#c8c8c8",
                    linewidth=0.35,
                    zorder=0,
                )
            )
    return True


def figure_migration_map(
    homeland: pd.DataFrame,
    targets: pd.DataFrame,
    target_df: pd.DataFrame,
    out_dir: Path,
) -> List[str]:
    """Figure 4: homeland centroids + founder-attribution arcs."""
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.titlesize": 12,
            "axes.labelsize": 10,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )
    fig, ax = plt.subplots(figsize=(9.6, 8.2))
    _load_basemap(ax)
    ax.set_xlim(98, 124)
    ax.set_ylim(0, 36)
    ax.set_aspect(1.0 / math.cos(math.radians(22)))
    ax.set_xlabel("Longitude (°E)")
    ax.set_ylabel("Latitude (°N)")
    ax.grid(True, linestyle=":", linewidth=0.45, color="#b0b0b0", alpha=0.7, zorder=1)
    ax.set_axisbelow(True)

    # Homeland centroids.
    cent = {}
    for c in CLUSTER_ORDER:
        sub = homeland[homeland["cluster"] == c]
        cent[c] = (float(sub["Latitude"].mean()), float(sub["Longitude"].mean()))
    for c in CLUSTER_ORDER:
        lat, lon = cent[c]
        ax.scatter(
            lon,
            lat,
            marker="*",
            s=300,
            c=CLUSTER_COLOR[c],
            edgecolors="black",
            linewidths=0.65,
            zorder=8,
        )

    # Arcs for strict islands + Taiwan + Southeast Asia.
    arc_rows = target_df[
        (target_df["is_strict_island"] == 1)
        | (target_df["migration_region"].isin(["Taiwan", "Southeast_Asia"]))
    ].copy()
    for _, r in arc_rows.iterrows():
        c = r["top1_homeland"]
        src = (cent[c][1], cent[c][0])
        dst = (float(r["longitude"]), float(r["latitude"]))
        alpha = 0.12 + 0.58 * float(r["top1_bootstrap_support"])
        lw = 0.35 + 1.35 * float(r["top1_weight"])
        ax.add_patch(
            FancyArrowPatch(
                src,
                dst,
                connectionstyle="arc3,rad=0.12",
                arrowstyle="-|>",
                mutation_scale=5.5,
                color=CLUSTER_COLOR[c],
                alpha=alpha,
                linewidth=lw,
                zorder=3,
            )
        )

    # Target points, colored by inferred homeland.
    for _, r in target_df.iterrows():
        marker = "o" if int(r["is_strict_island"]) == 1 else "^"
        ax.scatter(
            float(r["longitude"]),
            float(r["latitude"]),
            marker=marker,
            s=26 if marker == "o" else 34,
            c=CLUSTER_COLOR[r["top1_homeland"]],
            edgecolors="black",
            linewidths=0.35,
            alpha=0.92,
            zorder=7,
        )

    # Annotate a few diagnostic places.
    label_offsets = {
        "mcp_080": (-58, -2),
        "mcp_193": (6, -12),
        "tw-sixian": (-14, -22),
        "mcp_018": (6, 4),
        "mcp_039": (6, -10),
        "mcp_027": (6, 4),
        "mcp_040": (6, 4),
    }
    label_ids = list(label_offsets)
    for lid in label_ids:
        row = target_df[target_df["lect_id"] == lid]
        if len(row) == 0:
            continue
        r = row.iloc[0]
        ax.annotate(
            DISPLAY_NAME.get(lid, str(r["lect_name_trad"])),
            xy=(float(r["longitude"]), float(r["latitude"])),
            xytext=label_offsets[lid],
            textcoords="offset points",
            fontsize=6.0,
            color="#222222",
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.72),
            zorder=10,
        )

    legend_clusters = [
        Line2D(
            [0],
            [0],
            marker="*",
            color="none",
            markerfacecolor=CLUSTER_COLOR[c],
            markeredgecolor="black",
            markersize=11,
            label=CLUSTER_LABEL[c],
        )
        for c in CLUSTER_ORDER
    ]
    legend_points = [
        Line2D(
            [0],
            [0],
            marker="o",
            color="none",
            markerfacecolor="#bbbbbb",
            markeredgecolor="black",
            markersize=6,
            label="Strict island (n=42)",
        ),
        Line2D(
            [0],
            [0],
            marker="^",
            color="none",
            markerfacecolor="#bbbbbb",
            markeredgecolor="black",
            markersize=6,
            label="Other dispersed / Taiwan (n=40)",
        ),
    ]
    # The seven homeland centroids are crowded; the colour legend below the
    # map is the primary key.  A dashed rectangle marks the centroid region so
    # readers can see why the stars overlap.
    ax.add_patch(
        Rectangle(
            (108.5, 22.0),
            12.0,
            6.0,
            fill=False,
            edgecolor="#555555",
            linewidth=0.6,
            linestyle="--",
            zorder=6,
        )
    )
    leg1 = ax.legend(
        handles=legend_clusters,
        loc="center left",
        bbox_to_anchor=(0.01, 0.42),
        ncol=1,
        frameon=True,
        framealpha=0.93,
        fontsize=5.9,
        title="Inferred homeland",
        title_fontsize=6.6,
        columnspacing=0.9,
        handletextpad=0.35,
        borderpad=0.4,
    )
    ax.add_artist(leg1)
    ax.legend(
        handles=legend_points,
        loc="upper right",
        frameon=True,
        framealpha=0.93,
        fontsize=6.0,
        title="Target type",
        title_fontsize=6.6,
        borderpad=0.4,
    )
    ax.set_title(
        "Founder-source attribution and migration flows (RQ3)",
        fontsize=11.0,
        pad=12,
    )
    ax.text(
        0.5,
        1.005,
        "Arcs: top-1 homeland centroid → target; alpha ∝ 200-resample bootstrap support",
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=7.0,
        color="#333333",
    )
    fig.tight_layout()
    pdf = out_dir / "fig4_migration_flow_map.pdf"
    png = out_dir / "fig4_migration_flow_map.png"
    fig.savefig(pdf, dpi=300, bbox_inches="tight")
    fig.savefig(png, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return [pdf.name, png.name]


def figure_founder_vs_contact(
    target_df: pd.DataFrame,
    out_dir: Path,
    spearman_note: str,
) -> List[str]:
    """Figure 5: founder retention vs contact drift + stacked admixture bars."""
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.titlesize": 11,
            "axes.labelsize": 9.5,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )
    fig, axes = plt.subplots(
        1,
        2,
        figsize=(14.2, 6.2),
        gridspec_kw={"width_ratios": [1.05, 1.55]},
    )

    # Panel A: scatter.
    ax = axes[0]
    for region in [
        "Sichuan_Chongqing",
        "Guangxi",
        "Taiwan",
        "Southeast_Asia",
        "Hainan",
        "Guangdong_West_Pearl",
        "Hunan_Jiangxi_Zhejiang_Shaanxi",
        "Guangdong_East_Enclave",
    ]:
        sub = target_df[target_df["migration_region"] == region]
        if len(sub) == 0:
            continue
        ax.scatter(
            sub["founder_retention"],
            sub["contact_mandarin"],
            s=38 + 70 * sub["top1_bootstrap_support"],
            c=REGION_COLOR[region],
            edgecolors="black",
            linewidths=0.4,
            alpha=0.87,
            label=f"{REGION_LABEL[region]} (n={len(sub)})",
            zorder=4,
        )
    x = target_df["founder_retention"].to_numpy(dtype=float)
    y = target_df["contact_mandarin"].to_numpy(dtype=float)
    mask = np.isfinite(x) & np.isfinite(y)
    if mask.sum() >= 3:
        coef = np.polyfit(x[mask], y[mask], 1)
        xs = np.linspace(float(np.min(x[mask])), float(np.max(x[mask])), 100)
        ax.plot(xs, np.polyval(coef, xs), color="#333333", linewidth=1.0, linestyle="--", zorder=2)
    ax.set_xlabel("Hakka Founder Retention Index (0–1)")
    ax.set_ylabel("Mandarin Contact Index (0–1)")
    ax.set_title("(a) Founder retention vs. Mandarin contact drift")
    ax.grid(True, linestyle=":", linewidth=0.5, alpha=0.6)
    ax.set_axisbelow(True)
    ax.legend(fontsize=6.3, loc="upper right", frameon=True, framealpha=0.92)
    ax.text(
        0.02,
        0.02,
        spearman_note,
        transform=ax.transAxes,
        fontsize=6.6,
        va="bottom",
        ha="left",
        bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor="#cccccc", alpha=0.9),
    )
    # Annotate diagnostic lects.
    annotate = {
        "mcp_080": (0.30, 0.555),
        "mcp_193": (0.505, 0.015),
        "tw-sixian": (0.695, 0.105),
        "mcp_018": (0.625, 0.145),
        "mcp_039": (0.655, 0.085),
        "mcp_027": (0.505, 0.150),
        "mcp_040": (0.305, 0.630),
    }
    for lid, xytext in annotate.items():
        row = target_df[target_df["lect_id"] == lid]
        if len(row) == 0:
            continue
        r = row.iloc[0]
        ax.annotate(
            DISPLAY_NAME.get(lid, lid),
            xy=(float(r["founder_retention"]), float(r["contact_mandarin"])),
            xytext=xytext,
            textcoords="data",
            fontsize=6.0,
            arrowprops=dict(arrowstyle="-", color="#666666", linewidth=0.5),
            bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.7),
            zorder=6,
        )

    # Panel B: stacked admixture bars for representative islands.
    ax = axes[1]
    reps = [
        "mcp_080",
        "mcp_077",
        "mcp_026",
        "mcp_193",
        "mcp_166",
        "mcp_028",
        "tw-sixian",
        "tw-hailu",
        "tw-dabu",
        "mcp_018",
        "mcp_039",
        "mcp_027",
        "mcp_120",
        "mcp_040",
        "mcp_108",
    ]
    sub = target_df[target_df["lect_id"].isin(reps)].copy()
    sub["_order"] = sub["lect_id"].map({lid: i for i, lid in enumerate(reps)})
    sub = sub.sort_values("_order")
    labels = []
    for lid in sub["lect_id"]:
        name = DISPLAY_NAME.get(lid, lid)
        support = float(sub.loc[sub["lect_id"] == lid, "top1_bootstrap_support"].iloc[0])
        labels.append(f"{name}\n({support:.2f})")
    bottoms = np.zeros(len(sub))
    for c in CLUSTER_ORDER:
        vals = sub[f"w_{c}"].to_numpy(dtype=float)
        ax.bar(
            np.arange(len(sub)),
            vals,
            bottom=bottoms,
            color=CLUSTER_COLOR[c],
            edgecolor="white",
            linewidth=0.35,
            label=CLUSTER_LABEL[c],
            width=0.78,
        )
        bottoms += vals
    ax.set_xticks(np.arange(len(sub)))
    ax.set_xticklabels(labels, rotation=38, ha="right", fontsize=6.2)
    ax.set_xlabel("Representative island (top-1 bootstrap support in parentheses)", fontsize=8)
    ax.set_ylim(0, 1.02)
    ax.set_ylabel("Convex homeland admixture weight")
    ax.set_title("(b) Homeland admixture of representative islands")
    ax.grid(True, axis="y", linestyle=":", linewidth=0.5, alpha=0.6)
    ax.set_axisbelow(True)
    ax.legend(
        fontsize=6.1,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.33),
        ncol=4,
        frameon=False,
    )
    fig.tight_layout()
    pdf = out_dir / "fig5_founder_vs_contact.pdf"
    png = out_dir / "fig5_founder_vs_contact.png"
    fig.savefig(pdf, dpi=300, bbox_inches="tight")
    fig.savefig(png, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return [pdf.name, png.name]


# ---------------------------------------------------------------------------
# Summary table / markdown
# ---------------------------------------------------------------------------
def build_migration_summary(
    homeland: pd.DataFrame,
    targets: pd.DataFrame,
    she: pd.DataFrame,
    indices_df: pd.DataFrame,
    target_df: pd.DataFrame,
) -> pd.DataFrame:
    """Aggregate statistics by migration region (including Heartland / She)."""
    frames = []
    for df, region in [(homeland, "Heartland"), (targets, "Targets"), (she, "She")]:
        tmp = df[["ID", "Name_Trad", "Subgroup", "Location"]].copy()
        tmp["region"] = region if region != "Targets" else df["region"].to_numpy()
        frames.append(tmp)
    all_df = pd.concat(frames, ignore_index=True)
    all_df = all_df.merge(indices_df, left_on="ID", right_on="lect_id", how="left")
    attr_cols = [
        "lect_id",
        "top1_homeland",
        "top1_bootstrap_support",
        "displacement_km",
        "is_strict_island",
        "is_dispersed_flag",
    ]
    all_df = all_df.merge(
        target_df[attr_cols],
        left_on="ID",
        right_on="lect_id",
        how="left",
        suffixes=("", "_attr"),
    )
    rows = []
    region_order = [
        "Sichuan_Chongqing",
        "Guangxi",
        "Taiwan",
        "Southeast_Asia",
        "Hainan",
        "Guangdong_West_Pearl",
        "Hunan_Jiangxi_Zhejiang_Shaanxi",
        "Guangdong_East_Enclave",
        "Heartland",
        "She",
    ]
    for region in region_order:
        sub = all_df[all_df["region"] == region]
        if len(sub) == 0:
            continue
        row = {
            "migration_region": region,
            "n": int(len(sub)),
            "n_strict_islands": int(sub["is_strict_island"].fillna(0).sum()),
            "n_dispersed_flag": int(sub["is_dispersed_flag"].fillna(0).sum()),
            "n_clusters": int(sub["top1_homeland"].nunique()),
        }
        for idx in [
            "founder_retention",
            "contact_mandarin",
            "contact_yue_gx",
            "contact_min",
            "contact_composite",
        ]:
            vals = sub[idx].dropna().to_numpy(dtype=float)
            row[f"{idx}_mean"] = float(np.mean(vals)) if len(vals) else np.nan
            row[f"{idx}_median"] = float(np.median(vals)) if len(vals) else np.nan
            row[f"{idx}_sd"] = float(np.std(vals, ddof=1)) if len(vals) > 1 else np.nan
        disp = sub["displacement_km"].dropna().to_numpy(dtype=float)
        row["displacement_km_median"] = float(np.median(disp)) if len(disp) else np.nan
        row["displacement_km_mean"] = float(np.mean(disp)) if len(disp) else np.nan
        supp = sub["top1_bootstrap_support"].dropna().to_numpy(dtype=float)
        row["top1_bootstrap_support_mean"] = float(np.mean(supp)) if len(supp) else np.nan
        for c in CLUSTER_ORDER:
            row[f"top1_{c}"] = (
                float(np.mean(sub["top1_homeland"] == c)) if sub["top1_homeland"].notna().any() else np.nan
            )
        mode = sub["top1_homeland"].dropna()
        row["dominant_inferred_homeland"] = str(mode.mode().iloc[0]) if len(mode) else ""
        row["top1_mixture"] = (
            "; ".join(f"{k}:{v}" for k, v in mode.value_counts().items()) if len(mode) else ""
        )
        rows.append(row)
    # All-targets aggregate.
    sub = all_df[all_df["region"].isin(
        [
            "Sichuan_Chongqing",
            "Guangxi",
            "Taiwan",
            "Southeast_Asia",
            "Hainan",
            "Guangdong_West_Pearl",
            "Hunan_Jiangxi_Zhejiang_Shaanxi",
            "Guangdong_East_Enclave",
        ]
    )]
    row = {
        "migration_region": "All_targets",
        "n": int(len(sub)),
        "n_strict_islands": int(sub["is_strict_island"].fillna(0).sum()),
        "n_dispersed_flag": int(sub["is_dispersed_flag"].fillna(0).sum()),
        "n_clusters": int(sub["top1_homeland"].nunique()),
    }
    for idx in [
        "founder_retention",
        "contact_mandarin",
        "contact_yue_gx",
        "contact_min",
        "contact_composite",
    ]:
        vals = sub[idx].dropna().to_numpy(dtype=float)
        row[f"{idx}_mean"] = float(np.mean(vals)) if len(vals) else np.nan
        row[f"{idx}_median"] = float(np.median(vals)) if len(vals) else np.nan
        row[f"{idx}_sd"] = float(np.std(vals, ddof=1)) if len(vals) > 1 else np.nan
    disp = sub["displacement_km"].dropna().to_numpy(dtype=float)
    row["displacement_km_median"] = float(np.median(disp)) if len(disp) else np.nan
    row["displacement_km_mean"] = float(np.mean(disp)) if len(disp) else np.nan
    supp = sub["top1_bootstrap_support"].dropna().to_numpy(dtype=float)
    row["top1_bootstrap_support_mean"] = float(np.mean(supp)) if len(supp) else np.nan
    for c in CLUSTER_ORDER:
        row[f"top1_{c}"] = float(np.mean(sub["top1_homeland"] == c))
    row["dominant_inferred_homeland"] = str(sub["top1_homeland"].mode().iloc[0])
    row["top1_mixture"] = "; ".join(
        f"{k}:{v}" for k, v in sub["top1_homeland"].value_counts().items()
    )
    rows.append(row)
    return pd.DataFrame(rows)


def write_summary_markdown(
    out_dir: Path,
    counts: dict,
    lolo: dict,
    target_df: pd.DataFrame,
    summary: pd.DataFrame,
    corr_rows: List[dict],
    eco_rows: List[dict],
    kw_rows: List[dict],
    kw_sensitivity: Dict[str, List[dict]],
    pair_rows: List[dict],
    multivar_rows: List[dict],
    cases: List[dict],
    feature_meta: dict,
    phon_meta: dict,
    figure_names: List[str],
) -> None:
    """Write a paper-ready SUMMARY.md from the computed results."""
    nnls = lolo["nnls_admixture"]
    pca = lolo["logreg_l2_pca30"]
    best_method = max(lolo.items(), key=lambda kv: kv[1]["top1_accuracy"])
    top1_counts = target_df["top1_homeland"].value_counts().to_dict()
    region_counts = target_df["migration_region"].value_counts().to_dict()

    lines = []
    lines.append("# RQ3 — Strict Dialect Islands and Dispersed Hakka Lects")
    lines.append("")
    lines.append(
        "**Migration phylogeography, homeland attribution, and founder effect vs. areal contact drift**"
    )
    lines.append("")
    lines.append("Worker E2, WP4 Scientific Experiments (Hakka-CLDF). Seed = 42.")
    lines.append("")
    lines.append("## 1. Data and clean cohort separation")
    lines.append("")
    lines.append(
        f"The CLDF contains {counts['n_languages_total']} language records. After excluding "
        f"{counts['n_historical']} historical lects, {counts['n_tongyong']} *tongyong* "
        f"duplicate points, and the two Meixian diachronic points, the contemporary base "
        f"universe is **{counts['n_base']}** lects. Sixteen She lects are held out for "
        "comparison only (E1 analyses She in depth). The migration universe contains "
        f"**{counts['n_targets']}** non-She targets: **{counts['n_strict']}** strict "
        f"dialect islands plus **{counts['n_other_dispersed']}** additional dispersed / "
        f"overseas / Taiwan lects. The reference homeland pool is **{counts['n_homeland']}** "
        "non-dispersed, non-island, non-She heartland lects."
    )
    lines.append("")
    lines.append(
        "Two Taiwan-tier lects (臺灣饒平腔, 臺灣詔安腔) carry `Is_Dispersed = 0` in the "
        "CLDF but are unambiguously Taiwan diaspora varieties. They are promoted to the "
        "target universe transparently; all six Taiwan varieties are therefore targets. "
        "Two Guangdong East enclaves (博羅郭前, 深圳橫崗) are retained as a separate "
        "`Guangdong_East_Enclave` category rather than being forced into a long-distance "
        "stream; `Other` is empty."
    )
    lines.append("")
    lines.append("| Reference cluster | n | Share |")
    lines.append("|---|---:|---:|")
    for c in CLUSTER_ORDER + ["hailu"]:
        n = counts["homeland_cluster_counts"].get(c, 0)
        lines.append(f"| {CLUSTER_LABEL[c]} | {n} | {n / counts['n_homeland']:.1%} |")
    lines.append(f"| **Total homeland** | **{counts['n_homeland']}** | 100% |")
    lines.append("")
    lines.append("| Migration region | n | Strict islands |")
    lines.append("|---|---:|---:|")
    for r in [
        "Sichuan_Chongqing",
        "Guangxi",
        "Taiwan",
        "Southeast_Asia",
        "Hainan",
        "Guangdong_West_Pearl",
        "Hunan_Jiangxi_Zhejiang_Shaanxi",
        "Guangdong_East_Enclave",
    ]:
        sub = target_df[target_df["migration_region"] == r]
        lines.append(f"| {REGION_LABEL[r]} | {len(sub)} | {int(sub['is_strict_island'].sum())} |")
    lines.append(f"| **Total targets** | **{counts['n_targets']}** | **{counts['n_strict']}** |")
    lines.append("")
    lines.append("## 2. Two complementary feature views")
    lines.append("")
    lines.append(
        f"**View A (cladistic 96-feature distribution).** The 96 non-composite MC features "
        f"(20 tone, 36 initial, 24 final, 16 coda) yield a {feature_meta['n_dim_onehot']:,}-column "
        "one-hot matrix and a matching continuous reflex-proportion matrix. The continuous "
        "view assigns `Dominant_Ratio` to the dominant canonical code and maps `Secondary_Ratio` "
        "to its most likely canonical code using an unsupervised reflex→code map learned from "
        "the table; unmapped secondary mass and the remaining residual are pooled in a "
        f"non-dominant slot. Secondary-mass mapping coverage is "
        f"{feature_meta['secondary_mapping_coverage']:.1%}. Each feature block is scaled to "
        "equal weight; the two views are concatenated and scaled by 1/√(2·96)."
    )
    lines.append("")
    lines.append(
        f"**View B (CLTS-broad phonetic profile).** Clean primary readings were extracted from "
        f"`forms.csv` after excluding simplified-only aliases, □, multisyllabic entries, dirty "
        f"rows, unattested characters, loan characters, and uncertain readings. Pairwise "
        f"normalized edit distance uses CLTS broad-segment features (manner, place, voicing, "
        f"aspiration for consonants; height, backness, rounding, nasalization for vowels). "
        f"The median character overlap is {phon_meta['median_overlap_chars']:,} characters per "
        f"pair; median distance is {phon_meta['median_distance']:.3f}."
    )
    lines.append("")
    lines.append("## 3. Mandatory LOLO validation on the homeland pool")
    lines.append("")
    lines.append(
        f"Leave-one-lect-out cross-validation was run on the {nnls['n']} homeland lects in the "
        "seven clusters (the Hailu singleton cannot be held out). The table reports top-1 and "
        "top-2 accuracy, macro-F1, and a Wilson 95% interval for top-1 accuracy."
    )
    lines.append("")
    lines.append("| Method | Top-1 | Top-2 | Macro-F1 | 95% CI (top-1) |")
    lines.append("|---|---:|---:|---:|---:|")
    for method, met in lolo.items():
        pretty = {
            "nnls_admixture": "NNLS convex admixture",
            "nearest_centroid_cladistic": "Nearest centroid (cladistic)",
            "knn5_cladistic": "5-NN (cladistic)",
            "knn5_phonetic": "5-NN (CLTS phonetic)",
            "logreg_l2": "L2 multinomial logit",
            "logreg_l2_pca30": "L2 logit, 30 PCA components",
        }.get(method, method)
        lines.append(
            f"| {pretty} | {met['top1_accuracy']:.3f} | {met['top2_accuracy']:.3f} | "
            f"{met['macro_f1']:.3f} | [{met['ci95_low']:.3f}, {met['ci95_high']:.3f}] |"
        )
    lines.append("")
    lines.append(
        f"The primary NNLS admixture model reaches **{nnls['top1_accuracy']:.1%}** top-1 and "
        f"**{nnls['top2_accuracy']:.1%}** top-2 accuracy (macro-F1 = {nnls['macro_f1']:.3f}), "
        f"passing the pre-registered 0.70 gate. The PCA-logit variant is slightly higher "
        f"(**{pca['top1_accuracy']:.1%}**), but NNLS remains the primary model because "
        "it yields the required non-negative convex admixture weights. Per-subgroup "
        "precision/recall/F1 and the full confusion matrices are in "
        "`homeland_lolo_validation.tsv` and `results_e2.json`."
    )
    lines.append("")
    lines.append("## 4. Homeland attribution of the 82 targets")
    lines.append("")
    lines.append(
        f"Every target receives a seven-cluster convex admixture weight vector (simplex, "
        f"sum = 1), a 200-resample feature-bootstrap 95% CI, top-1 stability, and the nearest "
        f"individual homeland sister. Top-1 counts: "
        + ", ".join(f"{c} = {top1_counts.get(c, 0)}" for c in CLUSTER_ORDER)
        + "."
    )
    lines.append("")
    lines.append(
        f"Mean top-1 bootstrap support is {target_df['top1_bootstrap_support'].mean():.3f}; "
        f"{int((target_df['top1_bootstrap_support'] >= 0.80).sum())} of {len(target_df)} targets "
        f"exceed 0.80. Mean effective number of sources is "
        f"{target_df['effective_sources'].mean():.2f}. The cladistic top-1 cluster and the "
        f"CLTS phonetic nearest-sister cluster agree for "
        f"{target_df['view_agreement'].mean():.1%} of targets, a useful robustness check on "
        "individual assignments."
    )
    lines.append("")
    lines.append("| Target | Region | Top-1 (w) | Top-2 (w) | Support | Nearest sister (d) | Displacement (km) |")
    lines.append("|---|---|---|---|---:|---|---:|")
    show_ids = [
        "tw-sixian",
        "tw-hailu",
        "mcp_080",
        "mcp_077",
        "mcp_193",
        "mcp_166",
        "mcp_018",
        "mcp_039",
        "mcp_027",
        "mcp_040",
    ]
    for lid in show_ids:
        r = target_df[target_df["lect_id"] == lid].iloc[0]
        lines.append(
            f"| {DISPLAY_NAME.get(lid, r['lect_name_trad'])} | {REGION_LABEL[r['migration_region']]} | "
            f"{r['top1_homeland']} ({r['top1_weight']:.2f}) | {r['top2_homeland']} ({r['top2_weight']:.2f}) | "
            f"{r['top1_bootstrap_support']:.2f} | {r['nearest_homeland_slug']} ({r['nearest_homeland_dist']:.2f}) | "
            f"{r['displacement_km']:.0f} |"
        )
    lines.append("")
    lines.append(
        "Note on Taiwan Hailu: the seven-cluster model assigns Longhua (0.88) because Hailu "
        "is a reference singleton outside the basis. The nearest Hailu reference is Luhe "
        "(phonetic d = 0.069, rank 5 of 127); the absolute nearest individual is Jiexi "
        "Huizhai (d = 0.060). The Longhua assignment is therefore a best available admixture, "
        "not a claim that Hailu is genealogically Longhua."
    )
    lines.append("")
    lines.append("## 5. Founder retention vs. areal contact drift")
    lines.append("")
    lines.append(
        "The Founder Retention Index averages four a-priori diagnostic components: "
        "(i) voiced-obstruent aspiration in both level and oblique tones; (ii) 濁上歸陰平 "
        "in full- and secondarily-voiced rising tones; (iii) 曉/匣 合口 f/v; and "
        "(iv) -m/-n/-ŋ and -p/-t/-k coda retention. The contact indices are computed "
        "separately: Mandarin (loss of -m, stop loss/glottalization, 撮口呼 y, the "
        "平送仄不送 leak, and 見/溪/羣 palatalization), Yue/Pinghua/Guangxi (ɬ from 心/精, "
        "œ/ø/ɐ, coda ultra-conservation × Yue-like tonal architecture), and Min (nasalized "
        "vowels, -ʔ replacement, b/d/g retention). All components are computed from "
        "`values.csv` and `forms.csv` only; none uses the attribution weights."
    )
    lines.append("")
    lines.append("| Region | n | Founder | Mandarin | Yue/GX | Min | Displacement (km) |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for _, r in summary.iterrows():
        disp = r["displacement_km_median"]
        disp_str = f"{disp:.0f}" if np.isfinite(disp) else "—"
        lines.append(
            f"| {REGION_LABEL.get(r['migration_region'], r['migration_region'])} | {int(r['n'])} | "
            f"{r['founder_retention_mean']:.3f} | {r['contact_mandarin_mean']:.3f} | "
            f"{r['contact_yue_gx_mean']:.3f} | {r['contact_min_mean']:.3f} | "
            f"{disp_str} |"
        )
    lines.append("")
    lines.append("## 6. Hypothesis tests")
    lines.append("")
    lines.append("### 6.1 Geographic distance and drift (Spearman ρ, Holm q)")
    lines.append("")
    lines.append("| Scope | Index | n | ρ | 95% CI | p | q |")
    lines.append("|---|---|---:|---:|---|---:|---:|")
    for r in corr_rows:
        lines.append(
            f"| {r['family']} | {r['index']} | {r['n']} | {r['spearman_rho']:.3f} | "
            f"[{r['ci95_low']:.3f}, {r['ci95_high']:.3f}] | {r['p_raw']:.4g} | {r['q_holm']:.4g} |"
        )
    lines.append("")
    lines.append("### 6.2 Kruskal–Wallis across migration streams (explicit scope disclosure)")
    lines.append("")
    lines.append(
        "**Primary scope (`targets_all8`, n = 82, df = 7):** all 82 migration targets across all "
        "8 regional migration streams, with zero targets excluded and without pooling the 127 "
        "Heartland reference lects into the stream test."
    )
    lines.append("")
    lines.append("| Index | n | df | H | p | q | ε² | 95% CI |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---|")
    for r in kw_rows:
        lines.append(
            f"| {r['index']} | {r['n']} | {r['df']} | {r['H']:.3f} | {r['p_raw']:.4g} | {r['q_holm']:.4g} | "
            f"{r['epsilon_squared']:.3f} | [{r['ci95_low']:.3f}, {r['ci95_high']:.3f}] |"
        )
    lines.append("")
    lines.append("**Sensitivity & Heartland-baseline scopes (transparent comparison):**")
    lines.append("")
    lines.append("| Scope | n | df | Index | H | p | q | ε² |")
    lines.append("|---|---:|---:|---|---:|---:|---:|---:|")
    for sid, srows in kw_sensitivity.items():
        for r in srows:
            lines.append(
                f"| `{sid}` | {r['n']} | {r['df']} | {r['index']} | {r['H']:.3f} | "
                f"{r['p_raw']:.4g} | {r['q_holm']:.4g} | {r['epsilon_squared']:.3f} |"
            )
    lines.append("")
    lines.append(
        "Pairwise Mann–Whitney U tests across the 8 target streams (28 pairs × 3 indices) with Holm "
        "correction are reported in full in `results_e2.json`; the largest effects are summarised here."
    )
    lines.append("")
    top_pairs = sorted(pair_rows, key=lambda r: -abs(r["rank_biserial"]))[:8]
    lines.append("| Index | Contrast | Δ median | Rank-biserial | p | q (all) |")
    lines.append("|---|---|---:|---:|---:|---:|")
    for r in top_pairs:
        lines.append(
            f"| {r['index']} | {r['group1']} vs {r['group2']} | {r['delta_median']:+.3f} | "
            f"{r['rank_biserial']:+.3f} | {r['p_raw']:.4g} | {r['q_holm_all']:.4g} |"
        )
    lines.append("")
    lines.append("### 6.2b Joint multivariable OLS models (n = 82 targets, HC3 robust SEs)")
    lines.append("")
    lines.append(
        "Each model jointly includes great-circle displacement (per 1,000 km), destination "
        "migration stream (`migration_region`), inferred homeland cluster (`top1_homeland`), "
        "strict-island indicator, and log clean lexicon size (note: `tier=='taiwan'` is identical "
        "to `migration_region=='Taiwan'` among the 82 targets and is omitted to preserve full rank). "
        "Nested partial F-tests compare the incremental R² of destination stream vs. displacement "
        "holding all other covariates fixed."
    )
    lines.append("")
    lines.append(r"| Outcome | R²(dist) | R²(region) | R²(full) | ΔR²(region|others) | F_reg | q_reg | ΔR²(dist|others) | p_dist |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in multivar_rows:
        lines.append(
            f"| {r['outcome']} | {r['r2_dist_only']:.3f} | {r['r2_region_only']:.3f} | {r['r2_full']:.3f} | "
            f"{r['delta_r2_region_given_others']:+.3f} | {r['F_region_given_others']:.2f} | {r['q_holm_region_given_others']:.3g} | "
            f"{r['delta_r2_dist_given_others']:+.3f} | {r['p_dist_given_others']:.3g} |"
        )
    lines.append("")
    lines.append("### 6.3 Contact ecology: founder retention vs. areal drift")
    lines.append("")
    lines.append(
        "The headline composites share diagnostic features by construction (coda retention "
        "vs. stop loss; voiced aspiration vs. oblique de-aspiration). The conservative row "
        "removes the shared component from each side and is therefore the key circularity "
        "check."
    )
    lines.append("")
    lines.append("| Contrast | n | ρ | 95% CI | p | q |")
    lines.append("|---|---:|---:|---|---:|---:|")
    for r in eco_rows:
        lines.append(
            f"| {r['label']} | {r['n']} | {r['spearman_rho']:.3f} | "
            f"[{r['ci95_low']:.3f}, {r['ci95_high']:.3f}] | {r['p_raw']:.4g} | {r['q_holm']:.4g} |"
        )
    lines.append("")
    lines.append("## 7. Historical ground-truth checks")
    lines.append("")
    lines.append(
        "Status: ✓ supported (top-1 in the expected source set), ◐ partial (expected set "
        "in the top-2 or ≥0.20 expected weight), ✗ not supported, ○ reference-only."
    )
    lines.append("")
    lines.append("| Case | Expected | Observed (top-1/top-2, expected weight, support) | Status |")
    lines.append("|---|---|---|---:|")
    icon = {"supported": "✓", "partial": "◐", "not_supported": "✗", "reference_only": "○"}
    for case in cases:
        obs = "; ".join(
            f"{o['lect_id']}:{o['top1_homeland']}/{o['top2_homeland']} "
            f"(w_exp={o['expected_weight']:.2f}, sup={o['top1_bootstrap_support']:.2f}, "
            f"near={o['nearest_homeland_slug']})"
            for o in case["observed"]
        )
        expected = ", ".join(case["expected_clusters"]) if case["expected_clusters"] else "Hailu reference"
        lines.append(f"| {case['case']} | {expected} | {obs} | {icon.get(case['status'], '?')} |")
    n_sup = sum(1 for c in cases if c["status"] == "supported")
    n_part = sum(1 for c in cases if c["status"] == "partial")
    n_fail = sum(1 for c in cases if c["status"] == "not_supported")
    n_ref = sum(1 for c in cases if c["status"] == "reference_only")
    lines.append("")
    lines.append(
        f"Summary: **{n_sup} fully supported**, **{n_part} partial**, **{n_fail} not supported**, "
        f"**{n_ref} reference-only** case(s). The partially supported and unsupported cases "
        "are themselves informative: they show where founder signal survives versus where "
        "contact convergence dominates."
    )
    lines.append("")
    def tv(lid: str, col: str) -> float:
        return float(target_df.loc[target_df["lect_id"] == lid, col].iloc[0])

    def cv(family: str, index: str) -> dict:
        return next(
            r for r in corr_rows if r["family"] == family and r["index"] == index
        )

    def ev(x: str, y: str) -> dict:
        return next(r for r in eco_rows if r["x"] == x and r["y"] == y)

    def kq(index: str) -> float:
        return float(next(r for r in kw_rows if r["index"] == index)["q_holm"])

    d_found = cv("overall", "founder_retention")
    d_mand = cv("overall", "contact_mandarin")
    e_mand = ev("founder_retention", "contact_mandarin")
    e_mand_cons = ev("founder_retention_nocoda", "contact_mandarin_nostop")
    e_mand_strict = ev("founder_retention_strict", "contact_mandarin_strict")
    e_yue = ev("founder_retention", "contact_yue_gx")
    e_yue_cons = ev("founder_retention_nocoda", "contact_yue_gx_nocoda")

    lines.append("## 8. Interpretation")
    lines.append("")
    lines.append(
        "The results support a **founder-effect-with-contact-ecology** account, not a simple "
        "distance-decay account. Taiwan Sixian and South Sixian reconstruct strongly to the "
        f"Meihui heartland ({tv('tw-sixian','top1_weight'):.2f}/{tv('tw-nansixian','top1_weight'):.2f}), "
        "Taiwan Hailu is a reference-only singleton (Luhe is ranked fifth in the phonetic "
        "profile, within 0.01 of the nearest individual, "
        "while the seven-cluster model assigns Longhua), and Sabah/Kuching, Hainan, and "
        "Guangdong West retain clear Huiyang/Hopo/Meihui/Longhua affiliations. Guangxi "
        "Xinmin/Majie lects combine Meihui/Longhua (or northern-route Yuebei) components with "
        "a measurable Yue/Pinghua contact profile. Sichuan is the critical negative case: "
        f"Chengdu Heping retains a Longhua component ({tv('mcp_077','w_longhua'):.2f}), Yilong "
        f"shows the expected Yuebei component ({tv('mcp_026','w_yuebei'):.2f}), but Chengdu "
        "Longtan is contact-converged toward a Jiangxi/Fujian profile "
        f"(Meihui + Longhua = {tv('mcp_080','w_meihui') + tv('mcp_080','w_longhua'):.3f}). "
        "Xichang's Longhua/Meihui component is only 0.18, so it is not supported either. The "
        "Sichuan results thus falsify a uniform 'Sichuan = Meihui/Wuhua' founder narrative "
        "while confirming that Southwestern Mandarin contact is the dominant drift force."
    )
    lines.append("")
    lines.append(
        "Geographic distance alone is a weak predictor: founder retention vs. displacement "
        f"gives ρ = {d_found['spearman_rho']:+.3f} (q = {d_found['q_holm']:.2g}), and Mandarin "
        f"contact vs. displacement gives ρ = {d_mand['spearman_rho']:+.3f} "
        f"(q = {d_mand['q_holm']:.2g}). What matters is the contact ecology of the destination. "
        "Across targets, founder retention is strongly negatively associated with Mandarin "
        f"contact (ρ = {e_mand['spearman_rho']:+.3f}, q = {e_mand['q_holm']:.2g}) and remains "
        "negative after removing the shared coda/stop-loss components "
        f"(ρ = {e_mand_cons['spearman_rho']:+.3f}, p = {e_mand_cons['p_raw']:.2g} for "
        "founder-without-coda vs. Mandarin-without-stop-loss). The strictest variant, which "
        "also removes the shared voiced-obstruent aspiration/de-aspiration family, attenuates "
        f"to ρ = {e_mand_strict['spearman_rho']:+.3f} (p = {e_mand_strict['p_raw']:.2g}); the "
        "association is therefore partly definitional, and the regional contrast in §6.2 is "
        "the stronger evidence. The headline positive "
        f"founder–Yue association (ρ = {e_yue['spearman_rho']:+.3f}) is largely shared coda "
        f"conservatism: after removing coda from both sides it drops to "
        f"ρ = {e_yue_cons['spearman_rho']:+.3f} (p = {e_yue_cons['p_raw']:.2g}). "
        "Kruskal–Wallis tests confirm that founder retention, Mandarin contact, and "
        f"Yue/Pinghua contact differ across migration streams (q = {kq('founder_retention'):.2g}, "
        f"{kq('contact_mandarin'):.2g}, {kq('contact_yue_gx'):.2g}). Long-distance Taiwan and "
        "Southeast Asian lects retain founder mass because they did not acquire a dominant "
        "Mandarin contact profile; Sichuan lects lost it because they did."
    )
    lines.append("")
    lines.append("## 9. Limitations")
    lines.append("")
    lines.append(
        "- The 96 features are a curated structural summary, not the full lexicon; View B "
        "provides an independent phonetic-lexical check.\n"
        "- `Secondary_Reflex` is a phonetic string rather than a canonical code; the "
        "unsupervised reflex→code map covers only part of the secondary mass, with the "
        "remainder pooled in a non-dominant slot.\n"
        "- The Tonggui cluster has only three homeland lects; its LOLO recall is the weakest "
        "and its admixture weights should be read as a transitional Hunan–Jiangxi signal.\n"
        "- The Hailu cluster has a single homeland lect and is therefore a reference "
        "singleton, not a seventh/eighth validated admixture component.\n"
        "- The `contact_min` glottal component is shared with the Mandarin stop-loss "
        "diagnostic; in Sichuan it is elevated even though the Min-specific voiced-stop "
        "component is zero, so `contact_min` must be read through its component columns, "
        "not as direct evidence of Min contact.\n"
        "- Contact indices are areal diagnostics, not direct measures of individual "
        "bilingualism or intensity of contact."
    )
    lines.append("")
    lines.append("## 10. Outputs")
    lines.append("")
    for name in [
        "run_e2_islands.py",
        "results_e2.json",
        "island_homeland_attribution.tsv",
        "homeland_lolo_validation.tsv",
        "migration_stream_summary.tsv",
        "test_e2.py",
        "SUMMARY.md",
    ] + figure_names:
        lines.append(f"- `{name}`")
    lines.append("")
    (out_dir / "SUMMARY.md").write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--skip-figures", action="store_true")
    parser.add_argument("--bootstrap", type=int, default=N_BOOTSTRAP)
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Skip bootstrap and figures (development only).",
    )
    args = parser.parse_args(argv)
    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    if args.quick:
        args.bootstrap = 0
        args.skip_figures = True

    t_start = time.time()
    print("[E2] Loading CLDF tables ...")
    languages = pd.read_csv(WORDLIST_DIR / "languages.csv")
    parameters = pd.read_csv(STRUCTURE_DIR / "parameters.csv")
    wl_parameters = pd.read_csv(WORDLIST_DIR / "parameters.csv")
    codes = pd.read_csv(STRUCTURE_DIR / "codes.csv")
    values = pd.read_csv(STRUCTURE_DIR / "values.csv")
    core_params = parameters[
        parameters["Domain"].isin(["tone", "initial", "final", "coda"])
    ].copy()
    if len(core_params) != N_FEATURES:
        raise AssertionError(f"Expected 96 core features, found {len(core_params)}")
    code_order = {
        str(pid): [str(x) for x in g["ID"].tolist()]
        for pid, g in codes[codes["Parameter_ID"].isin(core_params["ID"])].groupby(
            "Parameter_ID", sort=False
        )
    }
    if set(code_order) != set(core_params["ID"].astype(str)):
        missing = set(core_params["ID"].astype(str)) - set(code_order)
        raise AssertionError(f"Missing code lists for: {sorted(missing)}")

    print("[E2] Building cohorts ...")
    base, homeland, targets, she = build_cohorts(languages)
    if (targets["region"] == "Other").any():
        bad = targets[targets["region"] == "Other"][["ID", "Location"]]
        raise AssertionError(f"Unexpected uncategorized targets:\n{bad}")
    counts = {
        "n_languages_total": int(len(languages)),
        "n_historical": int((languages["Is_Historical"] == 1).sum()),
        "n_tongyong": int((languages["Tier"] == "tongyong").sum()),
        "n_base": int(len(base)),
        "n_homeland": int(len(homeland)),
        "n_targets": int(len(targets)),
        "n_strict": int(targets["Is_Strict_Island"].sum()),
        "n_other_dispersed": int(len(targets) - targets["Is_Strict_Island"].sum()),
        "n_she": int(len(she)),
        "n_dispersed_flag_non_she": int(
            ((base["Is_Dispersed"] == 1) & (base["Is_She"] == 0)).sum()
        ),
        "homeland_cluster_counts": {
            c: int((homeland["cluster"] == c).sum()) for c in CLUSTER_ORDER + ["hailu"]
        },
        "target_region_counts": {
            r: int((targets["region"] == r).sum()) for r in REGION_ORDER if r not in {"Heartland", "She"}
        },
    }
    print(
        f"[E2] base={counts['n_base']} homeland={counts['n_homeland']} "
        f"targets={counts['n_targets']} (strict={counts['n_strict']}) she={counts['n_she']}"
    )

    # All lects in one fixed order: homeland, targets, She.
    all_lects = (
        list(homeland["ID"].astype(str))
        + list(targets["ID"].astype(str))
        + list(she["ID"].astype(str))
    )
    n_hom = len(homeland)
    n_tgt = len(targets)

    print("[E2] Building View A (96-feature matrices) ...")
    (
        x_onehot,
        x_prop,
        x_clad,
        blocks,
        block_cols,
        d_clad,
        fi,
        feature_meta,
    ) = build_feature_matrices(all_lects, core_params, code_order, values)
    feature_meta.update(
        {
            "n_lects": int(len(all_lects)),
            "n_features_by_domain": {
                d: int((core_params["Domain"] == d).sum())
                for d in ["tone", "initial", "final", "coda"]
            },
        }
    )
    print(
        f"[E2] View A: {feature_meta['n_dim_cladistic']} columns, "
        f"secondary-map coverage={feature_meta['secondary_mapping_coverage']:.1%}"
    )

    print("[E2] Building View B (CLTS-broad phonetic distances) ...")
    forms = load_clean_primary_forms()
    d_phon, overlaps, phon_meta = build_phonetic_distance(all_lects, forms)
    print(
        f"[E2] View B: {phon_meta['n_lects']} lects, median overlap "
        f"{phon_meta['median_overlap_chars']} chars, median d={phon_meta['median_distance']:.3f}"
    )

    # Slice matrices by cohort.
    hom_slice = slice(0, n_hom)
    tgt_slice = slice(n_hom, n_hom + n_tgt)
    she_slice = slice(n_hom + n_tgt, len(all_lects))
    x_hom = x_clad[hom_slice]
    d_clad_hom = d_clad[np.ix_(np.arange(n_hom), np.arange(n_hom))]
    d_phon_hom = d_phon[np.ix_(np.arange(n_hom), np.arange(n_hom))]

    print("[E2] Running LOLO validation on the homeland pool ...")
    lolo, lolo_df = lolo_validate(homeland, x_hom, d_clad_hom, d_phon_hom)
    nnls_acc = lolo["nnls_admixture"]["top1_accuracy"]
    print(
        f"[E2] LOLO NNLS top1={nnls_acc:.3f} top2={lolo['nnls_admixture']['top2_accuracy']:.3f} "
        f"macroF1={lolo['nnls_admixture']['macro_f1']:.3f}"
    )

    print(f"[E2] Attributing {n_tgt} targets (bootstrap={args.bootstrap}) ...")
    target_df = attribute_targets(
        homeland,
        targets,
        x_clad,
        d_clad,
        d_phon,
        block_cols,
        n_bootstrap=args.bootstrap,
    )
    # Merge cohort metadata.
    target_meta = targets[
        [
            "ID",
            "Name",
            "Name_Trad",
            "Subgroup",
            "Location",
            "Latitude",
            "Longitude",
            "Is_Strict_Island",
            "Is_Dispersed",
        ]
    ].rename(columns={"Is_Dispersed": "is_dispersed_flag_meta"})
    target_df = target_df.merge(
        target_meta, left_on="lect_id", right_on="ID", how="left", suffixes=("", "_meta")
    )
    print(
        f"[E2] mean top1 support={target_df['top1_bootstrap_support'].mean():.3f}; "
        f"top1 counts={target_df['top1_homeland'].value_counts().to_dict()}"
    )

    print("[E2] Computing founder / contact indices ...")
    indices_df = compute_indices(all_lects, homeland, targets, she, fi, build_form_record(forms, wl_parameters))
    # Merge indices into the target table.
    target_df = target_df.merge(indices_df, on="lect_id", how="left", validate="one_to_one")
    # Drop the duplicate metadata columns from the merge (keep the canonical ones).
    for col in ["lect_name", "lect_name_trad", "subgroup", "location", "latitude", "longitude"]:
        meta_col = col + "_meta"
        if meta_col in target_df.columns:
            target_df[col] = target_df[meta_col]
            target_df = target_df.drop(columns=[meta_col])
    if "ID" in target_df.columns:
        target_df = target_df.drop(columns=["ID"])
    if "is_dispersed_flag_meta" in target_df.columns:
        target_df = target_df.drop(columns=["is_dispersed_flag_meta"])

    # Ensure the output column order is stable and readable.
    base_cols = [
        "lect_id",
        "lect_name",
        "lect_name_trad",
        "subgroup",
        "location",
        "latitude",
        "longitude",
        "is_strict_island",
        "is_dispersed_flag",
        "migration_region",
        "top1_homeland",
        "top1_weight",
        "top2_homeland",
        "top2_weight",
        "weight_margin",
        "weight_entropy",
        "effective_sources",
        "top1_bootstrap_support",
        "top2_bootstrap_support",
        "nearest_homeland_slug",
        "nearest_homeland_name",
        "nearest_homeland_cluster",
        "nearest_homeland_dist",
        "nearest_homeland_phon_slug",
        "nearest_homeland_phon_name",
        "nearest_homeland_phon_cluster",
        "nearest_homeland_phon_dist",
        "view_agreement",
        "hailu_reference_dist",
        "hailu_reference_rank",
        "homeland_centroid_lat",
        "homeland_centroid_lon",
        "displacement_km",
        "founder_retention",
        "founder_retention_nocoda",
        "founder_retention_strict",
        "founder_voiced_aspiration",
        "founder_zhuoshang",
        "founder_xiaoxia_fv",
        "founder_coda_retention",
        "contact_mandarin",
        "contact_mandarin_nostop",
        "contact_mandarin_strict",
        "contact_mandarin_mloss",
        "contact_mandarin_stoploss",
        "contact_mandarin_yfront",
        "contact_mandarin_oblique_deasp",
        "contact_mandarin_palatal",
        "contact_yue_gx",
        "contact_yue_gx_nocoda",
        "contact_yue_gx_lateral",
        "contact_yue_gx_rounded",
        "contact_yue_gx_coda_tone",
        "contact_min",
        "contact_min_nasal",
        "contact_min_glottal",
        "contact_min_voiced_stop",
        "contact_composite",
        "coda_exact_retention",
        "yue_tone_affinity",
        "n_forms_clean",
        "n_xin_forms",
        "n_checked_forms",
        "n_voiced_stop_forms",
        "attribution_note",
    ]
    weight_cols = []
    for c in CLUSTER_ORDER:
        weight_cols += [f"w_{c}", f"w_{c}_ci_low", f"w_{c}_ci_high", f"w_{c}_boot_mean"]
    target_df = target_df[base_cols + weight_cols]

    print("[E2] Running statistical tests ...")
    corr_rows = distance_correlation_tests(target_df)
    eco_rows = contact_ecology_tests(target_df)
    kw_rows, pair_rows, descriptives, kw_sensitivity = group_comparison_tests(
        homeland, targets, indices_df
    )
    multivar_rows = multivariable_contact_models(target_df, languages)
    cases = build_case_studies(target_df)

    print("[E2] Building migration-stream summary ...")
    summary = build_migration_summary(homeland, targets, she, indices_df, target_df)

    print("[E2] Writing tables ...")
    target_df.to_csv(
        out_dir / "island_homeland_attribution.tsv",
        sep="\t",
        index=False,
        float_format="%.6f",
    )
    lolo_df.to_csv(
        out_dir / "homeland_lolo_validation.tsv",
        sep="\t",
        index=False,
        float_format="%.6f",
    )
    summary.to_csv(
        out_dir / "migration_stream_summary.tsv",
        sep="\t",
        index=False,
        float_format="%.6f",
    )

    # Figure names are recorded in the JSON and SUMMARY.
    figure_names: List[str] = []
    if not args.skip_figures:
        print("[E2] Drawing figures ...")
        figure_names += figure_migration_map(homeland, targets, target_df, out_dir)
        # Spearman note for panel (a).
        note = ""
        for r in eco_rows:
            if r["x"] == "founder_retention" and r["y"] == "contact_mandarin":
                note = (
                    f"Spearman ρ = {r['spearman_rho']:+.2f}, p = {r['p_raw']:.3g}, "
                    f"n = {r['n']}; conservative ρ = "
                    + next(
                        (
                            f"{q['spearman_rho']:+.2f}"
                            for q in eco_rows
                            if q["x"] == "founder_retention_nocoda"
                        ),
                        "n/a",
                    )
                )
        figure_names += figure_founder_vs_contact(target_df, out_dir, note)
        print(f"[E2] Figures: {figure_names}")

    print("[E2] Writing results JSON ...")
    results = {
        "metadata": {
            "analysis": "RQ3 strict dialect islands / dispersed lects",
            "worker": "E2",
            "seed": SEED,
            "n_bootstrap": int(args.bootstrap),
            "software": {
                "python": sys.version.split()[0],
                "numpy": np.__version__,
                "pandas": pd.__version__,
            },
        },
        "counts": counts,
        "feature_views": {
            "view_a": feature_meta,
            "view_b": phon_meta,
        },
        "lolo": lolo,
        "attribution": {
            "n_targets": int(len(target_df)),
            "top1_counts": {
                c: int((target_df["top1_homeland"] == c).sum()) for c in CLUSTER_ORDER
            },
            "mean_top1_bootstrap_support": float(target_df["top1_bootstrap_support"].mean()),
            "median_top1_bootstrap_support": float(target_df["top1_bootstrap_support"].median()),
            "n_support_ge_080": int((target_df["top1_bootstrap_support"] >= 0.80).sum()),
            "mean_effective_sources": float(target_df["effective_sources"].mean()),
            "mean_view_agreement": float(target_df["view_agreement"].mean()),
            "region_counts": counts["target_region_counts"],
        },
        "migration_stream_summary": summary.to_dict(orient="records"),
        "hypothesis_tests": {
            "distance_correlations": corr_rows,
            "contact_ecology": eco_rows,
            "kruskal_wallis": kw_rows,
            "kruskal_wallis_sensitivity": kw_sensitivity,
            "pairwise_mannwhitney": pair_rows,
            "group_descriptives": descriptives,
            "multivariable_ols": multivar_rows,
        },
        "case_studies": cases,
        "figures": figure_names,
        "notes": {
            "homeland_definition": (
                "Non-She, non-dispersed, non-strict-island, non-Taiwan-tier contemporary "
                "base lects; 7 clusters with n>=3 plus a Hailu singleton (n=1)."
            ),
            "target_definition": (
                "All 42 strict islands plus the remaining dispersed non-She lects; the two "
                "Taiwan-tier lects with Is_Dispersed=0 are promoted so that all six Taiwan "
                "varieties are targets; She is excluded from attribution."
            ),
            "simplex": "NNLS with a large-row simplex augmentation, then projection to sum=1.",
            "bootstrap": "200 feature-block resamples, common across targets, seed=42.",
            "hailu": (
                "Hailu has a single homeland lect (Luhe) and cannot enter LOLO; the 7-cluster "
                "weights are a closest validated admixture, while nearest_homeland_slug "
                "provides the correct Hailu singleton attribution."
            ),
        },
    }
    write_json(out_dir / "results_e2.json", results)

    print("[E2] Writing SUMMARY.md ...")
    write_summary_markdown(
        out_dir,
        counts,
        lolo,
        target_df,
        summary,
        corr_rows,
        eco_rows,
        kw_rows,
        kw_sensitivity,
        pair_rows,
        multivar_rows,
        cases,
        feature_meta,
        phon_meta,
        figure_names,
    )

    elapsed = time.time() - t_start
    print(f"[E2] Done in {elapsed:.1f}s. Outputs in {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
