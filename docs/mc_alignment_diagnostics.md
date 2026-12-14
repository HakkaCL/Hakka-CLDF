# W4 — 231-Lect 《廣韻》 EM Alignment & Innovation Diagnostics

- **Runtime**: 21.2s
- **Lect universe**: 231 (229 base + 2 Meixian diachronic slices)
- **Guangyun positions**: 3,884 小韻 / 3,801 distinct 音韻地位
- **Rows read**: 706,724; **base rows kept**: 667,959; **Meixian slice rows**: +5,740; **EM-aligned**: 646,845
- **Filtered**: dirty+empty=2, multisyllable=3, simplified form=14,865, non-Hanzi=23,895
- **Features**: 105 ({'tone': 20, 'initial': 36, 'final': 24, 'coda': 16, 'isogloss': 9}); groups {'tone': 20, 'initial': 36, 'final_and_coda': 40, 'isogloss': 9}
- **Missing `?` cells**: 121 / 24,255 (0.5%)
- **Catalog SHA256**: `1a3196e1d5d35a2be908f4e5fefed47286a91e84b5fababd5ff362de6c4898e3`
- **Matrix SHA256**: `ee186d71024546e2800a3ac7d11761116c675cdba61819e87f7276d2f35705fd`

## 1. Per-tier alignment coverage

| Tier | Lects | Input readings | Aligned | Coverage | Mean posterior | Strict 1:1 |
|---|---:|---:|---:|---:|---:|---:|
| core | 12 | 57,470 | 52,731 | 91.8% | 0.965 | 54.6% |
| standard | 1 | 12,528 | 11,666 | 93.1% | 0.970 | 64.2% |
| taiwan | 6 | 22,501 | 21,256 | 94.5% | 0.967 | 56.5% |
| mcpdict | 212 | 581,200 | 561,192 | 96.6% | 0.973 | 63.7% |

## 2. Per-lect coverage (lowest 12 / highest 12)

| 方言點 | Input | Aligned | Coverage | Mean posterior |
|---|---:|---:|---:|---:|
| `shenzhen-baoan` | 15,456 | 13,608 | 88.0% | 0.959 |
| `meixian-2020` | 2,823 | 2,535 | 89.8% | 0.958 |
| `xingning` | 6,873 | 6,249 | 90.9% | 0.965 |
| `meixian` | 4,142 | 3,773 | 91.1% | 0.960 |
| `mcp:1900梅惠` | 13,644 | 12,552 | 92.0% | 0.965 |
| `changting` | 4,655 | 4,302 | 92.4% | 0.961 |
| `mcp:1926綜合` | 10,711 | 9,900 | 92.4% | 0.966 |
| `mcp:上杭藍溪` | 4,252 | 3,948 | 92.9% | 0.965 |
| `hongkong-newterritories` | 9,809 | 9,128 | 93.1% | 0.969 |
| `huiyang` | 12,528 | 11,666 | 93.1% | 0.970 |
| `mcp:平遠` | 4,803 | 4,498 | 93.6% | 0.969 |
| `mcp:安遠天心` | 3,538 | 3,320 | 93.8% | 0.961 |
| `mcp:寧化石壁` | 2,841 | 2,796 | 98.4% | 0.972 |
| `mcp:宜章水浸窩` | 1,064 | 1,048 | 98.5% | 0.977 |
| `mcp:贛縣楊梅` | 1,477 | 1,455 | 98.5% | 0.964 |
| `mcp:武寧畲話` | 981 | 967 | 98.6% | 0.958 |
| `mcp:詔安霞葛` | 1,620 | 1,597 | 98.6% | 0.972 |
| `mcp:泰順司前` | 2,471 | 2,436 | 98.6% | 0.962 |
| `mcp:清流長校` | 1,718 | 1,695 | 98.7% | 0.982 |
| `mcp:清流江坊` | 2,436 | 2,404 | 98.7% | 0.984 |
| `mcp:龍巖大池` | 991 | 979 | 98.8% | 0.979 |
| `mcp:羅定泗綸` | 755 | 746 | 98.8% | 0.972 |
| `mcp:龍巖梅村` | 1,182 | 1,171 | 99.1% | 0.980 |
| `mcp:龍巖涂潭` | 1,214 | 1,203 | 99.1% | 0.982 |

## 3. Feature completeness heatmap

