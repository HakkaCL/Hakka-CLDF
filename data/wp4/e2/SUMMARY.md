# RQ3 — Strict Dialect Islands and Dispersed Hakka Lects

**Migration phylogeography, homeland attribution, and founder effect vs. areal contact drift**

Worker E2, WP4 Scientific Experiments (Hakka-CLDF). Seed = 42.

## 1. Data and clean cohort separation

The CLDF contains 231 language records. After excluding 4 historical lects, 0 *tongyong* duplicate points, and the two Meixian diachronic points, the contemporary base universe is **225** lects. Sixteen She lects are held out for comparison only (E1 analyses She in depth). The migration universe contains **82** non-She targets: **42** strict dialect islands plus **40** additional dispersed / overseas / Taiwan lects. The reference homeland pool is **127** non-dispersed, non-island, non-She heartland lects.

Two Taiwan-tier lects (臺灣饒平腔, 臺灣詔安腔) carry `Is_Dispersed = 0` in the CLDF but are unambiguously Taiwan diaspora varieties. They are promoted to the target universe transparently; all six Taiwan varieties are therefore targets. Two Guangdong East enclaves (博羅郭前, 深圳橫崗) are retained as a separate `Guangdong_East_Enclave` category rather than being forced into a long-distance stream; `Other` is empty.

| Reference cluster | n | Share |
|---|---:|---:|
| Meihui (Meixian–Huizhou) | 17 | 13.4% |
| Longhua (Heyuan–Longchuan) | 18 | 14.2% |
| Tingzhou (West Fujian) | 41 | 32.3% |
| Yuxin (South Jiangxi) | 21 | 16.5% |
| Ninglong (NE Jiangxi) | 14 | 11.0% |
| Yuebei (North Guangdong) | 12 | 9.4% |
| Tonggui (Hunan–Jiangxi border) | 3 | 2.4% |
| Hailu (Lufeng; reference singleton) | 1 | 0.8% |
| **Total homeland** | **127** | 100% |

| Migration region | n | Strict islands |
|---|---:|---:|
| Sichuan–Chongqing | 7 | 7 |
| Guangxi | 30 | 29 |
| Taiwan | 6 | 0 |
| Southeast Asia | 3 | 2 |
| Hainan | 2 | 2 |
| Guangdong West / Pearl River | 8 | 0 |
| Hunan–Jiangxi–Zhejiang–Shaanxi | 24 | 2 |
| Guangdong East enclave | 2 | 0 |
| **Total targets** | **82** | **42** |

## 2. Two complementary feature views

**View A (cladistic 96-feature distribution).** The 96 non-composite MC features (20 tone, 36 initial, 24 final, 16 coda) yield a 719-column one-hot matrix and a matching continuous reflex-proportion matrix. The continuous view assigns `Dominant_Ratio` to the dominant canonical code and maps `Secondary_Ratio` to its most likely canonical code using an unsupervised reflex→code map learned from the table; unmapped secondary mass and the remaining residual are pooled in a non-dominant slot. Secondary-mass mapping coverage is 68.7%. Each feature block is scaled to equal weight; the two views are concatenated and scaled by 1/√(2·96).

**View B (CLTS-broad phonetic profile).** Clean primary readings were extracted from `forms.csv` after excluding simplified-only aliases, □, multisyllabic entries, dirty rows, unattested characters, loan characters, and uncertain readings. Pairwise normalized edit distance uses CLTS broad-segment features (manner, place, voicing, aspiration for consonants; height, backness, rounding, nasalization for vowels). The median character overlap is 1,522 characters per pair; median distance is 0.232.

## 3. Mandatory LOLO validation on the homeland pool

Leave-one-lect-out cross-validation was run on the 126 homeland lects in the seven clusters (the Hailu singleton cannot be held out). The table reports top-1 and top-2 accuracy, macro-F1, and a Wilson 95% interval for top-1 accuracy.

