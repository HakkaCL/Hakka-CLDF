# RQ4 — Controlled Real-Time Sound Change and the Lexical Diffusion Hypothesis

**Worker E3 / WP4. Deterministic pipeline (`run_e3_diachronic.py`, seed = 42).**

**Key findings.** (i) The three axes are not one trajectory: the tight Meixian 1995→2020 pair is stable after Holm correction, while the 120-year Meixian macro trend is dominated by transcription-sensitive 知莊章 fronting and 止攝 apicalisation. (ii) The Xin'an descendants diverge sharply: Bao'an alone shows a tone 5→3 merger, Hong Kong NT retains tone 5, and Huiyang-1987 reverses the 1860 lateral dominance of 泥/孃. (iii) The 1919 Tingzhou Gospel already lacks stop codas, so Axis 3 measures nasal-coda completion, 見/溪/羣 palatalisation and 入聲 tone redistribution, not modern stop loss. (iv) Lexical diffusion is directionally split: HFF for the 知莊章 merger and the Bao'an tone merger, LFF for stop-coda loss and -i- de-reduction; this supports Wang (1969) but not a single universal frequency law.

## 1. Scope and design

This experiment tracks character-by-character phonological change along three strictly separated Hakka micro-areal longitudinal axes. No village, variety or script alias is pooled across an axis boundary.

| Axis | Anchor | Modern comparison(s) | Span |
|---|---|---|---|
| A1 Meixian/Jiaying | 1900 MacIver | 1926 MacIver-Mackenzie, 1995 Huang, 2020 Zhang | 120 years |
| A2 Xin'an/East Pearl River | 1860 Basel Lilong | Bao'an 2004, HK NT 2020, Huiyang 1987, Danshui 2024 | 164 years |
| A3 Tingzhou/Changting | 1919 Tingzhou Gospel | Changting 2023 Zhou Cun | 104 years |

### 1.1 Exact overlap audit

The contract mandates exclusion of `Form_Script == '簡'`, dirty rows, multisyllable entries and □. The pre-registered overlap estimates in the task brief were computed on the **all-script** inventory; applying the mandatory simplified-script exclusion reduces them. Both numbers are reported so the reconciliation is auditable.

| Comparison | All-script registered | Analytic (no 簡) | Difference | Pre-registered |
|---|---:|---:|---:|---:|
| A1 strict 4-way core | 1576 | 1516 | 60 | 1576 |
| A1 1995→2020 | 2144 | 1590 | 554 | 2026 |
| A2 strict 5-way core | 206 | 203 | 3 | 206 |
| A3 1919→2023 | 1099 | 1084 | 15 | 1099 |

The A1/A2/A3 pre-registered anchors (1,576 / 206 / 1,099) reproduce exactly on the all-script inventory. The 1995→2020 pre-registered estimate of 2,026 is **not** reproducible from the current frozen CLDF snapshot (all-script 2,144; analytic 1,590); it is treated as a stale exploratory estimate and is not used in any inference.

## 2. Methods

- **Filtering.** CHAR_U rows only; exclude 簡, `Is_Dirty == 1`, `Is_Multisyllable == 1`, □. `Reading_Mark` is preserved but is entirely absent in all eleven analytic slices; the core-colloquial predictor is therefore the documented BVP-208 proxy.
- **MC conditioning.** Readings are joined to `mc_aligned_231.tsv.gz`; each variable uses only readings whose MC initial/rhyme/tone/voicing matches the variable domain. Multi-reading sets are kept, so a character can carry both an old and an innovative reading.
- **Change detection.** For each character, *innovation present* is `any()` over its MC-matched readings. McNemar compares innovation presence at t1 vs t2 on the exact same character set. **Strict shift** = the old feature is absent at t2 and the new variant is present; **variant/incipient shift** = old and new readings coexist at t2; **other outcome** = the old feature is lost without the new variant appearing.
- **Multiple testing.** Exact McNemar p; Holm q within each span (primary family) and Holm q globally (secondary). Logistic q is Holm within sample tier. Tests with n < 5 or exact duplicates of another variable are retained descriptively but excluded from the Holm family (q = NA).
- **Lexical diffusion.** `shifted ~ log10(Hakka weight + 1) + has_multiple_readings_t1 + is_core_colloquial_proxy`, with a deterministic L2 fallback for quasi-separation. Mann-Whitney U and Spearman tests compare shifted vs conservative characters. High-Frequency-First = β > 0; Low-Frequency-First = β < 0.

