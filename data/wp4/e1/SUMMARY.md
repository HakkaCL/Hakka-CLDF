# WP4 / E1 — Quantitative Phylogenetics of 225 Hakka–She Lects
### RQ1: classification against the *Linguistic Atlas of China* (2012) · RQ2: the Hakka–She debate

*Deterministic pipeline* (`run_e1_phylo_she.py`, seed = 42, 10,000 Mantel permutations,
200 bootstrap replicates, 5,000 quartets per lect).
Every number below is reproduced in `results_e1.json`; matrices, NEXUS files and figures are in
this directory.

---

## 1. Scope, lect universe and data hygiene

The analysis retains **225 contemporary base lects**: the 229 base lects of the
CLDF release minus the four historical slices (`Is_Historical == 1`). The two Meixian diachronic
slices (`meixian-1995`, `meixian-2020`) are *additional* rows, not part of the 229, and are also
excluded; the 13 Tongyong comparison points are held out as an independent lexical benchmark. The 225 comprise **16 She (畲話)**,
**42 strict dialect islands (方言島)** and
**167 heartland Hakka**; the MCPDict-only sensitivity subset contains
**208** lects.

| Atlas 2012 subgroup | n |
|---|---:|
| Tingzhou | 50 |
| Meihui | 22 |
| Longhua | 18 |
| Yuxin | 23 |
| Ninglong | 14 |
| Tonggui | 18 |
| Yuebei | 12 |
| Yuexi | 8 |
| Hailu | 2 |
| She | 16 |
| Dialect Islands | 42 |

Forms were filtered exactly as required: simplified-script aliases (`Form_Script == '簡'`),
quarantined dirty rows (`Is_Dirty == 1`), multisyllable entries (`Is_Multisyllable == 1`),
empty `Segments`, the `□` bucket (`CHAR_U25A1` and any form containing `□`) were removed.
All 146 BIPA segment types resolve in CLTS 4.0.2
(`pyclts.CLTS(".cache/clts").bipa`), so the feature distance has **100 % symbol coverage**.

### Character coverage and pair overlap

| Threshold | Characters retained | Min pair overlap | Median pair overlap | Pairs < 250 |
|---|---:|---:|---:|---:|
| ≥ 150 lects | 1856 | 155 | 1269 | 26 |
| ≥ 180 lects | 1031 | 137 | 869 | 73 |
| ≥ 200 lects | 621 | 101 | 583 | 455 |