| Method | Top-1 | Top-2 | Macro-F1 | 95% CI (top-1) |
|---|---:|---:|---:|---:|
| NNLS convex admixture | 0.794 | 0.921 | 0.649 | [0.715, 0.855] |
| Nearest centroid (cladistic) | 0.714 | 0.865 | 0.586 | [0.630, 0.786] |
| 5-NN (cladistic) | 0.714 | 0.929 | 0.556 | [0.630, 0.786] |
| 5-NN (CLTS phonetic) | 0.667 | 0.921 | 0.526 | [0.581, 0.743] |
| L2 multinomial logit | 0.651 | 0.825 | 0.447 | [0.564, 0.728] |
| L2 logit, 30 PCA components | 0.810 | 0.905 | 0.661 | [0.732, 0.869] |

The primary NNLS admixture model reaches **79.4%** top-1 and **92.1%** top-2 accuracy (macro-F1 = 0.649), passing the pre-registered 0.70 gate. The PCA-logit variant is slightly higher (**81.0%**), but NNLS remains the primary model because it yields the required non-negative convex admixture weights. Per-subgroup precision/recall/F1 and the full confusion matrices are in `homeland_lolo_validation.tsv` and `results_e2.json`.

## 4. Homeland attribution of the 82 targets

Every target receives a seven-cluster convex admixture weight vector (simplex, sum = 1), a 200-resample feature-bootstrap 95% CI, top-1 stability, and the nearest individual homeland sister. Top-1 counts: meihui = 14, longhua = 26, tingzhou = 6, yuxin = 5, ninglong = 10, yuebei = 21, tonggui = 0.

Mean top-1 bootstrap support is 0.711; 34 of 82 targets exceed 0.80. Mean effective number of sources is 2.95. The cladistic top-1 cluster and the CLTS phonetic nearest-sister cluster agree for 53.7% of targets, a useful robustness check on individual assignments.

| Target | Region | Top-1 (w) | Top-2 (w) | Support | Nearest sister (d) | Displacement (km) |
|---|---|---|---|---:|---|---:|
| Taiwan Sixian | Taiwan | meihui (0.91) | longhua (0.05) | 1.00 | mcp_151 (0.24) | 583 |
| Taiwan Hailu | Taiwan | longhua (0.88) | meihui (0.05) | 1.00 | mcp_082 (0.19) | 606 |
| Chengdu Longtan | Sichuan–Chongqing | yuxin (0.46) | tonggui (0.18) | 0.85 | mcp_142 (0.57) | 1207 |
| Chengdu Heping | Sichuan–Chongqing | ninglong (0.31) | longhua (0.29) | 0.34 | mcp_156 (0.56) | 1240 |
| Luchuan Xinmin | Guangxi | longhua (0.39) | meihui (0.35) | 0.58 | huiyang (0.45) | 524 |
| Binyang Shankouluo | Guangxi | yuebei (0.51) | meihui (0.26) | 0.76 | mcp_137 (0.43) | 563 |
| Kota Kinabalu | Southeast Asia | longhua (0.57) | meihui (0.41) | 0.65 | mcp_129 (0.32) | 1998 |
| Kuching Hopo | Southeast Asia | longhua (0.77) | meihui (0.14) | 0.97 | mcp_081 (0.34) | 2538 |
| Danzhou Nanfeng | Hainan | meihui (0.69) | longhua (0.16) | 0.92 | mcp_093 (0.41) | 744 |
| Shangzhou Luowan | Hunan–Jiangxi–Zhejiang–Shaanxi | yuebei (0.36) | yuxin (0.25) | 0.67 | mcp_156 (0.61) | 1094 |

Note on Taiwan Hailu: the seven-cluster model assigns Longhua (0.88) because Hailu is a reference singleton outside the basis. The nearest Hailu reference is Luhe (phonetic d = 0.069, rank 5 of 127); the absolute nearest individual is Jiexi Huizhai (d = 0.060). The Longhua assignment is therefore a best available admixture, not a claim that Hailu is genealogically Longhua.

## 5. Founder retention vs. areal contact drift