## 3. Results

- **459** variable × span McNemar tests; **35** survive within-span Holm at q < 0.05; **26** survive the global Holm family.
- **6** primary at-risk regressions, **2** relaxed at-risk regressions (small conservative stratum), **15** secondary any-change regressions and **7** pooled span-level overall-change rows.

### 3.1 Largest Holm-significant shifts

| Axis | Span | Variable | n | old → new | Δ pp | McNemar p | Holm q |
|---|---|---|---:|---|---:|---:|---:|
| A2 | A2_1860_baoan | liu1_raising | 15 | 0.0% → 100.0% | +100.0 | 6.10e-05 | 0.0015 |
| A2 | A2_1860_baoan | zhuo_qu_to_3 | 42 | 4.8% → 83.3% | +78.6 | 2.33e-10 | 6.05e-09 |
| A3 | A3_1919_changting | jian_palatalization | 78 | 0.0% → 78.2% | +78.2 | 8.67e-19 | 2.26e-17 |
| A2 | A2_1860_baoan | zhuo_qu_loss | 42 | 7.1% → 83.3% | +76.2 | 4.66e-10 | 1.16e-08 |
| A2 | A2_1860_hk | zhi_fronting | 150 | 26.0% → 99.3% | +73.3 | 1.54e-33 | 4.16e-32 |
| A2 | A2_1860_baoan | zhi_fronting | 147 | 26.5% → 99.3% | +72.8 | 1.23e-32 | 3.33e-31 |
| A2 | A2_1860_hy1987 | n_l_merger | 14 | 71.4% → 0.0% | -71.4 | 0.0020 | 0.0391 |
| A2 | A2_1860_danshui | zhi_fronting | 53 | 26.4% → 96.2% | +69.8 | 1.46e-10 | 3.20e-09 |
| A2 | A2_core5_1860_baoan | zhi_fronting | 22 | 31.8% → 100.0% | +68.2 | 6.10e-05 | 0.0012 |
| A2 | A2_core5_1860_hk | zhi_fronting | 22 | 31.8% → 100.0% | +68.2 | 6.10e-05 | 0.0012 |
| A2 | A2_1860_hy1987 | zhi_fronting | 47 | 31.9% → 97.9% | +66.0 | 9.31e-10 | 2.05e-08 |
| A2 | A2_core5_1860_hy1987 | zhi_fronting | 22 | 31.8% → 95.5% | +63.6 | 0.0001 | 0.0023 |
| A1 | A1_core4_1926_1995 | zhi_fronting | 238 | 37.0% → 97.5% | +60.5 | 3.30e-42 | 8.57e-41 |
| A1 | A1_core4_1900_2020 | zhi_fronting | 237 | 36.3% → 96.2% | +59.9 | 1.30e-41 | 3.38e-40 |

### 3.2 Axis-specific findings

**Axis 1 — Meixian/Jiaying.** The 120-year macro trend is dominated by the 知莊章 fronting/merger (tʃ → ts) and 止攝 apicalization. Both are transcription-sensitive and both are concentrated in the historical→modern transition. The tight same-city 1995→2020 pair is essentially stable: no variable survives within-span Holm; the largest descriptive movements are a decrease in -ŋ→-n fronting and a small increase in stop-coda loss, both non-significant after correction. The 25-year pure Meixian comparison therefore provides a clean **null** against which the macro trend must be judged.

**Axis 2 — Xin'an/East Pearl River.** The four descendants diverge sharply and are never pooled. Bao'an is the only variety with a large **tone-3 merger** of 全濁去 (tone 5 → 3) and a simultaneous reversal of 全濁上 toward tone 3. Hong Kong NT retains tone 5 and shows no tone merger. Huiyang-1987 is the only descendant that reverses the 1860 l-dominance of 泥/孃 back toward n. The 1860 anchor already has l for most 泥/孃 characters, so the classic n → l merger is an old Xin'an feature, not a modern innovation. The 流攝一等 monophthongization (eu → u) is robust in Bao'an but absent in HK. The Bao'an tone merger is necessarily a relaxed at-risk regression (only 7 conservative characters), so its frequency result is exploratory and flagged `primary_relaxed`.

