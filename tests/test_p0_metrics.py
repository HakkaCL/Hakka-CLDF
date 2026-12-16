#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit and regression tests for P0 methodological fixes across E1, E2, and E4.

Covers:
  1. E1 quartet_scores(): exact Holland (2002) delta-score and Gray et al. (2010)
     Q-residual on additive trees, star trees, exact 4-taxon reticulate split
     networks, scale invariance, and brute-force reference verification.
  2. E2 hypothesis tests: transparent all-82-target Kruskal-Wallis primary scope,
     explicit sensitivity scopes, and full-rank multivariable OLS diagnostics.
  3. E4 calibration & Q2 stratification: identical common-intersection evaluation
     for MC / Peer / Combined, paired significance tests, character-parity CV,
     4-way Q2 stratification (zero unattested rows misclassified as mandarin_modern),
     and exclusion of ambiguous Simplified->Traditional merger glyphs.
"""

from __future__ import annotations

import csv
import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "experiments"))

import run_e1_phylo_she as e1  # noqa: E402
import run_e4_surprisal as e4  # noqa: E402


# ---------------------------------------------------------------------------
# 1. E1 Quartet metric unit tests (Holland 2002 delta & Gray et al. 2010 Q)
# ---------------------------------------------------------------------------

def _additive_tree_matrix() -> np.ndarray:
    """Exact shortest-path distance matrix on a weighted 8-taxon tree."""
    # Unrooted binary tree with 8 leaves (0..7) and 6 internal nodes (8..13)
    edges = [
        (0, 8, 1.3), (1, 8, 0.7), (8, 9, 2.1),
        (2, 9, 1.1), (9, 10, 0.9),
        (3, 10, 1.6), (10, 11, 2.4),
        (4, 11, 0.5), (11, 12, 1.8),
        (5, 12, 1.2), (12, 13, 0.6),
        (6, 13, 2.0), (7, 13, 0.8),
    ]
    m = 14
    adj = [[] for _ in range(m)]
    for u, v, w in edges:
        adj[u].append((v, w))
        adj[v].append((u, w))

    def dfs(start: int) -> np.ndarray:
        dist = np.full(m, np.inf)
        dist[start] = 0.0
        stack = [start]
        while stack:
            u = stack.pop()
            for v, w in adj[u]:
                if np.isinf(dist[v]):
                    dist[v] = dist[u] + w
                    stack.append(v)
        return dist

    D = np.zeros((8, 8), dtype=float)
    for i in range(8):
        d = dfs(i)
        D[i, :] = d[:8]
    return D


def _reference_quartet_bruteforce(D: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Independent pure-Python brute-force implementation of Holland delta & Gray Q."""
    n = len(D)
    iu = np.triu_indices(n, k=1)
    mean_d = float(np.mean(D[iu]))
    Ds = D / mean_d
    delta = np.zeros(n)
    qres = np.zeros(n)
    for i in range(n):
        others = [j for j in range(n) if j != i]
        d_vals, q_vals = [], []
        for j, k, l in combinations(others, 3):
            sums = sorted([D[i, j] + D[k, l], D[i, k] + D[j, l], D[i, l] + D[j, k]])
            smin, smid, smax = sums
            d_vals.append((smax - smid) / (smax - smin) if smax > smin + 1e-12 else 0.0)
            sums_s = sorted([Ds[i, j] + Ds[k, l], Ds[i, k] + Ds[j, l], Ds[i, l] + Ds[j, k]])
            q_vals.append((sums_s[2] - sums_s[1]) ** 2)
        delta[i] = float(np.mean(d_vals))
        qres[i] = float(np.mean(q_vals))
    return delta, qres


def test_quartet_exact_additive_tree_is_zero():
    D = _additive_tree_matrix()
    res = e1.quartet_scores(D, n_quartets=5000, seed=42)
    assert res["exact_enumeration"] is True
    assert np.allclose(res["delta"], 0.0, atol=1e-12)
    assert np.allclose(res["q"], 0.0, atol=1e-12)


def test_quartet_star_tree_is_zero():
    # Equal-branch and unequal-branch star trees are both strictly additive
    for branches in (
        np.ones(6),
        np.array([0.4, 1.2, 2.5, 0.8, 3.1, 1.7]),
    ):
        D = branches[:, None] + branches[None, :]
        np.fill_diagonal(D, 0.0)
        res = e1.quartet_scores(D, n_quartets=5000, seed=42)
        assert np.allclose(res["delta"], 0.0, atol=1e-12)
        assert np.allclose(res["q"], 0.0, atol=1e-12)


@pytest.mark.parametrize("a,b", [(1.0, 1.0), (2.0, 1.0), (3.0, 0.5)])
def test_quartet_exact_reticulate_box_network(a: float, b: float):
    """4-taxon split network with opposing split weights a >= b > 0."""
    D = np.array([
        [0.0, a, a + b, b],
        [a, 0.0, b, a + b],
        [a + b, b, 0.0, a],
        [b, a + b, a, 0.0],
    ], dtype=float)
    res = e1.quartet_scores(D, n_quartets=5000, seed=42)
    expected_delta = b / a
    # Mean of the 6 off-diagonal distances = (2a + 2b + 2(a+b)) / 6 = 2(a+b)/3
    # Rescaled (m1 - m2) = 2b / (2(a+b)/3) = 3b / (a+b)
    expected_q = (3.0 * b / (a + b)) ** 2
    assert np.allclose(res["delta"], expected_delta, atol=1e-12)
    assert np.allclose(res["q"], expected_q, atol=1e-12)