The Founder Retention Index averages four a-priori diagnostic components: (i) voiced-obstruent aspiration in both level and oblique tones; (ii) 濁上歸陰平 in full- and secondarily-voiced rising tones; (iii) 曉/匣 合口 f/v; and (iv) -m/-n/-ŋ and -p/-t/-k coda retention. The contact indices are computed separately: Mandarin (loss of -m, stop loss/glottalization, 撮口呼 y, the 平送仄不送 leak, and 見/溪/羣 palatalization), Yue/Pinghua/Guangxi (ɬ from 心/精, œ/ø/ɐ, coda ultra-conservation × Yue-like tonal architecture), and Min (nasalized vowels, -ʔ replacement, b/d/g retention). All components are computed from `values.csv` and `forms.csv` only; none uses the attribution weights.

| Region | n | Founder | Mandarin | Yue/GX | Min | Displacement (km) |
|---|---:|---:|---:|---:|---:|---:|
| Sichuan–Chongqing | 7 | 0.381 | 0.650 | 0.038 | 0.349 | 1235 |
| Guangxi | 30 | 0.543 | 0.142 | 0.123 | 0.013 | 554 |
| Taiwan | 6 | 0.647 | 0.053 | 0.077 | 0.000 | 573 |
| Southeast Asia | 3 | 0.629 | 0.060 | 0.027 | 0.000 | 2538 |
| Hainan | 2 | 0.641 | 0.100 | 0.116 | 0.003 | 749 |
| Guangdong West / Pearl River | 8 | 0.644 | 0.045 | 0.074 | 0.001 | 373 |
| Hunan–Jiangxi–Zhejiang–Shaanxi | 24 | 0.487 | 0.451 | 0.051 | 0.123 | 401 |
| Guangdong East enclave | 2 | 0.690 | 0.060 | 0.066 | 0.000 | 221 |
| Heartland baseline | 127 | 0.528 | 0.245 | 0.059 | 0.131 | — |
| She (comparison only) | 16 | 0.364 | 0.318 | 0.109 | 0.236 | — |
| All targets | 82 | 0.539 | 0.254 | 0.081 | 0.071 | 496 |

## 6. Hypothesis tests

### 6.1 Geographic distance and drift (Spearman ρ, Holm q)

| Scope | Index | n | ρ | 95% CI | p | q |
|---|---|---:|---:|---|---:|---:|
| overall | founder_retention | 82 | -0.093 | [-0.315, 0.152] | 0.4069 | 1 |
| region_centred | founder_retention | 82 | 0.146 | [-0.089, 0.359] | 0.1894 | 0.7575 |
| overall | contact_mandarin | 82 | -0.062 | [-0.321, 0.190] | 0.5819 | 1 |
| region_centred | contact_mandarin | 82 | -0.257 | [-0.478, -0.007] | 0.01992 | 0.1593 |
| overall | contact_yue_gx | 82 | 0.194 | [-0.044, 0.420] | 0.08082 | 0.4849 |
| region_centred | contact_yue_gx | 82 | 0.237 | [0.015, 0.445] | 0.03189 | 0.2232 |
| overall | contact_min | 82 | 0.174 | [-0.078, 0.411] | 0.1171 | 0.5854 |
| region_centred | contact_min | 82 | 0.098 | [-0.142, 0.311] | 0.3791 | 1 |

### 6.2 Kruskal–Wallis across migration streams (explicit scope disclosure)

**Primary scope (`targets_all8`, n = 82, df = 7):** all 82 migration targets across all 8 regional migration streams, with zero targets excluded and without pooling the 127 Heartland reference lects into the stream test.

| Index | n | df | H | p | q | ε² | 95% CI |
|---|---:|---:|---:|---:|---:|---:|---|
| founder_retention | 82 | 7 | 27.990 | 0.0002208 | 0.0004416 | 0.284 | [0.186, 0.489] |
| contact_mandarin | 82 | 7 | 58.470 | 3.047e-10 | 9.142e-10 | 0.696 | [0.636, 0.800] |
| contact_yue_gx | 82 | 7 | 22.096 | 0.002445 | 0.002445 | 0.204 | [0.077, 0.455] |

**Sensitivity & Heartland-baseline scopes (transparent comparison):**