**Axis 3 — Tingzhou/Changting.** The 1919 Gospel already lacks stop codas: stop-coda loss is 100% at both 1919 and 2023, so Axis 3 cannot be used as evidence for modern stop loss. What does change is the completion of the nasal mergers (-n → -ŋ and -m → -ŋ; nasalised N is an intermediate 1919 reflex), 見/溪/羣 細音 palatalization (k/tʃ → tɕ), and the redistribution of 入聲 tones into open-tone classes. These are the strongest Axis 3 signals and they are flagged transcription-sensitive.

### 3.3 Lexical diffusion verdict

- Significant Holm-corrected frequency effects: **5** by logistic β; **4** by Mann-Whitney U.
- Directional classifications among primary + relaxed at-risk regressions: **3 HFF**, **2 LFF**, **0 raw-only HFF**, **0 raw-only LFF**.

| Variable | Axis | Tier | n | β_freq | OR per 1 log10 (95% CI) | p | q_β | q_MWU | Direction |
|---|---|---|---:|---:|---|---:|---:|---:|---|
| Zhuo-qu > tone 3 | A2 | primary_relaxed | 40 | 1.15 | 3.16 (1.53–6.28) | 0.0019 | 0.0039 | 0.0093 | robust: High-Frequency-First |
| Zhuo-qu loss | A2 | primary_relaxed | 39 | 1.17 | 3.23 (1.46–6.44) | 0.0035 | 0.0039 | 0.0093 | robust: High-Frequency-First |
| Zhi-Zhuang fronting | A1 | primary | 209 | 1.53 | 4.63 (1.6–13.4) | 0.0047 | 0.0284 | 0.0055 | robust: High-Frequency-First |
| Stop-coda loss | A1 | primary | 389 | -0.771 | 0.463 (0.248–0.809) | 0.0058 | 0.0288 | 0.0075 | robust: Low-Frequency-First |
| -i- reduction | A1 | primary | 238 | -0.699 | 0.497 (0.288–0.788) | 0.0104 | 0.0416 | 0.1529 | partial: Low-Frequency-First |
| Zhi apical vowel | A1 | primary | 54 | 1.31 | 3.69 (0.977–14) | 0.0542 | 0.1625 | 0.5736 | ns |
| Ru-tone > open | A3 | primary | 160 | 0.436 | 1.55 (0.608–3.93) | 0.3602 | 0.7205 | 0.5736 | ns |
| Jian palatalization | A3 | primary | 78 | 0.198 | 1.22 (0.401–3.7) | 0.7271 | 0.7271 | 0.5736 | ns |

The two `Zhuo-qu` rows are two operationalisations of the same Bao'an tone 5→3 merger; they are not independent changes. `Zhi apical vowel`, `Jian palatalization` and `Ru-tone > open` do not reach Holm significance. The secondary any-change tier is a sensitivity analysis only and is not used for directional HFF/LFF classification.

**Pooled span-level overall change rates.** These are char-level rates of gaining at least one innovation, computed separately for each primary span (never across villages):

| Axis | Span | Overall rate | n at risk | n gained | β_freq | q_MWU |
|---|---|---:|---:|---:|---:|---:|
| A1 | A1_pair_1900_2020 | 21.4% | 1432 | 306 | -0.156 | 0.2311 |
| A1 | A1_pair_1995_2020 | 4.0% | 1003 | 40 | 0.0769 | 1.0000 |
| A2 | A2_1860_hy1987 | 13.0% | 307 | 40 | 0.924 | 0.0398 |
| A2 | A2_1860_baoan | 31.9% | 614 | 196 | 0.541 | 0.0381 |
| A2 | A2_1860_hk | 22.9% | 632 | 145 | 0.328 | 0.8376 |
| A2 | A2_1860_danshui | 20.7% | 217 | 45 | 0.503 | 0.5344 |
| A3 | A3_1919_changting | 25.1% | 726 | 182 | 0.17 | 1.0000 |

