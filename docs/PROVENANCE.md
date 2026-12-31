# Hakka-CLDF Provenance, Schema, and License Firewall

> **Public Open-Source Release Scope (v0.1.4):** This public repository releases
> strictly the **231 open-source lects** (`229` base Hakka/She varieties + `2`
> Meixian diachronic slices `meixian-1995` / `meixian-2020`, `17,775` character
> parameters, `714,323` CLTS/BIPA forms, `21` BibTeX sources, and `105 × 231`
> Middle Chinese structural values). The optional 13-variety *Tongyong*
> comparative wordlist (`ty_*` / `cognates.csv`) is excluded from the public
> release and retained only in the private manuscript reproducibility archive.

This document describes the two CLDF 1.2 datasets produced by
`build_cldf.py` and the rules used to derive them. It is the human-readable
companion to `specs/cldf_contract.yaml` and `specs/mc_innovation_schema.yaml`.

## 1. Dataset at a glance

| Module | Metadata | Tables (Public v0.1.4) |
|---|---|---|
| Wordlist | `cldf/wordlist/Wordlist-metadata.json` | `languages.csv`, `parameters.csv`, `forms.csv`, `sources.bib` |
| StructureDataset | `cldf/structure/StructureDataset-metadata.json` | `languages.csv`, `parameters.csv`, `codes.csv`, `values.csv`, `sources.bib` |

The Wordlist is the released dataset. The StructureDataset is compiled from
W4's Middle Chinese alignment/innovation output and is present only when
`--mc-dir` is supplied. A contract-compliant miniature fixture lives in
`fixtures/mock_mc/` so the StructureDataset path can be tested end-to-end
before W4 freezes its full matrix.

### Wordlist row counts (Public v0.1.4 vs. full manuscript evaluation)

| Table | Public v0.1.4 | Full manuscript (+13 Tongyong, non-redistributed) | Notes |
|---|---:|---:|---|
| `languages.csv` | **231** | 244 | 229 base + 2 Meixian slices (`+13` Tongyong sites withheld) |
| `parameters.csv` | **17,775** | 19,122 | 17,775 character parameters (`+1,347` Tongyong concepts withheld) |
| `forms.csv` | **714,323** | 732,188 | 706,722 base character readings + 7,601 Meixian slice rows (`+17,865` Tongyong forms withheld) |
| `cognates.csv` | — | 17,865 | Excluded from public release (5,201 Tongyong cognate sets retained only in private manuscript archive) |
| `sources.bib` | **21 entries** | 22 entries | every citekey used by `Source` is defined |

In the public v0.1.4 release, `forms.csv` contains **714,323** character rows
(706,722 base readings + 7,601 Meixian-slice rows). The 7,601
Meixian-slice rows are intentional duplicates of parent `meixian` readings (see
§4). The only dropped character readings are the two `lpa` placeholder rows
from `mcp:1860新安` and `mcp:平遠`; three multisyllable, audited rows are
retained with `Is_Multisyllable=1` and `Is_Dirty=1`.

## 2. Language inventory

### 2.1 Sources of the 231 public lects (+13 non-redistributed evaluation points)

* **229 base lects (public)** — `dialects` table of
  `../hakka/python/src/pyhakka/data/hakka.sqlite3`
  (1 standard + 10 core + 6 Taiwan + 212 MCPDict).
* **2 diachronic slices (public)** — `meixian-1995` (source contains `梅縣詞典`) and
  `meixian-2020` (source contains `標準音詞典`), split from the merged
  `meixian` lect as required by the contract.
* **13 Tongyong comparison points (manuscript evaluation only; excluded from public release)** —
  the representative dialects of 羅美珍、林立芳、饒長溶 (eds.) *客家話通用詞典*
  (2004), with slugs `ty:changting` … `ty:shangyou`, used strictly for local
  RQ1 lexical-cognacy evaluation and omitted from public redistribution under
  our copyright firewall.

`Original_Slug` preserves the upstream slug verbatim (`mcp:1860新安`,
`ty:qujiang-maba`, `meixian-1995`, …). CLDF `ID` values are pure ASCII.

### 2.2 Controlled flags

| Column | Definition | Count |
|---|---|---:|
| `Is_Strict_Island` | normalized `Subgroup == 客家話－方言島` | 42 |
| `Is_Dispersed` | upstream `dialects.is_island` (dispersed/island flag) | 96 |
| `Is_Historical` | upstream `dialects.is_historical` | 4 |
| `Is_She` | normalized `Subgroup == 客家話－畲話` | 16 |

The 16 She lects are true She varieties. `mcp:清流林畲` is classified as
Tingzhou Hakka in the upstream database and is deliberately **not** counted as
She. Tongyong comparison points are not part of the 229-lect sampling frame,
so they carry `Is_* = 0` even when their linked parent is an island lect; this
keeps the contract counts exact.