The primary matrix uses the **1856 characters attested in ≥ 150
lects** (the contract's ~1,922-char expectation; the 180- and 200-lect thresholds give
1031 and 621 characters versus the
contract's ~1,082 and ~684, the difference being entirely due to the stricter row filters above).
Pairwise overlaps are strongly correlated between adjacent thresholds (Spearman ρ =
0.908 for 150 vs 180; ρ =
0.795 for 180 vs 200) and moderately correlated between
the extremes (ρ = 0.520 for 150 vs 200), which is expected
because the 200-lect set retains only a third of the characters.

**`min_overlap ≥ 250` transparency note.** 25,174 of 25,200 lect
pairs (99.90 %) share ≥ 250 characters. **26 pairs
cannot reach 250 under any character threshold**, because a handful of highly clipped lects
(e.g. `mcp_069`, 378 characters; `mcp_177`, 437) have genuinely disjoint attestation inventories;
the minimum achievable overlap is 155. These pairs are retained (all 225 lects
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
innovation features** (`Domain ∈ {tone, initial, final, coda}`), explicitly excluding the nine
composite `ISO_*` bundle features to avoid circularity; the full 105-feature matrix is reported
as a comparison.

**Lexical distance.** Cognate-set Jaccard (and Dice) distance over all 1,347
Tongyong concepts for the 13 points, mapped onto the 225-lect matrix (9 exact
links, 4 documented nearest-geographic proxies within the intended Atlas subgroup).

**Evaluation.** Hierarchical clustering (Ward, UPGMA/average, complete; Ward is applied to the
dissimilarity matrix, as is standard in dialectometry, although the dissimilarity is not
strictly Euclidean) and neighbour joining
(Saitou–Nei, cut at the k−1 deepest branches) are compared with the Atlas labels through ARI,
NMI, silhouette (overall and per subgroup) and k-NN purity (k = 1, 3, 5). The headline Mantel and partial
Mantel tests use 10,000 permutations (auxiliary sensitivity tests use 2,000–5,000). Quartet δ and Q-residuals use
5,000 random quartets per lect. Branch support comes from
200 bootstrap replicates over the 96 MC features and over ten character blocks.

---

## 3. RQ1 — How well does quantitative structure recover the Atlas?

### 3.1 Clustering against the 11 official subgroups (all 225 lects)

| Distance | Method | ARI | NMI | Silhouette | kNN-1 | kNN-3 | kNN-5 |
|---|---|---|---|---|---|---|---|
| Phonetic (broad) | Ward | 0.182 | 0.477 | -0.071 | 0.791 | 0.680 | 0.702 |
| Phonetic (broad) | Average | -0.019 | 0.181 | -0.071 | 0.791 | 0.680 | 0.702 |
| Phonetic (broad) | Complete | 0.092 | 0.358 | -0.071 | 0.791 | 0.680 | 0.702 |
| Phonetic (broad) | NJ | 0.324 | 0.512 | -0.071 | 0.791 | 0.680 | 0.702 |
| Cladistic 96 | Ward | 0.234 | 0.506 | -0.042 | 0.764 | 0.716 | 0.702 |
| Cladistic 96 | Average | 0.106 | 0.373 | -0.042 | 0.764 | 0.716 | 0.702 |
| Cladistic 96 | Complete | 0.195 | 0.479 | -0.042 | 0.764 | 0.716 | 0.702 |
| Cladistic 96 | NJ | 0.205 | 0.437 | -0.042 | 0.764 | 0.716 | 0.702 |

Ward clustering of the phonetic matrix attains ARI =
0.182 (NMI =
0.477); the cladistic matrix gives
ARI = 0.234 (NMI =
0.506). Neighbour joining with the
phonetic matrix is the best single global partition (ARI =
0.324), while average linkage performs
poorly (ARI = -0.019). Local
neighbourhood structure is much stronger than global clustering: 1-NN purity reaches
0.791 for phonetics and
0.764 for cladistics. The heartland-only
analysis (42 islands removed) changes ARI only marginally (Ward/phonetic
0.191; Ward/cladistic
0.238).

### 3.2 Per-subgroup silhouette (Ward, D_phon_broad)

| Atlas subgroup | n | Mean silhouette (Ward, phonetic) |
|---|---|---|
| Tingzhou | 50 | -0.177 |
| Meihui | 22 | 0.004 |
| Longhua | 18 | -0.155 |
| Yuxin | 23 | 0.123 |
| Ninglong | 14 | 0.093 |
| Tonggui | 18 | -0.060 |
| Yuebei | 12 | -0.161 |
| Yuexi | 8 | 0.108 |
| Hailu | 2 | 0.349 |
| She | 16 | 0.022 |
| Dialect Islands | 42 | -0.179 |

Negative silhouette values for Tingzhou, Longhua and the Dialect Islands quantify the visual
impression of the MDS (Figure 1a): these official groups overlap in phonetic space, whereas
Hailu, Yuxin and Yuexi are comparatively cohesive (small n).

### 3.3 Isolation by distance and partial Mantel

| Test | Mantel r | p (one-sided) | 95% CI (jackknife) | Permutations |
|---|---|---|---|---|
| D phon broad vs D geo | -0.030 | 0.8695 | [-0.10, 0.04] | 10000 |
| D cladistic 96 vs D geo | 0.027 | 0.1894 | [-0.05, 0.10] | 10000 |
| D phon broad vs D cladistic 96 | 0.810 | 0.0005 | [0.77, 0.85] | 2000 |
| D tone contour vs D geo | 0.039 | 0.0470 | [-0.08, 0.16] | 2000 |
| D phon broad vs D geo centered | 0.165 | 0.0002 | [0.11, 0.22] | 5000 |
| D cladistic 96 vs D geo centered | 0.163 | 0.0002 | [0.11, 0.22] | 5000 |
| Partial: D phon broad vs D cladistic 96 given D geo | 0.812 | 0.0001 | [0.77, 0.85] | 10000 |
| Partial: D phon broad vs D cladistic 96 given D geo centered | 0.865 | 0.0002 | [0.85, 0.88] | 5000 |
| Partial: D cladistic 96 vs D phon broad given D geo | 0.812 | 0.0005 | [0.77, 0.85] | 2000 |

The **raw** phonetic Mantel against geography is essentially zero
(r = -0.030, p =
0.8695), and so is the cladistic one
(r = 0.027, p =
0.1894). This is **not** evidence against
geographic structure: the distance matrices carry large additive lect-specific offsets
(fieldworker notation, source density, local idiosyncrasy). Two-way Gower centering is not a
cosmetic step: **74% of the phonetic distance variance and 49% of the
cladistic variance is additive lect offset**. After removing exactly those additive row/column
effects (and nothing else), isolation by distance is moderate but highly significant: phonetic r =
0.165 (p =
0.0002) and cladistic r =
0.163 (p =
0.0002). The partial Mantel test on the raw
matrices gives r = 0.812
(p = 0.0001); on the
centered matrices it is r =
0.865
(p = 0.0002).
Either way, phonetic and cladistic structure share information beyond geography, so the signal
is not merely spatial autocorrelation. Jackknife CIs quantify taxon-sampling uncertainty and are
not derived from the permutation distribution; a CI can therefore include zero even when the
permutation p is below 0.05 (the tone-contour effect is the only such case here). The permutation
p is the primary inference.

### 3.4 MCPDict-208 clean sensitivity subset

On the 208 non-historical MCPDict lects (excluding the
`standard` Huiyang lect, the core duplicates and the Taiwan/Tongyong tiers), Ward/phonetic ARI =
0.258, NMI =
0.529; the raw
phonetic–geographic Mantel r =
-0.024 and the centered one r =
0.173 (p =
0.0005). Clustering agreement is
actually *higher* than in the full 225, confirming that the standard/core lects are not inflating
the Atlas agreement.

### 3.5 Borderland and continuum lects

| Lect | Name | Atlas subgroup | NN subgroup | NN distance | Own-subgroup fraction (10-NN) |
|---|---|---|---|---|---|
| mcp_038 | 博羅郭前 | Tingzhou | Dialect Islands | 0.039 | 0.00 |
| mcp_019 | 仁化聞韶 | Yuebei | Tonggui | 0.128 | 0.00 |
| tw-raoping | 臺灣饒平腔 | Tingzhou | Meihui | 0.015 | 0.10 |
| mcp_169 | 贛縣楊梅 | Yuxin | Ninglong | 0.108 | 0.10 |
| mcp_063 | 尋鄔 | Ninglong | Meihui | 0.081 | 0.10 |
| mcp_020 | 仁化長江 | Yuebei | Yuexi | 0.145 | 0.10 |
| mcp_075 | 德興大祀坪 | Tingzhou | Yuxin | 0.158 | 0.30 |
| mcp_064 | 山口洋客家話 | Meihui | Hailu | 0.029 | 0.30 |
| tw-dabu | 臺灣大埔腔 | Meihui | Hailu | 0.013 | 0.30 |
| mcp_153 | 虔南 | Ninglong | Yuebei | 0.066 | 0.30 |
| mcp_035 | 南雄鄧坊 | Yuebei | Ninglong | 0.079 | 0.30 |
| mcp_098 | 武平上四鄉 | Tingzhou | Yuxin | 0.086 | 0.40 |
| mcp_111 | 清流 | Tingzhou | Yuxin | 0.168 | 0.40 |
| mcp_062 | 寧都田頭 | Ninglong | Longhua | 0.101 | 0.40 |
| mcp_212 | 龍門路溪 | Meihui | Longhua | 0.047 | 0.50 |

47 of 225 lects have a nearest neighbour outside their official Atlas subgroup; the full
list is in `results_e1.json → misclassified.lects`. The lowest 10-NN own-subgroup fractions are
concentrated in the Tingzhou/Yuxin/Ninglong border zone and the Meihui/Yuebei transition
(lowest = 0.00 for
`mcp_038`, 博羅郭前). This is the expected
signature of a dialect continuum rather than discrete, tree-like units.

### 3.6 Bootstrap branch support (200 replicates)

| Official subgroup | Observed cohesion (n / containing clade) | Strict monophyly (NJ) | Majority-pure clade (NJ) | Majority-pure clade (UPGMA) | Majority-pure clade (blocks, NJ) |
|---|---|---|---|---|---|
| Tingzhou | 0.22 | 0.00 | 0.08 | 0.00 | 0.23 |
| Meihui | 0.21 | 0.00 | 0.00 | 0.00 | 0.03 |
| Longhua | 0.08 | 0.00 | 0.00 | 0.00 | 0.00 |
| Yuxin | 0.24 | 0.00 | 0.05 | 0.04 | 0.85 |
| Ninglong | 0.06 | 0.00 | 0.00 | 0.00 | 0.00 |
| Tonggui | 0.08 | 0.00 | 0.00 | 0.00 | 0.01 |
| Yuebei | 0.05 | 0.00 | 0.00 | 0.00 | 0.00 |
| Yuexi | 0.09 | 0.00 | 0.01 | 0.00 | 0.23 |
| She | 0.07 | 0.00 | 0.73 | 0.61 | 0.55 |
| Dialect Islands | 0.19 | 0.00 | 0.00 | 0.00 | 0.00 |

Strict monophyly (all 16 She or all members of a subgroup inside one edge-defined clade) is
almost never achieved: the Atlas groups are gradient-defined, not innovation-defined clades.
The more informative **cohesion** column is the fraction of replicates in which some clade
contains at least 80 % of the subgroup's members *and* that clade is majority-pure (≥ 50 % of its
tips belong to the subgroup); observed cohesion is n_subgroup divided by the size of the smallest
observed clade containing the whole subgroup (1.00 = perfect clade).
The table below then tracks the best-supported major clades of the observed NJ tree (clades of
5–120 tips; a replicate counts as supporting a clade if it contains a clade with Jaccard ≥ 0.9):

| Clade size | Majority subgroup | Purity | Bootstrap support (NJ, MC features) |
|---|---|---|---|
| 96 | Tingzhou | 0.42 | 0.54 |
| 88 | Dialect Islands | 0.32 | 0.47 |
| 109 | Tingzhou | 0.37 | 0.47 |
| 87 | Dialect Islands | 0.32 | 0.46 |
| 111 | Dialect Islands | 0.28 | 0.32 |
| 105 | Dialect Islands | 0.27 | 0.28 |
| 45 | Longhua | 0.24 | 0.06 |
| 48 | Longhua | 0.23 | 0.04 |
| 50 | Longhua | 0.22 | 0.02 |
| 55 | Tingzhou | 0.44 | 0.00 |

She cohesion across replicates is measured as 16 / (size of the smallest proper edge-defined
clade containing all 16 She lects). Mean = 0.07, support for a
clade of ≤ 32 tips = 0.00 (MC features); mean =
0.08, support = 0.01
(character blocks, NJ). Values near 0.1 mean the She lects are scattered across a ~200-tip
assemblage in every replicate.

---

## 4. RQ2 — Hakka and She: reticulation, monophyly and diagnostic innovations

### 4.1 Quartet δ-scores and Q-residuals

Median values (per-lect means over 5,000 quartets):

| Group | δ phonetic (Holland) | Q phonetic (Gray) | δ cladistic (Holland) | Q cladistic (Gray) |
|---|---:|---:|---:|---:|
| She (16) | 0.3513 | 0.0154 | 0.3603 | 0.0341 |
| Heartland Hakka (167) | 0.3275 | 0.0165 | 0.3409 | 0.0286 |
| Strict islands (42) | 0.3398 | 0.0133 | 0.3377 | 0.0238 |

| Metric | Comparison | Median A | Median B | Cliff's δ | 95% CI | p | Holm q |
|---|---|---|---|---|---|---|---|
| delta_phon | She (16) vs Heartland Hakka (167) | 0.351 | 0.328 | 0.54 | [0.38, 0.68] | 0.0004 | 0.0030 |
| delta_phon | She (16) vs Strict Dialect Islands (42) | 0.351 | 0.340 | 0.39 | [0.13, 0.64] | 0.0222 | 0.1110 |
| delta_phon | Strict Dialect Islands (42) vs Heartland Hakka (167) | 0.340 | 0.328 | 0.22 | [0.06, 0.39] | 0.0267 | 0.1110 |
| q_phon | She (16) vs Heartland Hakka (167) | 0.0154 | 0.0165 | -0.07 | [-0.27, 0.12] | 0.6300 | 1.0000 |
| q_phon | She (16) vs Strict Dialect Islands (42) | 0.0154 | 0.0133 | 0.49 | [0.22, 0.72] | 0.0047 | 0.0282 |
| q_phon | Strict Dialect Islands (42) vs Heartland Hakka (167) | 0.0133 | 0.0165 | -0.39 | [-0.54, -0.21] | 0.0001 | 0.0009 |
| delta_clad | She (16) vs Heartland Hakka (167) | 0.360 | 0.341 | 0.59 | [0.41, 0.75] | <1e-4 | 0.0009 |
| delta_clad | She (16) vs Strict Dialect Islands (42) | 0.360 | 0.338 | 0.54 | [0.30, 0.75] | 0.0015 | 0.0105 |
| delta_clad | Strict Dialect Islands (42) vs Heartland Hakka (167) | 0.338 | 0.341 | -0.04 | [-0.25, 0.16] | 0.6550 | 1.0000 |
| q_clad | She (16) vs Heartland Hakka (167) | 0.0341 | 0.0286 | 0.64 | [0.43, 0.82] | <1e-4 | 0.0003 |
| q_clad | She (16) vs Strict Dialect Islands (42) | 0.0341 | 0.0238 | 0.71 | [0.49, 0.88] | <1e-4 | 0.0004 |
| q_clad | Strict Dialect Islands (42) vs Heartland Hakka (167) | 0.0238 | 0.0286 | -0.22 | [-0.43, 0.00] | 0.0293 | 0.1110 |

Using the standard Holland et al. (2002) δ-score `(m1 - m2) / (m1 - m3)` and Gray et al. (2010)
mean-1-rescaled Q-residual `(m1 - m2)^2` (where **higher** values on both metrics indicate greater
departure from a strict tree): She exhibits significantly **higher Holland δ** than heartland Hakka
on both phonetic distance (median 0.351 vs 0.328;
Cliff's δ = +0.54, Holm q = 0.0030)
and 96-feature cladistic distance (median 0.360 vs 0.341;
Cliff's δ = +0.59, Holm q = 0.0009).
Under the branch-length-robust Gray et al. (2010) Q-residual, She remains significantly **more
reticulate on the 96 Middle Chinese cladistic features** (median 0.0341 vs
0.0286; Cliff's δ = +0.64, Holm q
= 0.0003), whereas phonetic Q-residual does **not** differ
significantly from heartland Hakka (median 0.0154 vs 0.0165;
Cliff's δ = -0.07, Holm q = 1.0000).
This metric split reflects the exact scaling property noted by Gray et al. (2010): on surface
phonetic distances, She's elevated δ is partly amplified by narrower quartet distance spans, whereas
conflicting historical phonological innovations in the cladistic matrix produce robust reticulation
under both δ and Q-residual.

### 4.2 Monophyly and placement of the 16 She lects

| Tree | She monophyletic? | # non-She tips in smallest containing split | Examples |
|---|---|---|---|
| nj_phon | NO | 137 | changting, mcp_005, mcp_006, mcp_007, mcp_008 |
| nj_clad | NO | 169 | changting, mcp_038, mcp_056, mcp_069, mcp_070 |
| upgma_phon | NO | None |  |
| upgma_clad | NO | None |  |

| Distance | Nearest non-She subgroup | Mean within-She | Mean She→nearest |
|---|---|---|---|
| D_phon_broad | Meihui | 0.147 | 0.156 |
| D_cladistic_96 | Hailu | 0.349 | 0.427 |

The 16 She lects are **not** recovered as a single clade in any of the four trees (NJ or UPGMA, phonetic or cladistic). Strict monophyly is nevertheless too strong a criterion: a majority-pure clade
containing ≥ 80 % of the She lects appears in 74% of NJ replicates, 61%
of UPGMA replicates and 55% of character-block replicates. She is therefore a
**coherent but non-exclusive cluster**, not a random scatter and not a clean sister lineage.
The She lects are closest on average to **Meihui** phonetically and to
**Hailu** cladistically, but the within-She mean distance
(0.147) is close to the She→nearest distance
(0.156), i.e. She
is a shallow, internally heterogeneous group rather than a deep sister lineage.

Regionally, a three-cluster cut of the She-only phonetic tree yields: c1: 6 lects (Guangdong, Fujian); c2: 9 lects (Anhui, Jiangxi, Zhejiang); c3: 1 lect (Zhejiang). The
Guangdong Chaozhou/Fengshun lects (`mcp_116`, `mcp_163`) fall with the Fujian coastal lects,
while the Zhejiang/Anhui/Jiangxi lects form a second cluster and `mcp_107` (Taishun, Zhejiang)
is a singleton branch. This is the signature of **multiple, geographically independent She–Hakka contact
events**, not a single Hakka→She descent.

### 4.3 Feature-by-feature diagnostics

`she_vs_hakka_features.tsv` reports all 96 features with She vs heartland modal states,
Fisher/χ² p, Holm q and Cramér's V. 54 features differ at p < 0.05
and 34 survive Holm correction at q < 0.05.

| Feature | Domain | Diagnostic | She modal (prop.) | Heartland modal (prop.) | Cramér's V | p | Holm q | Reading |
|---|---|---|---|---|---|---|---|---|
| TONE_09 | tone | tone-class merger/split | 1 (0.81) | 0 (0.88) | 0.52 | <1e-4 | <1e-4 | She-distinctive / contact divergence |
| TONE_10 | tone | tone-class merger/split | 2 (0.81) | 0 (0.88) | 0.45 | <1e-4 | <1e-4 | She-distinctive / contact divergence |
| INIT_06 | initial | MC voiced-obstruent aspiration | 2 (0.62) | 0 (0.93) | 0.39 | <1e-4 | <1e-4 | quantitative divergence |
| INIT_32 | initial | labiodentalisation f/v | 3 (0.75) | 0 (0.63) | 0.34 | <1e-4 | <1e-4 | quantitative divergence |
| CODA_11 | coda | stop-coda loss | 1 (0.50) | 0 (0.49) | 0.32 | <1e-4 | <1e-4 | quantitative divergence |
| INIT_14 | initial | labiodentalisation f/v | 0 (0.50) | 0 (0.93) | 0.31 | <1e-4 | <1e-4 | shared retention |
| FIN_21 | final | rounded front vowel y | 2 (0.69) | 0 (0.56) | 0.28 | <1e-4 | <1e-4 | She-distinctive / contact divergence |
| INIT_13 | initial | MC voiced-obstruent aspiration | 2 (0.56) | 0 (0.90) | 0.28 | <1e-4 | <1e-4 | quantitative divergence |
| INIT_31 | initial | labiodentalisation f/v | 0 (0.38) | 0 (0.79) | 0.27 | <1e-4 | <1e-4 | shared retention |
| CODA_09 | coda | glottal coda -ʔ | 0 (0.88) | 3 (0.68) | 0.27 | <1e-4 | 0.0001 | She-distinctive / contact divergence |
| INIT_34 | initial | zero/v onset | 4 (0.87) | 2 (0.80) | 0.26 | <1e-4 | <1e-4 | quantitative divergence |
| INIT_15 | initial | labiodentalisation f/v | 1 (0.56) | 1 (0.95) | 0.25 | <1e-4 | <1e-4 | shared retention |

χ² p-values for sparse r×c tables are approximate; every 2×2 feature uses Fisher's exact test.
The `reading` labels (shared retention / She-distinctive / quantitative divergence) are heuristic
summaries of the modal-state comparison, not expert etymological judgments.

**Shared Hakka–She retentions/innovations** (same modal state in both):
INIT_08, INIT_05, INIT_07, INIT_03, TONE_17, TONE_19, TONE_20, INIT_01, INIT_12, TONE_18, INIT_09.
Of these, the MC voiced-obstruent aspiration features are INIT_08, INIT_05, INIT_07, INIT_03, INIT_01, INIT_12, INIT_09.
**She-distinctive / contact divergences**:
TONE_09, TONE_10, TONE_01, TONE_02, FIN_21, CODA_15, CODA_09, TONE_07.

The strongest single diagnostic is **TONE_09** (tone-class merger/split; Cramér's V =
0.52, Holm q < 1e-4). The aspiration of MC voiced obstruents
(INIT_08, INIT_05, INIT_07, INIT_03, INIT_01, INIT_12, INIT_09) is the clearest **shared** Hakka–She retention; the She-distinctive tail — glottal coda
`-ʔ`, nasalised rhymes, the rounded front vowel `y`, and additional tonal splits — aligns She with
the Min/Wu contact zone rather than with any single Hakka subgroup.

---

## 5. The 13 Tongyong points: lexical vs. phonological affinity

| 13-point test | Mantel r | p |
|---|---|---|
| lex vs phon | 0.167 | 0.0939 |
| lex vs clad | 0.253 | 0.0275 |
| lex vs geo | 0.498 | 0.0005 |
| phon vs clad | 0.716 | 0.0001 |
| phon vs geo | 0.033 | 0.3633 |
| clad vs geo | 0.252 | 0.0226 |
| partial: lex vs phon given geo | 0.174 | 0.1002 |
| partial: lex vs clad given geo | 0.152 | 0.1368 |

Lexical and phonological distances are positively but imperfectly correlated. The largest
discrepancies (standardised lexical minus phonological distance) are:

| Pair | Lexical | Phonetic | Cladistic | km | z discrepancy |
|---|---|---|---|---|---|
| Meixian–Shicheng | 0.523 | 0.070 | 0.260 | 227 | 1.85 |
| Meixian–Liancheng | 0.411 | 0.241 | 0.500 | 169 | -1.67 |
| Xingning–Liancheng | 0.435 | 0.249 | 0.417 | 203 | -1.64 |
| Qujiang-Maba–Liancheng | 0.438 | 0.247 | 0.458 | 337 | -1.57 |
| Huidong–Shicheng | 0.538 | 0.096 | 0.333 | 406 | 1.54 |
| Xingning–Wuping-Pingshe | 0.384 | 0.221 | 0.406 | 113 | -1.53 |
| Changting–Liancheng | 0.213 | 0.148 | 0.333 | 43 | -1.50 |
| Wuping–Liancheng | 0.377 | 0.210 | 0.347 | 95 | -1.39 |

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
| raw vs. BIPA-feature | 0.958 | 0.0001 |
| raw vs. broad-feature | 0.954 | 0.0001 |
| raw vs. neutralised raw | 0.999 | 0.0001 |
| BIPA vs. broad | 0.999 | 0.0001 |

Subgroup-clustering agreement (ARI/NMI against the 11 Atlas labels):

| Representation | ARI | NMI |
|---|---:|---:|
| Raw token Levenshtein | 0.244 | 0.510 |
| CLTS BIPA features | 0.197 | 0.490 |
| Broad features | 0.182 | 0.477 |
| Neutralised raw | 0.278 | 0.533 |

Neutralising the five named author-style artefacts (`x/h`, `ȵ/ɲ`, `ᴀ/a`, `ᴇ/e`, `p̚/p`) changes
2090 pairs by more than 0.01 (mean |Δ| = 0.0032,
max |Δ| = 0.0305). The token counts actually observed are
x = 4939 and ȵ = 5942;
`ᴀ`, `ᴇ` and `p̚` do not occur in this release, so those mappings are documented no-ops. The
largest changes are:

| # | Lect A | Lect B | D_raw | D_raw neutral | Δ |
|---|---|---|---|---|---|
| 1 | mcp_126 | mcp_147 | 0.450 | 0.419 | -0.0305 |
| 2 | mcp_116 | mcp_147 | 0.349 | 0.319 | -0.0301 |
| 3 | mcp_147 | mcp_182 | 0.455 | 0.426 | -0.0290 |
| 4 | mcp_087 | mcp_096 | 0.316 | 0.292 | -0.0237 |
| 5 | mcp_037 | mcp_147 | 0.481 | 0.458 | -0.0228 |
| 6 | mcp_073 | mcp_096 | 0.384 | 0.361 | -0.0228 |
| 7 | mcp_049 | mcp_096 | 0.254 | 0.232 | -0.0222 |
| 8 | mcp_106 | mcp_147 | 0.465 | 0.443 | -0.0221 |
| 9 | mcp_076 | mcp_147 | 0.478 | 0.456 | -0.0220 |
| 10 | mcp_147 | mcp_065 | 0.516 | 0.494 | -0.0216 |

Because raw and feature-based matrices correlate strongly
(r = 0.958) and the artefact-neutralised matrix is nearly
identical to the raw one (r = 0.999), the recovered
structure is **not** an artefact of author notation. The small residual difference is exactly the
`x/h` and `ȵ/ɲ` free variation that the broad transcription normalises. The raw baseline is
competitive with (indeed, on this dataset slightly better than) the feature-based matrix in Atlas
agreement (ARI 0.244 vs 0.197 / 0.182). This is an important negative
result: the feature representation buys interpretability and cross-linguistic portability, not a
higher ARI on this dataset.

Reading-selection sensitivity: min-reading and primary-only matrices correlate at
r = 0.998
(p = 0.0005); mean |Δ| =
0.0085. The 文白異讀 treatment does not drive the
results.

---

## 7. Cautious interpretation

1. **The Atlas is a good but not exact description of phonetic space.** ARI ≈
   0.18–0.32
   means that the 11 subgroups are substantially recoverable at the level of local neighbourhoods
   (1-NN ≈ 0.79) but not as global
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
run_e1_phylo_she.py            full pipeline (seed 42, 75s)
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