| Domain group | Features | Mean missing rate | Worst feature | Worst rate |
|---|---:|---:|---|---:|
| tone | 20 | 0.0% |  | 0.0% |
| initial | 36 | 1.3% | INIT_10 | 16.0% |
| final_and_coda | 40 | 0.1% | CODA_12 | 1.3% |
| isogloss | 9 | 0.0% |  | 0.0% |

<details><summary>Full per-feature missingness (105)</summary>

| Feature | Domain | Min sample | Missing lects | Missing rate | Mean dominant ratio | Mean entropy (bit) |
|---|---|---:|---:|---:|---:|---:|
| TONE_01 | tone | 3 | 0 | 0.0% | 0.948 | 0.364 |
| TONE_02 | tone | 3 | 0 | 0.0% | 0.911 | 0.529 |
| TONE_03 | tone | 3 | 0 | 0.0% | 0.926 | 0.500 |
| TONE_04 | tone | 3 | 0 | 0.0% | 0.890 | 0.654 |
| TONE_05 | tone | 3 | 0 | 0.0% | 0.881 | 0.683 |
| TONE_06 | tone | 3 | 0 | 0.0% | 0.867 | 0.690 |
| TONE_07 | tone | 3 | 0 | 0.0% | 0.579 | 1.531 |
| TONE_08 | tone | 3 | 0 | 0.0% | 0.639 | 1.273 |
| TONE_09 | tone | 3 | 0 | 0.0% | 0.861 | 0.726 |
| TONE_10 | tone | 3 | 0 | 0.0% | 0.841 | 0.799 |
| TONE_11 | tone | 3 | 0 | 0.0% | 0.825 | 0.893 |
| TONE_12 | tone | 3 | 0 | 0.0% | 0.814 | 0.943 |
| TONE_13 | tone | 3 | 0 | 0.0% | 0.875 | 0.642 |
| TONE_14 | tone | 3 | 0 | 0.0% | 0.859 | 0.665 |
| TONE_15 | tone | 3 | 0 | 0.0% | 0.782 | 0.974 |
| TONE_16 | tone | 3 | 0 | 0.0% | 0.701 | 1.200 |
| TONE_17 | tone | 5 | 0 | 0.0% | 1.000 | 2.448 |
| TONE_18 | tone | 3 | 0 | 0.0% | 0.829 | 1.173 |
| TONE_19 | tone | 5 | 0 | 0.0% | 0.843 | 1.065 |
| TONE_20 | tone | 5 | 0 | 0.0% | 0.777 | 1.363 |
| INIT_01 | initial | 5 | 1 | 0.4% | 0.919 | 0.370 |
| INIT_02 | initial | 5 | 0 | 0.0% | 0.746 | 0.817 |
| INIT_03 | initial | 5 | 0 | 0.0% | 0.948 | 0.205 |
| INIT_04 | initial | 5 | 0 | 0.0% | 0.811 | 0.693 |
| INIT_05 | initial | 5 | 3 | 1.3% | 0.900 | 0.864 |
| INIT_06 | initial | 5 | 0 | 0.0% | 0.734 | 1.382 |
| INIT_07 | initial | 5 | 2 | 0.9% | 0.931 | 0.817 |
| INIT_08 | initial | 5 | 2 | 0.9% | 0.779 | 1.350 |
| INIT_09 | initial | 3 | 7 | 3.0% | 0.756 | 1.023 |
| INIT_10 | initial | 3 | 37 | 16.0% | 0.540 | 1.527 |
| INIT_11 | initial | 3 | 0 | 0.0% | 0.939 | 0.682 |
| INIT_12 | initial | 3 | 1 | 0.4% | 0.912 | 0.737 |
| INIT_13 | initial | 3 | 0 | 0.0% | 0.762 | 1.064 |
| INIT_14 | initial | 3 | 0 | 0.0% | 0.781 | 0.849 |
| INIT_15 | initial | 3 | 0 | 0.0% | 0.813 | 0.743 |
| INIT_16 | initial | 3 | 0 | 0.0% | 0.802 | 0.785 |
| INIT_17 | initial | 3 | 0 | 0.0% | 0.616 | 1.057 |
| INIT_18 | initial | 5 | 3 | 1.3% | 0.968 | 0.178 |
| INIT_19 | initial | 3 | 0 | 0.0% | 0.792 | 1.150 |
| INIT_20 | initial | 5 | 0 | 0.0% | 0.926 | 0.333 |
| INIT_21 | initial | 5 | 1 | 0.4% | 0.723 | 1.140 |
| INIT_22 | initial | 3 | 0 | 0.0% | 0.680 | 1.309 |
| INIT_23 | initial | 3 | 2 | 0.9% | 0.929 | 1.744 |
| INIT_24 | initial | 5 | 0 | 0.0% | 0.854 | 1.638 |
| INIT_25 | initial | 5 | 0 | 0.0% | 0.930 | 1.819 |
| INIT_26 | initial | 5 | 0 | 0.0% | 0.859 | 2.012 |
| INIT_27 | initial | 5 | 0 | 0.0% | 0.796 | 2.097 |
| INIT_28 | initial | 5 | 0 | 0.0% | 0.886 | 0.758 |
| INIT_29 | initial | 5 | 0 | 0.0% | 0.793 | 1.171 |
| INIT_30 | initial | 3 | 0 | 0.0% | 0.905 | 1.028 |
| INIT_31 | initial | 3 | 0 | 0.0% | 0.637 | 1.551 |
| INIT_32 | initial | 3 | 0 | 0.0% | 0.558 | 1.776 |
| INIT_33 | initial | 3 | 0 | 0.0% | 0.590 | 1.373 |
| INIT_34 | initial | 3 | 37 | 16.0% | 0.733 | 0.884 |
| INIT_35 | initial | 3 | 1 | 0.4% | 0.719 | 0.901 |
| INIT_36 | initial | 3 | 12 | 5.2% | 0.777 | 0.931 |
| FIN_01 | final | 5 | 0 | 0.0% | 0.844 | 0.867 |
| FIN_02 | final | 5 | 0 | 0.0% | 0.554 | 1.663 |
| FIN_03 | final | 5 | 2 | 0.9% | 0.789 | 0.838 |
| FIN_04 | final | 5 | 0 | 0.0% | 0.782 | 1.058 |
| FIN_05 | final | 5 | 0 | 0.0% | 0.588 | 1.522 |
| FIN_06 | final | 5 | 0 | 0.0% | 0.645 | 1.439 |
| FIN_07 | final | 5 | 0 | 0.0% | 0.718 | 1.352 |
| FIN_08 | final | 5 | 1 | 0.4% | 0.892 | 0.466 |
| FIN_09 | final | 5 | 0 | 0.0% | 0.779 | 0.939 |
| FIN_10 | final | 5 | 0 | 0.0% | 0.869 | 0.908 |
| FIN_11 | final | 5 | 0 | 0.0% | 0.714 | 1.299 |
| FIN_12 | final | 5 | 0 | 0.0% | 0.577 | 2.160 |
| FIN_13 | final | 5 | 1 | 0.4% | 0.814 | 0.949 |
| FIN_14 | final | 5 | 0 | 0.0% | 0.753 | 1.150 |
| FIN_15 | final | 5 | 1 | 0.4% | 0.799 | 0.865 |
| FIN_16 | final | 3 | 2 | 0.9% | 0.717 | 0.946 |
| FIN_17 | final | 5 | 0 | 0.0% | 0.701 | 1.029 |
| FIN_18 | final | 5 | 0 | 0.0% | 0.891 | 0.653 |
| FIN_19 | final | 5 | 0 | 0.0% | 0.942 | 0.310 |
| FIN_20 | final | 3 | 0 | 0.0% | 0.759 | 1.097 |
| FIN_21 | final | 5 | 0 | 0.0% | 0.021 | 0.120 |
| FIN_22 | final | 5 | 0 | 0.0% | 0.339 | 0.912 |
| FIN_23 | final | 5 | 0 | 0.0% | 0.609 | 0.893 |
| FIN_24 | final | 5 | 1 | 0.4% | 0.787 | 0.999 |
| CODA_01 | coda | 5 | 0 | 0.0% | 0.837 | 0.618 |
| CODA_02 | coda | 5 | 0 | 0.0% | 0.890 | 0.432 |
| CODA_03 | coda | 5 | 0 | 0.0% | 0.778 | 0.766 |
| CODA_04 | coda | 3 | 0 | 0.0% | 0.864 | 0.606 |
| CODA_05 | coda | 3 | 0 | 0.0% | 0.911 | 0.436 |
| CODA_06 | coda | 5 | 0 | 0.0% | 0.804 | 0.703 |
| CODA_07 | coda | 5 | 0 | 0.0% | 0.499 | 1.031 |
| CODA_08 | coda | 5 | 0 | 0.0% | 0.425 | 1.559 |
| CODA_09 | coda | 5 | 0 | 0.0% | 0.265 | 1.031 |
| CODA_10 | coda | 5 | 0 | 0.0% | 0.033 | 0.121 |
| CODA_11 | coda | 5 | 0 | 0.0% | 0.492 | 1.031 |
| CODA_12 | coda | 5 | 3 | 1.3% | 0.953 | 0.189 |
| CODA_13 | coda | 5 | 1 | 0.4% | 0.733 | 0.667 |
| CODA_14 | coda | 5 | 0 | 0.0% | 0.944 | 1.031 |
| CODA_15 | coda | 5 | 0 | 0.0% | 0.913 | 1.031 |
| CODA_16 | coda | 5 | 0 | 0.0% | 0.301 | 1.942 |
| ISO_01 | isogloss | 1 | 0 | 0.0% | 0.646 | 0.615 |
| ISO_02 | isogloss | 1 | 0 | 0.0% | 0.411 | 0.564 |
| ISO_03 | isogloss | 1 | 0 | 0.0% | 0.232 | 0.512 |
| ISO_04 | isogloss | 1 | 0 | 0.0% | 0.340 | 0.795 |
| ISO_05 | isogloss | 1 | 0 | 0.0% | 0.635 | 0.753 |
| ISO_06 | isogloss | 1 | 0 | 0.0% | 1.000 | 0.000 |
| ISO_07 | isogloss | 1 | 0 | 0.0% | 0.594 | 0.452 |
| ISO_08 | isogloss | 1 | 0 | 0.0% | 0.723 | 0.632 |
| ISO_09 | isogloss | 1 | 0 | 0.0% | 0.680 | 0.817 |