**Verdict.** The evidence supports William Wang's (1969) core claim that sound change proceeds character by character with substantial lexical variation: the same variable shows both strict replacements and variant/incipient readings, and the frequency gradient is change-specific rather than universal. It does **not** support a single frequency direction. The pattern is **directionally split**: high-frequency-first for the 知莊章 fronting/merger and the Bao'an tone 5→3 merger, low-frequency-first for stop-coda loss and -i- medial reduction. The HFF merger pattern is compatible with Bybee (2002) on frequency-driven reduction/neutralisation, but the LFF stop-coda result is **not** a simple reductive story: it points to lexically sporadic loss or analogical replacement, in line with Phillips's (2006) change-type-dependent account. The coexistence of both directions supports Wang's (1969) lexical diffusion while qualifying any single universal frequency law. The parametric β and the non-parametric tests agree in sign for the robust cases; the two Bao'an Zhuo-qu rows are two operationalisations of one merger, not independent changes. The frequency-source robustness check is reassuring: β_freq changes sign in none of the five significant changes when the mean of all five dictionaries is used, and the productivity-proxy Spearman correlation agrees in sign for all five.

## 4. Historical-source caveats

- 1860 Xin'an is the Basel Mission Lilong dictionary (small inventory, ~941 analytic chars); it is not a sociolinguistic sample.
- 1900 MacIver and 1926 MacIver-Mackenzie are dictionary amalgams of Jiaying/Meihui Hakka, not tight same-city samples. The 1995/2020 Meixian pair is the clean 25-year real-time comparison.
- 1919 Tingzhou is the Gospel of St. Matthew in Ting-chow (small, genre-limited inventory). It already lacks stop codas; Axis 3 therefore measures nasal-coda completion, palatalization and tone redistribution, not stop-coda loss.
- Missionary tʃ vs modern Chinese-dialectology ts may reflect transcription convention; the 知莊章 fronting result is flagged transcription_sensitive and the same-city 1995-2020 pair is stable.
- Tone-class numbers (1-8) are source-specific; cross-source tone comparisons are descriptive, not phonetic.
- The 1860 Xin'an source is already l-dominant for 泥/孃; the classic n>l merger is not a modern innovation in Bao'an/HK, and Huiyang-1987 reverses toward n.
- Hakka frequency weights are summed over dictionary readings and missing characters are floored at log10(1)=0; this is a Hakka-corpus-calibrated, zero-Mandarin-prior proxy, not a speech corpus.
- Multiple testing: McNemar q is Holm within span (primary) and Holm globally (secondary). Regression q is Holm within sample tier. Overlapping spans are not independent.
- Huiyang-1987 and Danshui are neighboring Guishan/Huiyang varieties, not direct descendants of the 1860 Xin'an anchor; their differences from 1860 may be areal as well as temporal.
- No tone-contour data are available for the 1860 anchor or Bao'an. Tone-class labels 3/5/6 are source-specific; the Bao'an tone merger could partly reflect a numbering/transcription difference rather than a phonetic merger.
- The HFF side of the lexical-diffusion verdict rests on the transcription-sensitive Zhi-Zhuang variable and the exploratory Bao'an tone merger (7 conservative characters); it is less secure than the LFF side (stop-coda loss, -i-).
- For -i-, the innovation is absence of i; the negative beta means high-frequency characters retain i more often (de-reduction), so it is not a straightforward reductive HFF test.

## 5. Reproducibility

```bash
.venv/bin/python run_e3_diachronic.py
.venv/bin/python -m pytest test_e3.py -q
```

All random draws use `seed=42` plus a stable CRC32 of the analysis unit; no timestamps enter the JSON. `determinism_manifest.json` records SHA-256 hashes of every output.

## 6. Files

| File | Content |
|---|---|
| `results_e3.json` | All overlaps, McNemar tests, regression tables, robustness checks |
| `diachronic_changes_all_axes.tsv` | Every variable × span with exact counts, Δ, p, q |
| `lexical_diffusion_regressions.tsv` | Logistic + Mann-Whitney + Spearman + Holm q |
| `changed_char_examples.tsv` | Character-level examples (7 columns, no gloss prose) |
| `fig6_diachronic_trajectories.pdf/.png` | Multi-panel trajectories with Wilson CIs |
| `fig7_lexical_diffusion.pdf/.png` | Quartile adoption curves + β forest plot |
| `test_e3.py` | Pytest verification suite |