| Scope | n | df | Index | H | p | q | ε² |
|---|---:|---:|---|---:|---:|---:|---:|
| `targets_ge3` | 78 | 5 | founder_retention | 24.631 | 0.0001642 | 0.0003283 | 0.273 |
| `targets_ge3` | 78 | 5 | contact_mandarin | 56.199 | 7.394e-11 | 2.218e-10 | 0.711 |
| `targets_ge3` | 78 | 5 | contact_yue_gx | 20.182 | 0.001155 | 0.001155 | 0.211 |
| `targets_4major` | 46 | 3 | founder_retention | 18.545 | 0.0003395 | 0.000679 | 0.370 |
| `targets_4major` | 46 | 3 | contact_mandarin | 22.045 | 6.384e-05 | 0.0001915 | 0.453 |
| `targets_4major` | 46 | 3 | contact_yue_gx | 14.000 | 0.002905 | 0.002905 | 0.262 |
| `all8_plus_heartland` | 209 | 8 | founder_retention | 22.897 | 0.003498 | 0.003498 | 0.074 |
| `all8_plus_heartland` | 209 | 8 | contact_mandarin | 65.062 | 4.691e-11 | 1.407e-10 | 0.285 |
| `all8_plus_heartland` | 209 | 8 | contact_yue_gx | 27.068 | 0.0006882 | 0.001376 | 0.095 |
| `major4_plus_heartland` | 173 | 4 | founder_retention | 12.159 | 0.01621 | 0.01621 | 0.049 |
| `major4_plus_heartland` | 173 | 4 | contact_mandarin | 28.876 | 8.285e-06 | 2.486e-05 | 0.148 |
| `major4_plus_heartland` | 173 | 4 | contact_yue_gx | 23.443 | 0.0001033 | 0.0002066 | 0.116 |

Pairwise Mann–Whitney U tests across the 8 target streams (28 pairs × 3 indices) with Holm correction are reported in full in `results_e2.json`; the largest effects are summarised here.

| Index | Contrast | Δ median | Rank-biserial | p | q (all) |
|---|---|---:|---:|---:|---:|
| founder_retention | Sichuan_Chongqing vs Taiwan | -0.247 | -1.000 | 0.001166 | 0.08741 |
| founder_retention | Sichuan_Chongqing vs Southeast_Asia | -0.197 | -1.000 | 0.01667 | 1 |
| founder_retention | Sichuan_Chongqing vs Hainan | -0.224 | -1.000 | 0.05556 | 1 |
| founder_retention | Sichuan_Chongqing vs Guangdong_East_Enclave | -0.273 | -1.000 | 0.05556 | 1 |
| contact_mandarin | Sichuan_Chongqing vs Taiwan | +0.623 | +1.000 | 0.001166 | 0.08741 |
| contact_mandarin | Sichuan_Chongqing vs Southeast_Asia | +0.601 | +1.000 | 0.01667 | 1 |
| contact_mandarin | Sichuan_Chongqing vs Hainan | +0.567 | +1.000 | 0.05556 | 1 |
| contact_mandarin | Sichuan_Chongqing vs Guangdong_West_Pearl | +0.614 | +1.000 | 0.0003108 | 0.02424 |

### 6.2b Joint multivariable OLS models (n = 82 targets, HC3 robust SEs)

Each model jointly includes great-circle displacement (per 1,000 km), destination migration stream (`migration_region`), inferred homeland cluster (`top1_homeland`), strict-island indicator, and log clean lexicon size (note: `tier=='taiwan'` is identical to `migration_region=='Taiwan'` among the 82 targets and is omitted to preserve full rank). Nested partial F-tests compare the incremental R² of destination stream vs. displacement holding all other covariates fixed.

| Outcome | R²(dist) | R²(region) | R²(full) | ΔR²(region|others) | F_reg | q_reg | ΔR²(dist|others) | p_dist |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| contact_mandarin | 0.000 | 0.787 | 0.846 | +0.232 | 14.25 | 2.02e-10 | +0.003 | 0.285 |
| contact_mandarin_nostop | 0.001 | 0.750 | 0.857 | +0.263 | 17.37 | 4.81e-12 | +0.000 | 0.906 |
| founder_retention | 0.001 | 0.339 | 0.566 | +0.114 | 2.48 | 0.101 | +0.004 | 0.448 |
| founder_retention_nocoda | 0.009 | 0.234 | 0.475 | +0.075 | 1.35 | 0.642 | +0.003 | 0.564 |
| contact_yue_gx | 0.003 | 0.242 | 0.370 | +0.043 | 0.64 | 0.72 | +0.010 | 0.317 |
| contact_yue_gx_nocoda | 0.000 | 0.305 | 0.401 | +0.090 | 1.42 | 0.642 | +0.011 | 0.268 |