</details>

## 4. Core-dialect validation against `Hakka-TshetUinh/synthesis/sound_laws.md`

| 方言點 | 全濁仄送氣 | 濁去 | 泥來 | 入聲尾 | 調類數 | 韻尾保守 | 客家束 | 汀州束 |
|---|---|---|---|---|---|---|---|---|
| `changting` | ASP (pʰ) | INDEP (6) | N (n) | ZERO (ZERO) | T5 (1/2/3/5/6) | HEAVILY_REDUCED (1/6) | STRONG | PARTIAL |
| `dabu-baihou` | ASP (pʰ) | TO_QU (5) | N (n) | K (K) | T6 (1/2/3/5/7/8) | CONSERVATIVE_6 (6/6) | FULL | NONE |
| `hongkong-newterritories` | ASP (pʰ) | TO_QU (5) | L (l) | K (K) | T6 (1/2/3/5/7/8) | CONSERVATIVE_6 (6/6) | STRONG | NONE |
| `huidong-daling` | ASP (pʰ) | TO_QU (5) | N (n) | K (K) | T6 (1/2/3/5/7/8) | CONSERVATIVE_6 (6/6) | FULL | NONE |
| `huiyang-1987` | ASP (pʰ) | TO_QU (5) | N (n) | K (K) | T6 (1/2/3/5/7/8) | CONSERVATIVE_6 (6/6) | FULL | NONE |
| `huiyang-danshui` | ASP (pʰ) | TO_QU (5) | L (l) | K (K) | T6 (1/2/3/5/7/8) | CONSERVATIVE_6 (6/6) | FULL | NONE |
| `meixian` | ASP (pʰ) | TO_QU (5) | N (n) | K (K) | T6 (1/2/3/5/7/8) | CONSERVATIVE_6 (6/6) | FULL | NONE |
| `shenzhen-baoan` | ASP (pʰ) | TO_SHANG (3) | L (l) | K (K) | T6 (1/2/3/5/7/8) | CONSERVATIVE_6 (6/6) | STRONG | WEAK |
| `wuhua` | ASP (pʰ) | TO_SHANG (3) | N (n) | K (K) | T6 (1/2/3/5/7/8) | CONSERVATIVE_6 (6/6) | FULL | WEAK |
| `xingning` | ASP (pʰ) | TO_QU (5) | N (n) | K (K) | T6 (1/2/3/5/7/8) | MODERATE_4 (4/6) | STRONG | NONE |
| `huiyang` | ASP (pʰ) | TO_QU (5) | N (n) | K (K) | T6 (1/2/3/5/7/8) | CONSERVATIVE_6 (6/6) | STRONG | NONE |
| `meixian-1995` | ASP (pʰ) | TO_QU (5) | N (n) | K (K) | T6 (1/2/3/5/7/8) | CONSERVATIVE_6 (6/6) | FULL | NONE |
| `meixian-2020` | ASP (pʰ) | TO_QU (5) | N (n) | K (K) | T6 (1/2/3/5/7/8) | CONSERVATIVE_6 (6/6) | FULL | NONE |