`Glottocode` is `shee1238` for She rows and `hakk1236` for all Hakka rows.
`ISO639P3code` is `shx` / `hak` correspondingly.

### 2.3 Subgroup normalization

Four MCPDict metadata strings use simplified `粤`. They are normalized to
traditional `粵` at build time:

* `客家話－粵臺片－梅惠小片`
* `客家話－粵臺片－龍華小片`
* `客家話－粵北片`
* `客家話－粵西片`

This affects exactly 50 database rows (12 + 18 + 12 + 8) and is also provided as
`hakka_subgroup_fix.patch` for the upstream `scripts/build_db.py`.

Four Tongyong points have no exact parent row in the current sqlite snapshot;
their subgroup assignment is explicit and documented here:

| Tongyong point | Subgroup |
|---|---|
| `ty:qujiang-maba` | `客家話－粵北片` |
| `ty:lianshan-xiaosanjiang` | `客家話－粵北片` |
| `ty:wuping-pingshe` | `客家話－汀州片` |
| `ty:shangyou` | `客家話－雩信片` |

The other nine Tongyong points inherit the normalized subgroup and tone
inventory of their `linked_hakka_slug`. For the four without a parent,
`Tones_JSON` is `{}` rather than an invented inventory.

`Year` is the documented year for historical/dated lects (`1860`, `1900`,
`1919`, `1926`, `1987`, `1995`, `2004`, `2020`) and the Batch-1 compilation
year `2024` otherwise.

## 3. CLDF ID conventions

All IDs match CLDF's `^[a-zA-Z0-9_-]+$` and are bijective with their source
objects.

### 3.1 Languages

| Source | CLDF ID | Example |
|---|---|---|
| ASCII base slug | unchanged | `huiyang`, `changting`, `hongkong-newterritories` |
| MCPDict CJK slug | `mcp_NNN`, numbered in deterministic Unicode order of the original slug | `mcp:1860新安` → `mcp_001` |
| Meixian slice | explicit | `meixian-1995`, `meixian-2020` |
| Tongyong slug | `ty_` + slug tail | `ty:changting` → `ty_changting`, `ty:qujiang-maba` → `ty_qujiang-maba` |

### 3.2 Parameters

* Characters: `CHAR_U<HEX>` — uppercase Unicode codepoint, at least four hex
  digits. `一` (U+4E00) → `CHAR_U4E00`; an Extension-B character
  (U+2006D) → `CHAR_U2006D`.
* Tongyong concepts: `TY0001` … `TY1347`, contiguous and zero-padded.

`Core_Dialect_Count` on a character parameter is the number of the 231 Hakka
lects (229 base + 2 diachronic slices) in which that character has at least one
retained reading. On a Tongyong concept it is the number of the 13 comparison
points attesting the concept (1–13). It is a coverage diagnostic, not a
cognate-set count.
* StructureDataset features: W4 feature IDs (`TONE_01`, `INIT_01`, …), which
  already satisfy the CLDF ID regex.
* StructureDataset codes: `<FEATURE>_<CODE>` (e.g. `TONE_01_A`). The prefix is
  necessary because CLDF CodeTable IDs are globally unique, while W4 code IDs
  are only unique within a feature.

### 3.3 Forms and cognates

* Character form: `c_<language>_<CHAR_U...>_<seq>`.
* Tongyong form: `t_<language>_<TY....>_<variant_seq>`.
* Cognate row: `cog_<form_id>`.

The `seq` / `variant_seq` components preserve multiple readings of the same
character or multiple variants of the same concept in one lect.

## 4. Diachronic slices and duplicate rows

The two Meixian slices are **views** of `meixian` selected by
`char_readings.source`:

* `meixian-1995`: rows whose source contains `梅縣詞典` (3,925 source rows;
  3,548 distinct characters).
* `meixian-2020`: rows whose source contains `標準音詞典` (3,676 source rows;
  3,126 distinct characters).

A row tagged with both dictionaries appears in both slices. The parent
`meixian` lect retains all 5,456 rows. This duplication is intentional: each
slice is an independent CLDF language row for RQ4 longitudinal comparison.
Analysts who need a non-duplicated synchronic sample should exclude
`Tier == "diachronic"` or select only the base 229 lects.

Axis overlap in the generated data (character-parameter intersection, all
readings, not filtered by `Form_Script`):

| Axis | Members | Exact overlap |
|---|---|---:|
| `meixian_axis` | `mcp:1900梅惠`, `mcp:1926綜合`, `meixian-1995`, `meixian-2020` | 1,576 |
| `xinan_east_prd_axis` | `mcp:1860新安`, `shenzhen-baoan`, `hongkong-newterritories`, `huiyang-1987`, `huiyang-danshui` | 206 |
| `tingzhou_axis` | `mcp:1919汀州`, `changting` | 1,099 |