### 6.3 Contact ecology: founder retention vs. areal drift

The headline composites share diagnostic features by construction (coda retention vs. stop loss; voiced aspiration vs. oblique de-aspiration). The conservative row removes the shared component from each side and is therefore the key circularity check.

| Contrast | n | ρ | 95% CI | p | q |
|---|---:|---:|---|---:|---:|
| headline: founder vs Mandarin | 82 | -0.738 | [-0.838, -0.607] | 2.45e-15 | 1.715e-14 |
| conservative: founder without coda vs Mandarin without stop-loss | 82 | -0.474 | [-0.661, -0.259] | 6.735e-06 | 2.694e-05 |
| strict: founder without coda/voicing vs Mandarin without stop-loss/de-aspiration | 82 | -0.211 | [-0.444, 0.032] | 0.05662 | 0.1132 |
| headline: founder vs Yue/GX | 82 | 0.364 | [0.160, 0.551] | 0.0007724 | 0.002317 |
| conservative: founder without coda vs Yue without coda | 82 | 0.067 | [-0.141, 0.253] | 0.5518 | 0.5518 |
| headline: founder vs Min | 82 | -0.500 | [-0.642, -0.318] | 1.716e-06 | 8.578e-06 |
| headline: founder vs composite drift | 82 | -0.684 | [-0.788, -0.531] | 1.442e-12 | 8.652e-12 |

## 7. Historical ground-truth checks

Status: ✓ supported (top-1 in the expected source set), ◐ partial (expected set in the top-2 or ≥0.20 expected weight), ✗ not supported, ○ reference-only.

| Case | Expected | Observed (top-1/top-2, expected weight, support) | Status |
|---|---|---|---:|
| Taiwan Sixian -> Meihui | meihui | tw-sixian:meihui/longhua (w_exp=0.91, sup=1.00, near=mcp_151); tw-nansixian:meihui/longhua (w_exp=0.88, sup=1.00, near=mcp_093) | ✓ |
| Taiwan Hailu -> Luhe (Hailu reference) | Hailu reference | tw-hailu:longhua/meihui (w_exp=0.00, sup=1.00, near=mcp_082) | ○ |
| Sichuan Chengdu Longtan/Heping -> Meihui or Longhua + Mandarin drift | meihui, longhua | mcp_080:yuxin/tonggui (w_exp=0.00, sup=0.85, near=mcp_142); mcp_077:ninglong/longhua (w_exp=0.29, sup=0.34, near=mcp_156) | ◐ |
| Sichuan Yilong -> Yuebei component | yuebei | mcp_026:ninglong/tonggui (w_exp=0.25, sup=0.30, near=mcp_156) | ◐ |
| Sichuan Xichang -> Longhua/Meihui component | longhua, meihui | mcp_157:ninglong/yuebei (w_exp=0.18, sup=0.38, near=mcp_156) | ✗ |
| Guangxi Xinmin/Majie -> Meihui/Longhua/Yuebei + Yue/Pinghua drift | meihui, longhua, yuebei | mcp_193:longhua/meihui (w_exp=0.91, sup=0.58, near=huiyang); mcp_166:yuebei/meihui (w_exp=0.85, sup=0.76, near=mcp_137); mcp_028:meihui/longhua (w_exp=0.82, sup=0.85, near=huiyang) | ✓ |
| Sabah/Kuching -> Huiyang/Hopo/Meihui or Longhua | meihui, longhua | mcp_018:longhua/meihui (w_exp=0.98, sup=0.65, near=mcp_129); mcp_039:longhua/meihui (w_exp=0.91, sup=0.97, near=mcp_081) | ✓ |
| Hainan Danzhou/Qiongzhong -> Meihui or Longhua | meihui, longhua | mcp_027:meihui/longhua (w_exp=0.84, sup=0.92, near=mcp_093); mcp_120:longhua/meihui (w_exp=0.99, sup=0.47, near=mcp_181) | ✓ |
| Shaanxi Shangzhou/Xunyang -> northern route (Yuebei/Ninglong/Meihui/Longhua) | yuebei, ninglong, meihui, longhua | mcp_040:yuebei/yuxin (w_exp=0.67, sup=0.67, near=mcp_156); mcp_108:ninglong/yuxin (w_exp=0.61, sup=0.45, near=mcp_156) | ✓ |