## 5. Notable She / Island / Historical slices

| Slice | N | Mean y-present | Mean ʔ-coda | Mean nasalised | Mean coda conservatism | Mean tone inventory |
|---|---:|---:|---:|---:|---:|---:|
| She 畲話 | 16 | 5.6% | 67.9% | 0.4% | 55.2% | 1/2/3/6/7/8×13; 1/2/3/3b/6/7/8×1; 1/2/3/5/6a/6b/7a/7b/8×1 |
| Strict island 嚴格方言島 | 42 | 2.0% | 16.6% | 1.4% | 77.4% | 1/2/3/5/7/8×41; 1/2/3/5/7×1 |
| Dispersed 散居方言島 | 96 | 2.6% | 25.1% | 1.4% | 67.5% | 1/2/3/5/7/8×66; 1/2/3/6/7/8×13; 1/2/3/5/7×5 |
| Historical 歷史文獻 | 4 | 0.0% | 0.0% | 1.8% | 79.2% | 1/2/3/5/7/8×3; 1/2/3/5/6×1 |

**Top She ʔ-coda lects**: `mcp:武寧畲話` (99.5%)、`mcp:安吉郎村` (97.7%)、`mcp:金華大坑` (97.2%)、`mcp:鉛山太源` (96.2%)、`mcp:福州日溪` (95.9%)、`mcp:連江小滄` (82.1%)