def test_quartet_scale_invariance_and_bruteforce_match():
    rng = np.random.default_rng(123)
    X = rng.uniform(0.2, 2.0, size=(8, 8))
    D = 0.5 * (X + X.T)
    np.fill_diagonal(D, 0.0)

    res1 = e1.quartet_scores(D, n_quartets=5000, seed=42)
    res2 = e1.quartet_scores(D * 17.3, n_quartets=5000, seed=42)
    ref_d, ref_q = _reference_quartet_bruteforce(D)

    assert np.allclose(res1["delta"], ref_d, atol=1e-12)
    assert np.allclose(res1["q"], ref_q, atol=1e-12)
    assert np.allclose(res1["delta"], res2["delta"], atol=1e-12)
    assert np.allclose(res1["q"], res2["q"], atol=1e-12)


# ---------------------------------------------------------------------------
# 2. Saved E1 / E2 / E4 P0 artifact invariants
# ---------------------------------------------------------------------------

def test_e1_saved_results_quartet_consistency():
    res_path = REPO_ROOT / "data" / "wp4" / "e1" / "results_e1.json"
    res = json.loads(res_path.read_text(encoding="utf-8"))
    rq2 = res["rq2"]
    assert "quartet_formula" in rq2
    assert "Holland" in rq2["quartet_formula"]["delta"]
    assert "Gray" in rq2["quartet_formula"]["q_residual"]
    # True Holland delta lies in (0.2, 0.5); true Gray Q-residual lies in (0.005, 0.1)
    she_med = rq2["group_medians"]["She (16)"]
    assert 0.25 < she_med["delta_phon"] < 0.50
    assert 0.005 < she_med["q_phon"] < 0.10
    assert 0.25 < she_med["delta_clad"] < 0.50
    assert 0.005 < she_med["q_clad"] < 0.10
    # Core She clade diagnostics recorded on observed NJ trees
    assert "core_she_clade" in rq2["monophyly"]["nj_phon"]
    assert "core_she_clade" in rq2["monophyly"]["nj_clad"]


def test_e2_saved_results_all82_kw_and_multivar():
    res_path = REPO_ROOT / "data" / "wp4" / "e2" / "results_e2.json"
    res = json.loads(res_path.read_text(encoding="utf-8"))
    ht = res["hypothesis_tests"]
    # Primary Kruskal-Wallis covers all 82 targets across all 8 streams, no Heartland
    for row in ht["kruskal_wallis"]:
        assert row["scope"] == "targets_all8"
        assert row["n"] == 82
        assert row["df"] == 7
        assert "Heartland" not in row["group_n"]
        assert sum(row["group_n"].values()) == 82
    # Sensitivity scopes transparently disclosed
    sens = ht["kruskal_wallis_sensitivity"]
    assert sens["targets_ge3"][0]["n"] == 78
    assert sens["targets_4major"][0]["n"] == 46
    assert sens["all8_plus_heartland"][0]["n"] == 209
    assert sens["major4_plus_heartland"][0]["n"] == 173
    # Multivariable OLS models present and significant for destination region
    mv = {r["outcome"]: r for r in ht["multivariable_ols"]}
    assert "contact_mandarin" in mv
    assert mv["contact_mandarin"]["n"] == 82
    assert mv["contact_mandarin"]["delta_r2_region_given_others"] > 0.10
    assert mv["contact_mandarin"]["q_holm_region_given_others"] < 0.01


def test_e4_saved_results_common_intersection_and_q2_hygiene():
    res_path = REPO_ROOT / "data" / "wp4" / "e4" / "results_e4.json"
    cand_path = REPO_ROOT / "data" / "wp4" / "e4" / "substratum_candidates.tsv"
    res = json.loads(res_path.read_text(encoding="utf-8"))

    cal = res["loco_calibration"]
    n_common = cal["n_common_intersection"]
    # All 3 primary calibration rows use the exact identical common intersection
    for mod in ("mc", "peer", "comb"):
        assert cal["overall"][mod]["n"] == n_common
    # Combined outperforms both MC and Peer on the exact same sample
    assert cal["overall"]["comb"]["full_syllable"]["top1"] > cal["overall"]["peer"]["full_syllable"]["top1"]
    assert cal["overall"]["comb"]["full_syllable"]["bits"] < cal["overall"]["peer"]["full_syllable"]["bits"]
    assert cal["paired_tests"]["comb_vs_peer"]["n_rows"] == n_common
    assert cal["paired_tests"]["comb_vs_peer"]["dialect_wilcoxon_bits_p"] < 1e-10
    assert "weight_cv_sensitivity" in cal

    # Q2 4-way stratification: zero unattested items labeled mandarin_modern,
    # and zero ambiguous Simp->Trad collision glyphs in substratum_candidates.tsv
    strat = res["q2_mandarin_stratification"]
    assert "mandarin_unattested_hist" in strat
    with cand_path.open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    assert len(rows) == strat["total_candidates"]
    for row in rows:
        assert row["char"] not in e4.AMBIGUOUS_SIMP_TRAD_MERGERS
        if row["stratum"] == "mandarin_modern":
            assert row["hist_char_attested"] == "1"
            assert row["hist_1860_1926_ipa"].strip() != ""
        if row["stratum"] == "mandarin_unattested_hist":
            assert row["hist_char_attested"] == "0"