Summary: **5 fully supported**, **2 partial**, **1 not supported**, **1 reference-only** case(s). The partially supported and unsupported cases are themselves informative: they show where founder signal survives versus where contact convergence dominates.

## 8. Interpretation

The results support a **founder-effect-with-contact-ecology** account, not a simple distance-decay account. Taiwan Sixian and South Sixian reconstruct strongly to the Meihui heartland (0.91/0.88), Taiwan Hailu is a reference-only singleton (Luhe is ranked fifth in the phonetic profile, within 0.01 of the nearest individual, while the seven-cluster model assigns Longhua), and Sabah/Kuching, Hainan, and Guangdong West retain clear Huiyang/Hopo/Meihui/Longhua affiliations. Guangxi Xinmin/Majie lects combine Meihui/Longhua (or northern-route Yuebei) components with a measurable Yue/Pinghua contact profile. Sichuan is the critical negative case: Chengdu Heping retains a Longhua component (0.29), Yilong shows the expected Yuebei component (0.25), but Chengdu Longtan is contact-converged toward a Jiangxi/Fujian profile (Meihui + Longhua = 0.005). Xichang's Longhua/Meihui component is only 0.18, so it is not supported either. The Sichuan results thus falsify a uniform 'Sichuan = Meihui/Wuhua' founder narrative while confirming that Southwestern Mandarin contact is the dominant drift force.

Geographic distance alone is a weak predictor: founder retention vs. displacement gives ρ = -0.093 (q = 1), and Mandarin contact vs. displacement gives ρ = -0.062 (q = 1). What matters is the contact ecology of the destination. Across targets, founder retention is strongly negatively associated with Mandarin contact (ρ = -0.738, q = 1.7e-14) and remains negative after removing the shared coda/stop-loss components (ρ = -0.474, p = 6.7e-06 for founder-without-coda vs. Mandarin-without-stop-loss). The strictest variant, which also removes the shared voiced-obstruent aspiration/de-aspiration family, attenuates to ρ = -0.211 (p = 0.057); the association is therefore partly definitional, and the regional contrast in §6.2 is the stronger evidence. The headline positive founder–Yue association (ρ = +0.364) is largely shared coda conservatism: after removing coda from both sides it drops to ρ = +0.067 (p = 0.55). Kruskal–Wallis tests confirm that founder retention, Mandarin contact, and Yue/Pinghua contact differ across migration streams (q = 0.00044, 9.1e-10, 0.0024). Long-distance Taiwan and Southeast Asian lects retain founder mass because they did not acquire a dominant Mandarin contact profile; Sichuan lects lost it because they did.

## 9. Limitations

- The 96 features are a curated structural summary, not the full lexicon; View B provides an independent phonetic-lexical check.
- `Secondary_Reflex` is a phonetic string rather than a canonical code; the unsupervised reflex→code map covers only part of the secondary mass, with the remainder pooled in a non-dominant slot.
- The Tonggui cluster has only three homeland lects; its LOLO recall is the weakest and its admixture weights should be read as a transitional Hunan–Jiangxi signal.
- The Hailu cluster has a single homeland lect and is therefore a reference singleton, not a seventh/eighth validated admixture component.
- The `contact_min` glottal component is shared with the Mandarin stop-loss diagnostic; in Sichuan it is elevated even though the Min-specific voiced-stop component is zero, so `contact_min` must be read through its component columns, not as direct evidence of Min contact.
- Contact indices are areal diagnostics, not direct measures of individual bilingualism or intensity of contact.

## 10. Outputs

- `run_e2_islands.py`
- `results_e2.json`
- `island_homeland_attribution.tsv`
- `homeland_lolo_validation.tsv`
- `migration_stream_summary.tsv`
- `test_e2.py`
- `SUMMARY.md`