**Top island y-vowel lects**: `mcp:平南石門` (8.5%)、`mcp:羅城沖灣` (7.5%)、`mcp:靈山舊州` (7.0%)、`mcp:儀隴馬鞍` (6.3%)、`mcp:南寧連塘坡` (6.2%)、`mcp:陽朔金寶` (4.8%)

**Historical slices**:

| Lect | Input | Aligned | Coverage | Tone inventory | Coda index |
|---|---:|---:|---:|---|---|
| `mcp:1860新安` | 1,010 | 974 | 96.4% | T6 | CONSERVATIVE_6 |
| `mcp:1900梅惠` | 13,644 | 12,552 | 92.0% | T6 | CONSERVATIVE_6 |
| `mcp:1919汀州` | 1,248 | 1,223 | 98.0% | T5 | HEAVILY_REDUCED |
| `mcp:1926綜合` | 10,711 | 9,900 | 92.4% | T6 | CONSERVATIVE_6 |

**She lects**: `mcp:安吉郎村`, `mcp:寧國雲梯`, `mcp:平陽溪南`, `mcp:景寧東坑`, `mcp:景寧鄭坑`, `mcp:武寧畲話`, `mcp:泰順司前`, `mcp:潮州鳳凰山`, `mcp:福安坂中`, `mcp:福州日溪`, `mcp:華安官畲`, `mcp:豐順鳳坪`, `mcp:貴溪樟坪`, `mcp:連江小滄`, `mcp:金華大坑`, `mcp:鉛山太源`

**Historical lects**: `mcp:1860新安`, `mcp:1900梅惠`, `mcp:1919汀州`, `mcp:1926綜合`

## 6. Subgroup composition (W1 normalized map)

| Subgroup | Lects |
|---|---:|
| 客家話－汀州片 | 51 |
| 客家話－方言島 | 42 |
| 客家話－粵臺片－梅惠小片 | 25 |
| 客家話－雩信片 | 23 |
| 客家話－粵臺片－龍華小片 | 18 |
| 客家話－銅桂片 | 18 |
| 客家話－畲話 | 16 |
| 客家話－寧龍片 | 14 |
| 客家話－粵北片 | 12 |
| 客家話－粵西片 | 8 |
| 客家話－海陸片 | 2 |

## 7. Method notes

- EM uses three rounds of unsupervised alignment over `(onset, rhyme=medial+nucleus+coda, tone)` with Guangyun contexts `(聲母, 等, 呼)`, `(呼, 等, 韻, 舒/入, 聲母部位)`, and `(清濁, 調類)`, following `sinitic-lexicon-skills/shared/phon_utils.py` and `profile_mc_rules.py`.
- Reflexes are computed from `clts_broad` (BIPA kept in `clts_bipa` for diagnostics), so author-spelling variants such as `x` vs `h` do not create spurious innovation states.
- `form == '簡'` rows are excluded for `core`, `standard`, and `taiwan` tiers; `mcpdict` rows carry no `form` metadata and are retained.
- State codes are discrete and multistate; `?` is emitted when `total_count < min_sample_size` (default 5; 3 for rare MC cells).