## 5. Form filtering and `Form_Script`

`forms.csv` deliberately retains all three orthographic form classes from the
upstream `char_readings.form` column:

| `Form_Script` | Base character rows |
|---|---:|
| `繁` | 15,443 |
| `簡` | 14,865 |
| `通` | 58,792 |
| blank (MCPDict / no script tag) | 617,623 |

Recommended filters:

* **Full lookup** — use all rows and join on `Parameter_ID`.
* **Traditional-only phylogenetic matrix** — keep `Form_Script != "簡"` and
  `Is_Dirty == 0`; optionally `Is_Multisyllable == 0`. This yields 198 of the
  229 base lects with at least 1,000 distinct characters and 17,364 distinct
  character parameters in the union.
* **Audited-only** — keep `Is_Dirty == 0`.

`Is_Dirty=1` marks audited upstream rows with known normalization issues
(combining-dot artifacts, vowel-after-coda strings, etc.). The two `lpa`
placeholders are removed entirely, not flagged. `Is_Multisyllable=1` marks the
three retained multi-syllable rows (`tw-hailu` 暖, `tw-sixian` 畀, `tw-dabu`
畀); these should be excluded from single-character phylogenetics.

`Segments` is a space-separated CLDF list of BIPA segments. Character rows come
from the frozen `clts_bipa` column. Tongyong `clts_bipa` cells are
space-separated *syllables*; the builder tokenizes each syllable with a
longest-match BIPA lexer and emits a flat segment list. `Broad_Segments` is the
same treatment of `clts_broad`.

## 6. License stratification

Every public language row (231 total) carries one of three machine-readable
licenses in `Source_License`:

| License | Public v0.1.4 Rows | Scope |
|---|---:|---|
| `MIT` | 212 | MCPDict-derived lects (including the four historical slices) |
| `CC BY 4.0` | 13 | HakkaCL standard (1) + core tables (10) + Meixian diachronic slices (2) |
| `CC BY-ND 3.0 TW` | 6 | Taiwan MOE Hakka Dictionary lects |

The upstream `MIT / CC BY 4.0` dual license on `hongkong-newterritories` is
collapsed to `CC BY 4.0` in the machine-readable column; both upstream licenses
remain compatible and the dual status is documented here.

The Tongyong 2004 dictionary (*Kejiahua Tongyong Cidian*, Luo et al., 2004) is
an in-copyright lexical compilation. Even though our manuscript evaluation
stripped all definitions, glosses, and example sentences down to abstract
concept/cognate IDs, the entire 13-point Tongyong layer (`ty_*` / `cognates.csv`)
is **withheld from the public v0.1.4 distribution** out of strict copyright
deference.

## 7. Copyright firewall

The compiler and test suite enforce a hard firewall:

* `Comment` is always empty. No free-text notes are copied from
  `char_readings.note` (the upstream column that contains glosses, examples,
  and etymological citations).
* `Reference` is bibliographic only. Any `#` marker from the MCPDict
  `*_詳情` metadata is scrubbed; the remaining citation text is factual.
* Tongyong `Wordform` is the short local Hanzi form when the source gives one.
  For the 821 `ambiguous` cells with no Hanzi anchor, `Wordform` is empty and
  `cognates.csv` records `Form_Source=ambiguous`; no gloss is invented.
* `Name` for character parameters is exactly one character. `Name` and
  `Headword_Alt` for Tongyong concepts are at most four characters in the
  frozen data; the firewall asserts a 14-character ceiling.
* The test suite scans every byte of `languages.csv`, `parameters.csv`,
  `forms.csv`, and `cognates.csv` for `～`, `《广韵》`, `《玉篇》`,
  `《说文》`, `#`, `指鸡`, `少说`, `指物`, `指人`, and independently asserts
  that no `lpa` placeholder appears in `Value`, `Form`, or `Segments`.
* The same raw scan is applied to the StructureDataset fixture tables.

No dictionary definitions, example sentences, Mandarin translations, or
etymological citations are emitted in any table.

## 8. StructureDataset semantics

The StructureDataset is built from three W4 files:

* `mc_feature_catalog.json` — ordered feature list. Each feature has `id`,
  `name`, `domain`, `description`, `mc_condition`, `target_slot`,
  `min_sample_size`, and `codes` (`code_id`, `label`, `description`).
* `mc_innovations_231.tsv` — 10 columns (`dialect_slug`, `feature_id`,
  `state_code`, `dominant_reflex`, `support_count`, `total_count`,
  `dominant_ratio`, `secondary_reflex`, `secondary_ratio`, `entropy_bits`).
* `mc_aligned_231.tsv.gz` — optional; used to enrich character
  `parameters.csv` with modal MC position and alignment diagnostics, and to
  populate per-form `MC_Pos` / `MC_EM_Posterior` in `forms.csv` so every
  lect-specific Hakka reading is linked to its aligned Guangyun position.
* `../sinitic-lexicon-skills/shared/cache/廣韻.csv` — nk2028/tshet-uinh-data
  (`CC0 1.0`); read directly by `build_cldf.py --guangyun` to populate
  `MC_Readings` with every 音韻地位 and 反切 for the character. The aligned
  primary position is placed first; `MC_Pos_Count` remains the distinct
  position count from the aligned table, while `MC_Readings` is the complete
  record for the character: its 廣韻 rows plus positions evidenced by aligned
  orthographic-variant readings (e.g. 為 includes both 平 and 去).

### 8.1 Candidate model and variant priors

The W4 alignment (`scripts/align_mc_231.py`) is a three-round EM over each
lect's BIPA readings.  Candidate Guangyun positions are generated in three
tiers:

* **own character** positions — prior `1.0`;
* **full orthographic variants** — YITIZI `=` groups, JihThex 全等 and
  簡體/繁體 columns, 其他異體, and the OpenCC simplified→traditional bridge —
  prior `0.25`;
* **overlap variants** — YITIZI non-`=` groups and JihThex 語義交疊 — prior
  `0.05`.

The lower tiers are additive: a character that already has its own Guangyun
position can still gain a missing reading from a full variant (e.g. 為 gains
去聲 from 爲), while semantic-overlap evidence can only win when the
phonological likelihood is strong.  YITIZI inline comments are stripped
before parsing so gloss prose cannot leak into the candidate graph.  The
reported `via_variant` records whether the *chosen* position came from a
non-own tier.

`state_code == "?"` means the W4 cell fell below `min_sample_size`. It is
written as an empty `Value` and empty `Code_ID`, not as a fake code. This is the
CLDF missing-value convention and keeps the `Code_ID` foreign key valid. All
other states are written as the code label in `Value` and the globally unique
code ID in `Code_ID`.

The `values.csv` custom columns preserve W4's diagnostics:
`Dominant_Reflex`, `Support_Count`, `Total_Count`, `Dominant_Ratio`,
`Secondary_Reflex`, `Secondary_Ratio`, `Entropy_Bits`.

## 9. Build commands

All commands assume the project venv
`.venv/bin/python`.

```bash
# Wordlist only (no MC enrichment)
python build_cldf.py \
  --data-dir data \
  --out-dir work/w5_cldf/cldf

# Wordlist + StructureDataset from frozen W4 outputs
python build_cldf.py \
  --data-dir data \
  --mc-dir data/mc \
  --out-dir work/w5_cldf/cldf

# StructureDataset only, against the committed contract fixture
python build_cldf.py \
  --data-dir data \
  --mc-dir fixtures/mock_mc \
  --out-dir /tmp/mock_cldf \
  --modules structure

# Validate
cldf validate cldf/wordlist/Wordlist-metadata.json
cldf validate cldf/structure/StructureDataset-metadata.json

# Full integrity suite
pytest -q test_cldf_integrity.py
```

`--modules` accepts `all`, `wordlist`, or `structure`. `--validate` runs
`pycldf.Dataset.validate()` immediately after writing. The build is
deterministic: repeated runs on the same inputs produce byte-identical files
(the manifest records SHA-256 hashes).

## 10. Files and reproducibility

`cldf/build_manifest.json` records input hashes, per-table row counts, and
output SHA-256 hashes. `SUMMARY.md` records the observed validation result,
exact row counts, axis overlaps, and pytest summary for this build.

The compiler never writes outside the requested `--out-dir`. The only
upstream change proposed by this work is the standalone patch
`hakka_subgroup_fix.patch`; the upstream repository is not modified in place.

## 11. Known limitations

* 2 `lpa` placeholder readings are quarantined and absent by design.
* 3 multisyllable audited rows are retained and flagged, not silently dropped.
* 821 Tongyong cells are `ambiguous` and therefore have an empty `Wordform`.
* Four Tongyong points lack an exact sqlite parent; their subgroup assignment
  is documented in §2.3 and their `Tones_JSON` is `{}`.
* `□` (U+25A1) and five private-use characters occur in upstream MCPDict
  readings. They are retained as `Parameter_Type="char"` so no valid reading is
  lost; they are flagged with `Unattested_Char=true` in `forms.csv`. They are
  not treated as linguistic cognate characters by downstream filters that
  require a Han codepoint.
* The Taiwan MOE source is CC BY-ND 3.0 TW; only factual
  character/word-pronunciation pairs are included, with no derivative prose.
