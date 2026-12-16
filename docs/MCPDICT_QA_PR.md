# Upstream `osfans/MCPDict` QA Package

**Scope.** Line-verified candidate fixes for the Hakka varieties in `web/mcpdict/data/`. Every row below was re-checked against the raw TSV cell (file, 1-based line number, character, and full raw cell). These are proposed corrections for maintainer review, not silent edits.

## Summary

- W1 PR-ready syntax/codepoint candidates: **89**
- E4 sound-correspondence candidates: **100**
- Unified, deduplicated, line-verified rows: **189**
- Files touched: **66**

## Verification method

1. Every candidate stores the exact 1-based line in the raw `data/<variety>.tsv`.
2. The raw cell is re-read and compared to the CLDF reading (including reading marks and slash-separated variants).
3. E4 sound candidates additionally require a single reading in the source variety, a single raw line for the character, a single Guangyun alignment, at least six sister dialects, and at least 85% sister-dialect agreement on the proposed reflex.
4. To keep the package actionable, E4 candidates are stratified across the five error mechanisms (up to 20 each), ranked by confidence and surprisal within mechanism; every row still meets all strict criteria.

## Bug classes

| Bug class | Candidates |
|---|---:|
| `ipa_corruption/invisible_space` | 1 |
| `ipa_corruption/macron_for_nasal` | 19 |
| `ipa_corruption/misplaced_combining_dot` | 3 |
| `ipa_corruption/orphan_ring_above` | 4 |
| `ipa_corruption/stray_paren` | 1 |
| `nonstandard_modifier/superscript_u` | 60 |
| `sound_correspondence/aspiration_flip` | 20 |
| `sound_correspondence/coda_mismatch` | 20 |
| `sound_correspondence/place_or_manner_mismatch` | 20 |
| `sound_correspondence/row_shift_or_homograph_glitched` | 20 |
| `sound_correspondence/tone_digit_error` | 20 |
| `variant_notation/tilde_variant` | 1 |

## Candidate fixes

### `ipa_corruption/invisible_space`

1 candidate(s) across 1 file(s).

| File | Line | Char | Raw cell | Evidence | Suggested fix | Confidence |
|---|---:|---|---|---|---|---|
| `連城姑田.tsv` | 503 | 母 | `ma 5` | raw cell contains U+2006 SIX-PER-EM SPACE between a and tone | ma5 | high |

### `ipa_corruption/macron_for_nasal`

19 candidate(s) across 2 file(s).

| File | Line | Char | Raw cell | Evidence | Suggested fix | Confidence |
|---|---:|---|---|---|---|---|
| `興國.tsv` | 451 | 勁 | `tɕī5` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | tɕĩ5 | high |
| `興國.tsv` | 1420 | 政 | `tɕī5` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | tɕĩ5 | high |
| `興國.tsv` | 1434 | 敬 | `tɕī5` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | tɕĩ5 | high |
| `興國.tsv` | 1713 | 正 | `tɕī5` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | tɕĩ5 | high |
| `興國.tsv` | 1833 | 浸 | `tɕī5` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | tɕĩ5 | high |
| `興國.tsv` | 2093 | 症 | `tɕī5` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | tɕĩ5 | high |
| `興國.tsv` | 2291 | 竟 | `tɕī5` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | tɕĩ5 | high |
| `興國.tsv` | 2868 | 證 | `tɕī5` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | tɕĩ5 | high |
| `興國.tsv` | 2942 | 販 | `fā5` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | fã5 | high |
| `興國.tsv` | 3220 | 鏡 | `tɕī5` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | tɕĩ5 | high |
| `興國茶園.tsv` | 366 | 凡 | `fā2` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | fã2 | high |
| `興國茶園.tsv` | 963 | 帆 | `fā2` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | fã2 | high |
| `興國茶園.tsv` | 1859 | 煩 | `fā2` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | fã2 | high |
| `興國茶園.tsv` | 1940 | 環 | `fā2` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | fã2 | high |
| `興國茶園.tsv` | 2288 | 繁 | `fā2` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | fã2 | high |
| `興國茶園.tsv` | 2577 | 螢 | `iā2` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | iã2 | high |
| `興國茶園.tsv` | 2578 | 營 | `iā2` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | iã2 | high |
| `興國茶園.tsv` | 2940 | 迎 | `iā2` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | iã2 | high |
| `興國茶園.tsv` | 2944 | 還 | `fā2` | macron vowel used for a nasal rhyme; clts_mapping_spec.yaml maps ā→ã, ī→ĩ, ē→ẽ, ō→õ, ū→ũ | fã2 | high |

### `ipa_corruption/misplaced_combining_dot`

3 candidate(s) across 1 file(s).

| File | Line | Char | Raw cell | Evidence | Suggested fix | Confidence |
|---|---:|---|---|---|---|---|
| `宜章新田.tsv` | 121 | 五 | `ṅ3` | U+0307 COMBINING DOT ABOVE on n; comparative 宜章新田 forms require syllabic n̩ | n̩3 | high |
| `宜章新田.tsv` | 174 | 伍 | `ṅ3` | U+0307 COMBINING DOT ABOVE on n; comparative 宜章新田 forms require syllabic n̩ | n̩3 | high |
| `宜章新田.tsv` | 557 | 唔 | `ṅ5` | U+0307 COMBINING DOT ABOVE on n; comparative 宜章新田 forms require syllabic n̩ | n̩5 | high |

### `ipa_corruption/orphan_ring_above`

4 candidate(s) across 2 file(s).

| File | Line | Char | Raw cell | Evidence | Suggested fix | Confidence |
|---|---:|---|---|---|---|---|
| `古晉河婆話.tsv` | 1893 | 荒 | `̊foŋ1` | cell begins with U+030A COMBINING RING ABOVE without a base segment | foŋ1 | high |
| `汝城延壽.tsv` | 52 | 佛 | `̊fo5` | cell begins with U+030A COMBINING RING ABOVE without a base segment | fo5 | high |
| `汝城延壽.tsv` | 158 | 否 | `̊fou3` | cell begins with U+030A COMBINING RING ABOVE without a base segment | fou3 | high |
| `汝城延壽.tsv` | 529 | 火 | `̊fo3` | cell begins with U+030A COMBINING RING ABOVE without a base segment | fo3 | high |

### `ipa_corruption/stray_paren`

1 candidate(s) across 1 file(s).

| File | Line | Char | Raw cell | Evidence | Suggested fix | Confidence |
|---|---:|---|---|---|---|---|
| `南雄.tsv` | 812 | 盆 | `pɤ̃)2` | raw cell contains a stray ')' before the tone | pɤ̃2 | high |

### `nonstandard_modifier/superscript_u`

60 candidate(s) across 1 file(s).

| File | Line | Char | Raw cell | Evidence | Suggested fix | Confidence |
|---|---:|---|---|---|---|---|
| `龍門路溪.tsv` | 41 | 䘆 | `hᵘɔn3` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | hʷɔn3 | high |
| `龍門路溪.tsv` | 72 | 亂 | `lᵘɔn6` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | lʷɔn6 | high |
| `龍門路溪.tsv` | 106 | 傳 | `tsʰᵘɔn2` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | tsʰʷɔn2 | high |
| `龍門路溪.tsv` | 111 | 伴 | `pʰᵘɔn6` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | pʰʷɔn6 | high |
| `龍門路溪.tsv` | 160 | 全 | `tsʰᵘɔn2` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | tsʰʷɔn2 | high |
| `龍門路溪.tsv` | 176 | 冠 | `kᵘɔn1` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | kʷɔn1 | high |
| `龍門路溪.tsv` | 246 | 半 | `pᵘɔn5` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | pʷɔn5 | high |
| `龍門路溪.tsv` | 258 | 卵 | `lᵘɔn3` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | lʷɔn3 | high |
| `龍門路溪.tsv` | 259 | 卷 | `kᵘɔn3` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | kʷɔn3 | high |
| `龍門路溪.tsv` | 363 | 圈 | `hᵘɔn1` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | hʷɔn1 | high |
| `龍門路溪.tsv` | 485 | 孫 | `sᵘɔn1` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | sʷɔn1 | high |
| `龍門路溪.tsv` | 564 | 干 | `kᵘɔn1` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | kʷɔn1 | high |
| `龍門路溪.tsv` | 565 | 干 | `kᵘɔn5` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | kʷɔn5 | high |
| `龍門路溪.tsv` | 581 | 建 | `kᵘɔn5` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | kʷɔn5 | high |
| `龍門路溪.tsv` | 700 | 拳 | `kʰᵘɔn2` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | kʰʷɔn2 | high |
| `龍門路溪.tsv` | 715 | 損 | `sᵘɔn3` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | sʷɔn3 | high |
| `龍門路溪.tsv` | 717 | 換 | `ᵘɔn6` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | ʷɔn6 | high |
| `龍門路溪.tsv` | 738 | 搬 | `pᵘɔn1` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | pʷɔn1 | high |
| `龍門路溪.tsv` | 779 | 文 | `mᵘɔn2` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | mʷɔn2 | high |
| `龍門路溪.tsv` | 789 | 斷 | `tʰᵘɔn5` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | tʰʷɔn5 | high |
| `龍門路溪.tsv` | 790 | 斷 | `hᵘɔn5` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | hʷɔn5 | high |
| `龍門路溪.tsv` | 794 | 旋 | `tsʰᵘɔn2` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | tsʰʷɔn2 | high |
| `龍門路溪.tsv` | 800 | 旱 | `hᵘɔn6` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | hʷɔn6 | high |
| `龍門路溪.tsv` | 821 | 暖 | `nᵘɔn6` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | nʷɔn6 | high |
| `龍門路溪.tsv` | 822 | 暖 | `nᵘɔn1` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | nʷɔn1 | high |
| `龍門路溪.tsv` | 838 | 本 | `pᵘɔn3` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | pʷɔn3 | high |
| `龍門路溪.tsv` | 845 | 杆 | `kᵘɔn1` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | kʷɔn1 | high |
| `龍門路溪.tsv` | 850 | 村 | `tsʰᵘɔn1` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | tsʰʷɔn1 | high |
| `龍門路溪.tsv` | 915 | 棺 | `kᵘɔn1` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | kʷɔn1 | high |
| `龍門路溪.tsv` | 940 | 歡 | `fᵘɔn1` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | fʷɔn1 | high |
| `龍門路溪.tsv` | 965 | 汗 | `hᵘɔn6` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | hʷɔn6 | high |
| `龍門路溪.tsv` | 981 | 泉 | `tsʰᵘɔn2` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | tsʰʷɔn2 | high |
| `龍門路溪.tsv` | 1032 | 滿 | `mᵘɔn5` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | mʷɔn5 | high |
| `龍門路溪.tsv` | 1034 | 滿 | `mᵘɔn6` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | mʷɔn6 | high |
| `龍門路溪.tsv` | 1161 | 瘓 | `ᵘɔn6` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | ʷɔn6 | high |
| `龍門路溪.tsv` | 1180 | 盆 | `pʰᵘɔn2` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | pʰʷɔn2 | high |
| `龍門路溪.tsv` | 1187 | 盤 | `pʰᵘɔn2` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | pʰʷɔn2 | high |
| `龍門路溪.tsv` | 1213 | 短 | `tᵘɔn3` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | tʷɔn3 | high |
| `龍門路溪.tsv` | 1217 | 磚 | `tsᵘɔn1` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | tsʷɔn1 | high |
| `龍門路溪.tsv` | 1225 | 碗 | `ᵘɔn3` | U+1D58 MODIFIER LETTER SMALL U; BIPA labialisation is U+02B7 ʷ | ʷɔn3 | high |
| ... | | | | 20 more rows in the TSV | | |

### `sound_correspondence/aspiration_flip`

20 candidate(s) across 11 file(s).

| File | Line | Char | Raw cell | Evidence | Suggested fix | Confidence |
|---|---:|---|---|---|---|---|
| `上林澄泰.tsv` | 198 | 品 | `pin3` | MC surprisal 15.72 bits; peer surprisal 6.82 bits; 10 sister dialects attest, with 90% agreeing on pʰin3 (aspiration_flip). | Replace `pin3` with `pʰin3` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `乳源必背.tsv` | 1754 | 渣 | `tsʰa1` | MC surprisal 10.17 bits; peer surprisal 5.23 bits; 8 sister dialects attest, with 100% agreeing on tsa1 (aspiration_flip). | Replace `tsʰa1` with `tsa1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `乳源必背.tsv` | 2697 | 規 | `kʰui1` | MC surprisal 3.88 bits; peer surprisal 5.77 bits; 10 sister dialects attest, with 90% agreeing on kui1 (aspiration_flip). | Replace `kʰui1` with `kui1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `始興.tsv` | 250 | 刺 | `tsɿ5` | MC surprisal 11.21 bits; peer surprisal 5.28 bits; 10 sister dialects attest, with 90% agreeing on tsʰɿ5 (aspiration_flip). | Replace `tsɿ5` with `tsʰɿ5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `始興.tsv` | 2262 | 蔽 | `pʰi5` | MC surprisal 6.24 bits; peer surprisal 5.26 bits; 8 sister dialects attest, with 100% agreeing on pi5 (aspiration_flip). | Replace `pʰi5` with `pi5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `安遠.tsv` | 1184 | 址 | `tsʰɿ3` | MC surprisal 8.10 bits; peer surprisal 4.82 bits; 8 sister dialects attest, with 100% agreeing on tsɿ3 (aspiration_flip). | Replace `tsʰɿ3` with `tsɿ3` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `安遠.tsv` | 2112 | 枯 | `ku1` | MC surprisal 6.46 bits; peer surprisal 5.07 bits; 10 sister dialects attest, with 90% agreeing on kʰu1 (aspiration_flip). | Replace `ku1` with `kʰu1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `山口洋客家話.tsv` | 1007 | 拆 | `tsak7` | MC surprisal 4.94 bits; peer surprisal 5.40 bits; 8 sister dialects attest, with 100% agreeing on tsʰak7 (aspiration_flip). | Replace `tsak7` with `tsʰak7` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `平遠.tsv` | 1684 | 徒 | `tu2` | MC surprisal 7.07 bits; peer surprisal 5.26 bits; 9 sister dialects attest, with 100% agreeing on tʰu2 (aspiration_flip). | Replace `tu2` with `tʰu2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `平遠.tsv` | 4482 | 辭 | `tsɿ2` | MC surprisal 14.53 bits; peer surprisal 5.41 bits; 9 sister dialects attest, with 100% agreeing on tsʰɿ2 (aspiration_flip). | Replace `tsɿ2` with `tsʰɿ2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `惠州.tsv` | 1867 | 枯 | `ku1` | MC surprisal 6.55 bits; peer surprisal 5.06 bits; 8 sister dialects attest, with 100% agreeing on kʰu1 (aspiration_flip). | Replace `ku1` with `kʰu1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `揭西灰寨.tsv` | 738 | 孤 | `kʰu1` | MC surprisal 4.23 bits; peer surprisal 5.58 bits; 10 sister dialects attest, with 100% agreeing on ku1 (aspiration_flip). | Replace `kʰu1` with `ku1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `揭西灰寨.tsv` | 1618 | 派 | `pai5` | MC surprisal 7.32 bits; peer surprisal 5.28 bits; 10 sister dialects attest, with 90% agreeing on pʰai5 (aspiration_flip). | Replace `pai5` with `pʰai5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `揭西灰寨.tsv` | 2211 | 紫 | `tsʰɿ3` | MC surprisal 8.19 bits; peer surprisal 5.68 bits; 10 sister dialects attest, with 90% agreeing on tsɿ3 (aspiration_flip). | Replace `tsʰɿ3` with `tsɿ3` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `田林高龍.tsv` | 855 | 貼 | `tiap7` | MC surprisal 9.91 bits; peer surprisal 5.96 bits; 10 sister dialects attest, with 100% agreeing on tʰiap7 (aspiration_flip). | Replace `tiap7` with `tʰiap7` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `田林高龍.tsv` | 1015 | 龜 | `kʰui1` | MC surprisal 6.85 bits; peer surprisal 5.60 bits; 10 sister dialects attest, with 90% agreeing on kui1 (aspiration_flip). | Replace `kʰui1` with `kui1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `賓陽山口羅.tsv` | 176 | 叫 | `kʰiau5` | MC surprisal 6.37 bits; peer surprisal 5.61 bits; 10 sister dialects attest, with 90% agreeing on kiau5 (aspiration_flip). | Replace `kʰiau5` with `kiau5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `賓陽山口羅.tsv` | 245 | 天 | `tiɛn1` | MC surprisal 6.41 bits; peer surprisal 6.03 bits; 10 sister dialects attest, with 90% agreeing on tʰiɛn1 (aspiration_flip). | Replace `tiɛn1` with `tʰiɛn1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `賓陽山口羅.tsv` | 569 | 炭 | `tan5` | MC surprisal 4.90 bits; peer surprisal 6.85 bits; 10 sister dialects attest, with 100% agreeing on tʰan5 (aspiration_flip). | Replace `tan5` with `tʰan5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `龍川佗城.tsv` | 1112 | 彼 | `pʰi3` | MC surprisal 4.58 bits; peer surprisal 5.79 bits; 8 sister dialects attest, with 100% agreeing on pi3 (aspiration_flip). | Replace `pʰi3` with `pi3` (modal sister-dialect reflex); please verify against the published source before applying. | high |

### `sound_correspondence/coda_mismatch`

20 candidate(s) across 18 file(s).

| File | Line | Char | Raw cell | Evidence | Suggested fix | Confidence |
|---|---:|---|---|---|---|---|
| `乳源必背.tsv` | 1448 | 殺 | `saʔ7` | MC surprisal 4.29 bits; peer surprisal 3.78 bits; 10 sister dialects attest, with 100% agreeing on sat7 (coda_mismatch). | Replace `saʔ7` with `sat7` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `來賓高安.tsv` | 104 | 擊 | `kip7` | MC surprisal 11.81 bits; peer surprisal 5.75 bits; 10 sister dialects attest, with 90% agreeing on kit7 (coda_mismatch). | Replace `kip7` with `kit7` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `信宜新寶.tsv` | 3008 | 銜 | `han2` | MC surprisal 4.97 bits; peer surprisal 7.03 bits; 8 sister dialects attest, with 88% agreeing on ham2 (coda_mismatch). | Replace `han2` with `ham2` (modal sister-dialect reflex); please verify against the published source before applying. | medium |
| `北流共和.tsv` | 2628 | 胛 | `kam7` | MC surprisal 14.77 bits; peer surprisal 8.50 bits; 6 sister dialects attest, with 100% agreeing on kap7 (coda_mismatch). | Replace `kam7` with `kap7` (modal sister-dialect reflex); please verify against the published source before applying. | medium |
| `南靖磜頭.tsv` | 2049 | 米 | `miŋ3` | MC surprisal 13.61 bits; peer surprisal 8.60 bits; 10 sister dialects attest, with 100% agreeing on mi3 (coda_mismatch). | Replace `miŋ3` with `mi3` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `古晉河婆話.tsv` | 1961 | 蘭 | `lam2` | MC surprisal 5.57 bits; peer surprisal 3.34 bits; 10 sister dialects attest, with 90% agreeing on lan2 (coda_mismatch). | Replace `lam2` with `lan2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `定南.tsv` | 3521 | 釵 | `tsʰa1` | MC surprisal 5.23 bits; peer surprisal 7.25 bits; 6 sister dialects attest, with 100% agreeing on tsʰai1 (coda_mismatch). | Replace `tsʰa1` with `tsʰai1` (modal sister-dialect reflex); please verify against the published source before applying. | medium |
| `揭西.tsv` | 577 | 停 | `tʰim2` | MC surprisal 16.20 bits; peer surprisal 6.62 bits; 9 sister dialects attest, with 89% agreeing on tʰin2 (coda_mismatch). | Replace `tʰim2` with `tʰin2` (modal sister-dialect reflex); please verify against the published source before applying. | medium |
| `田林高龍.tsv` | 82 | 蘭 | `lam2` | MC surprisal 12.09 bits; peer surprisal 5.11 bits; 10 sister dialects attest, with 100% agreeing on lan2 (coda_mismatch). | Replace `lam2` with `lan2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `田林高龍.tsv` | 162 | 历 | `lip8` | MC surprisal 12.29 bits; peer surprisal 6.59 bits; 9 sister dialects attest, with 100% agreeing on lit8 (coda_mismatch). | Replace `lip8` with `lit8` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `田林高龍.tsv` | 726 | 經 | `kim1` | MC surprisal 14.30 bits; peer surprisal 5.66 bits; 10 sister dialects attest, with 100% agreeing on kin1 (coda_mismatch). | Replace `kim1` with `kin1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `羅城沖灣.tsv` | 982 | 尬 | `ka5` | MC surprisal 5.92 bits; peer surprisal 6.47 bits; 7 sister dialects attest, with 86% agreeing on kai5 (coda_mismatch). | Replace `ka5` with `kai5` (modal sister-dialect reflex); please verify against the published source before applying. | medium |
| `興寧.tsv` | 3107 | 販 | `faŋ5` | MC surprisal 6.26 bits; peer surprisal 5.56 bits; 8 sister dialects attest, with 100% agreeing on fan5 (coda_mismatch). | Replace `faŋ5` with `fan5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `虔南.tsv` | 1442 | 扳 | `paŋ1` | MC surprisal 14.16 bits; peer surprisal 7.39 bits; 9 sister dialects attest, with 100% agreeing on pan1 (coda_mismatch). | Replace `paŋ1` with `pan1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `象州石龍.tsv` | 2498 | 鏟 | `tsʰa3` | MC surprisal 17.71 bits; peer surprisal 10.02 bits; 9 sister dialects attest, with 89% agreeing on tsʰan3 (coda_mismatch). | Replace `tsʰa3` with `tsʰan3` (modal sister-dialect reflex); please verify against the published source before applying. | medium |
| `陽春元眼根.tsv` | 785 | 熬 | `ŋai2` | MC surprisal 10.37 bits; peer surprisal 6.63 bits; 7 sister dialects attest, with 86% agreeing on ŋau2 (coda_mismatch). | Replace `ŋai2` with `ŋau2` (modal sister-dialect reflex); please verify against the published source before applying. | medium |
| `馬山老那興.tsv` | 522 | 反 | `fam3` | MC surprisal 6.18 bits; peer surprisal 3.65 bits; 10 sister dialects attest, with 95% agreeing on fan3 (coda_mismatch). | Replace `fam3` with `fan3` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `龍南.tsv` | 409 | 拉 | `lai1` | MC surprisal 19.59 bits; peer surprisal 7.11 bits; 10 sister dialects attest, with 85% agreeing on la1 (coda_mismatch). | Replace `lai1` with `la1` (modal sister-dialect reflex); please verify against the published source before applying. | medium |
| `龍川.tsv` | 172 | 及 | `kʰit8` | MC surprisal 9.64 bits; peer surprisal 7.24 bits; 10 sister dialects attest, with 90% agreeing on kʰip8 (coda_mismatch). | Replace `kʰit8` with `kʰip8` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `龍門路溪.tsv` | 1570 | 衙 | `ŋai2` | MC surprisal 18.30 bits; peer surprisal 8.42 bits; 6 sister dialects attest, with 100% agreeing on ŋa2 (coda_mismatch). | Replace `ŋai2` with `ŋa2` (modal sister-dialect reflex); please verify against the published source before applying. | medium |

### `sound_correspondence/place_or_manner_mismatch`

20 candidate(s) across 17 file(s).

| File | Line | Char | Raw cell | Evidence | Suggested fix | Confidence |
|---|---:|---|---|---|---|---|
| `乳源必背.tsv` | 452 | 卿 | `tsʰin1` | MC surprisal 13.36 bits; peer surprisal 7.67 bits; 8 sister dialects attest, with 100% agreeing on kʰin1 (place_or_manner_mismatch). | Replace `tsʰin1` with `kʰin1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `五華.tsv` | 1886 | 楣 | `moi2` | MC surprisal 5.97 bits; peer surprisal 9.55 bits; 8 sister dialects attest, with 100% agreeing on mi2 (place_or_manner_mismatch). | Replace `moi2` with `mi2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `仁化長江.tsv` | 1783 | 爹 | `tɛ1` | MC surprisal 6.39 bits; peer surprisal 7.29 bits; 9 sister dialects attest, with 100% agreeing on tia1 (place_or_manner_mismatch). | Replace `tɛ1` with `tia1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `商州羅灣.tsv` | 2377 | 租 | `tsiu1` | MC surprisal 19.83 bits; peer surprisal 8.94 bits; 10 sister dialects attest, with 90% agreeing on tsu1 (place_or_manner_mismatch). | Replace `tsiu1` with `tsu1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `尋鄔.tsv` | 3003 | 酥 | `sɿ1` | MC surprisal 19.10 bits; peer surprisal 8.45 bits; 9 sister dialects attest, with 100% agreeing on su1 (place_or_manner_mismatch). | Replace `sɿ1` with `su1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `山口洋客家話.tsv` | 407 | 呆 | `kʰoi2` | MC surprisal 10.50 bits; peer surprisal 8.09 bits; 9 sister dialects attest, with 100% agreeing on ŋoi2 (place_or_manner_mismatch). | Replace `kʰoi2` with `ŋoi2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `平南國安.tsv` | 3619 | 騎 | `kʰɛ2` | MC surprisal 28.89 bits; peer surprisal 10.62 bits; 10 sister dialects attest, with 100% agreeing on kʰi2 (place_or_manner_mismatch). | Replace `kʰɛ2` with `kʰi2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `平遠.tsv` | 4607 | 酵 | `hau5` | MC surprisal 7.47 bits; peer surprisal 10.12 bits; 8 sister dialects attest, with 100% agreeing on kau5 (place_or_manner_mismatch). | Replace `hau5` with `kau5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `揭西.tsv` | 806 | 卯 | `meu1` | MC surprisal 14.03 bits; peer surprisal 7.26 bits; 8 sister dialects attest, with 100% agreeing on mau1 (place_or_manner_mismatch). | Replace `meu1` with `mau1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `永定.tsv` | 1962 | 眉 | `meŋ2` | MC surprisal 20.42 bits; peer surprisal 10.24 bits; 10 sister dialects attest, with 90% agreeing on mi2 (place_or_manner_mismatch). | Replace `meŋ2` with `mi2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `田林高龍.tsv` | 516 | 橘 | `kyt7` | MC surprisal 14.37 bits; peer surprisal 8.33 bits; 9 sister dialects attest, with 100% agreeing on kit7 (place_or_manner_mismatch). | Replace `kyt7` with `kit7` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `羅定泗綸.tsv` | 591 | 補 | `pɔ3` | MC surprisal 12.47 bits; peer surprisal 8.80 bits; 10 sister dialects attest, with 100% agreeing on pu3 (place_or_manner_mismatch). | Replace `pɔ3` with `pu3` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `蕉嶺.tsv` | 1230 | 扼 | `ok7` | MC surprisal 15.17 bits; peer surprisal 7.22 bits; 9 sister dialects attest, with 94% agreeing on ak7 (place_or_manner_mismatch). | Replace `ok7` with `ak7` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `蕉嶺.tsv` | 2123 | 祭 | `ki5` | MC surprisal 13.73 bits; peer surprisal 9.23 bits; 10 sister dialects attest, with 100% agreeing on tsi5 (place_or_manner_mismatch). | Replace `ki5` with `tsi5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `象州石龍.tsv` | 69 | 五 | `n̩3` | MC surprisal 10.67 bits; peer surprisal 7.17 bits; 10 sister dialects attest, with 90% agreeing on ŋ̍3 (place_or_manner_mismatch). | Replace `n̩3` with `ŋ̍3` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `雷州大家.tsv` | 2344 | 盼 | `pʰuŋ5` | MC surprisal 8.60 bits; peer surprisal 7.70 bits; 8 sister dialects attest, with 100% agreeing on pʰan5 (place_or_manner_mismatch). | Replace `pʰuŋ5` with `pʰan5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `靈山舊州.tsv` | 676 | 含 | `hɐm2` | MC surprisal 14.80 bits; peer surprisal 7.55 bits; 10 sister dialects attest, with 90% agreeing on ham2 (place_or_manner_mismatch). | Replace `hɐm2` with `ham2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `龍川佗城.tsv` | 1153 | 怯 | `kʰiɔk7` | MC surprisal 16.79 bits; peer surprisal 8.10 bits; 8 sister dialects attest, with 100% agreeing on kʰiap7 (place_or_manner_mismatch). | Replace `kʰiɔk7` with `kʰiap7` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `龍川佗城.tsv` | 2360 | 箍 | `kʰɛu1` | MC surprisal 26.65 bits; peer surprisal 7.01 bits; 9 sister dialects attest, with 94% agreeing on kʰu1 (place_or_manner_mismatch). | Replace `kʰɛu1` with `kʰu1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `龍川佗城.tsv` | 2719 | 菩 | `pʰɔ2` | MC surprisal 4.99 bits; peer surprisal 9.62 bits; 8 sister dialects attest, with 100% agreeing on pʰu2 (place_or_manner_mismatch). | Replace `pʰɔ2` with `pʰu2` (modal sister-dialect reflex); please verify against the published source before applying. | high |

### `sound_correspondence/row_shift_or_homograph_glitched`

20 candidate(s) across 19 file(s).

| File | Line | Char | Raw cell | Evidence | Suggested fix | Confidence |
|---|---:|---|---|---|---|---|
| `上猶社溪.tsv` | 3060 | 蟆 | `mo1` | MC surprisal 18.39 bits; peer surprisal 13.00 bits; 8 sister dialects attest, with 100% agreeing on ma2 (row_shift_or_homograph_glitched). | Replace `mo1` with `ma2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `乳源必背.tsv` | 830 | 寄 | `tʃʰi2` | MC surprisal 14.53 bits; peer surprisal 12.01 bits; 9 sister dialects attest, with 100% agreeing on ki5 (row_shift_or_homograph_glitched). | Replace `tʃʰi2` with `ki5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `乳源必背.tsv` | 1032 | 微 | `fei1` | MC surprisal 21.79 bits; peer surprisal 15.86 bits; 8 sister dialects attest, with 94% agreeing on mi2 (row_shift_or_homograph_glitched). | Replace `fei1` with `mi2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `五華橫陂.tsv` | 2942 | 諧 | `ai5` | MC surprisal 17.48 bits; peer surprisal 14.86 bits; 8 sister dialects attest, with 94% agreeing on hai2 (row_shift_or_homograph_glitched). | Replace `ai5` with `hai2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `南雄鄧坊.tsv` | 1262 | 提 | `tʰia5` | MC surprisal 26.73 bits; peer surprisal 12.98 bits; 8 sister dialects attest, with 100% agreeing on tʰi2 (row_shift_or_homograph_glitched). | Replace `tʰia5` with `tʰi2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `古晉河婆話.tsv` | 740 | 怕 | `kiaŋ1` | MC surprisal 31.33 bits; peer surprisal 21.35 bits; 8 sister dialects attest, with 100% agreeing on pʰa5 (row_shift_or_homograph_glitched). | Replace `kiaŋ1` with `pʰa5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `大埔百候.tsv` | 1156 | 懷 | `kʰui2` | MC surprisal 18.10 bits; peer surprisal 11.89 bits; 10 sister dialects attest, with 90% agreeing on fai2 (row_shift_or_homograph_glitched). | Replace `kʰui2` with `fai2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `安吉郎村.tsv` | 1876 | 爹 | `ta10` | MC surprisal 11.77 bits; peer surprisal 15.34 bits; 8 sister dialects attest, with 94% agreeing on tia1 (row_shift_or_homograph_glitched). | Replace `ta10` with `tia1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `寧都洛口.tsv` | 1394 | 拿 | `nak7` | MC surprisal 24.99 bits; peer surprisal 14.03 bits; 8 sister dialects attest, with 94% agreeing on na1 (row_shift_or_homograph_glitched). | Replace `nak7` with `na1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `平遠.tsv` | 5073 | 鼓 | `sɿ5` | MC surprisal 24.72 bits; peer surprisal 17.36 bits; 8 sister dialects attest, with 100% agreeing on ku3 (row_shift_or_homograph_glitched). | Replace `sɿ5` with `ku3` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `成都龍潭.tsv` | 588 | 埋 | `nai1` | MC surprisal 15.85 bits; peer surprisal 14.82 bits; 10 sister dialects attest, with 100% agreeing on mai2 (row_shift_or_homograph_glitched). | Replace `nai1` with `mai2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `新豐.tsv` | 2363 | 筋 | `kiɔŋ3` | MC surprisal 27.40 bits; peer surprisal 13.82 bits; 10 sister dialects attest, with 100% agreeing on kin1 (row_shift_or_homograph_glitched). | Replace `kiɔŋ3` with `kin1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `柳城中回.tsv` | 2403 | 渣 | `tsɔ3` | MC surprisal 24.19 bits; peer surprisal 12.02 bits; 8 sister dialects attest, with 100% agreeing on tsa1 (row_shift_or_homograph_glitched). | Replace `tsɔ3` with `tsa1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `泰順司前.tsv` | 1202 | 椅 | `ie2` | MC surprisal 13.24 bits; peer surprisal 12.16 bits; 8 sister dialects attest, with 100% agreeing on i3 (row_shift_or_homograph_glitched). | Replace `ie2` with `i3` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `石城屏山.tsv` | 2524 | 灣 | `lu2` | MC surprisal 31.63 bits; peer surprisal 24.18 bits; 10 sister dialects attest, with 90% agreeing on van1 (row_shift_or_homograph_glitched). | Replace `lu2` with `van1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `羅城沖灣.tsv` | 3340 | 駕 | `tɕia2` | MC surprisal 11.45 bits; peer surprisal 14.35 bits; 8 sister dialects attest, with 100% agreeing on ka5 (row_shift_or_homograph_glitched). | Replace `tɕia2` with `ka5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `象州石龍.tsv` | 2723 | 鸚 | `vu3` | MC surprisal 22.86 bits; peer surprisal 16.74 bits; 8 sister dialects attest, with 100% agreeing on in1 (row_shift_or_homograph_glitched). | Replace `vu3` with `in1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `贛縣梅林.tsv` | 482 | 批 | `piɛ3` | MC surprisal 26.08 bits; peer surprisal 14.97 bits; 10 sister dialects attest, with 90% agreeing on pʰi1 (row_shift_or_homograph_glitched). | Replace `piɛ3` with `pʰi1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `贛縣楊梅.tsv` | 358 | 子 | `ne5` | MC surprisal 21.88 bits; peer surprisal 20.50 bits; 9 sister dialects attest, with 100% agreeing on tsɿ3 (row_shift_or_homograph_glitched). | Replace `ne5` with `tsɿ3` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `金華大坑.tsv` | 2732 | 鼻 | `pʰeiʔ8` | MC surprisal 30.61 bits; peer surprisal 11.19 bits; 10 sister dialects attest, with 95% agreeing on pʰi6 (row_shift_or_homograph_glitched). | Replace `pʰeiʔ8` with `pʰi6` (modal sister-dialect reflex); please verify against the published source before applying. | high |

### `sound_correspondence/tone_digit_error`

20 candidate(s) across 16 file(s).

| File | Line | Char | Raw cell | Evidence | Suggested fix | Confidence |
|---|---:|---|---|---|---|---|
| `仁化長江.tsv` | 477 | 努 | `nu2` | MC surprisal 7.01 bits; peer surprisal 6.05 bits; 8 sister dialects attest, with 100% agreeing on nu3 (tone_digit_error). | Replace `nu2` with `nu3` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `南雄.tsv` | 754 | 牌 | `pʰai6` | MC surprisal 21.35 bits; peer surprisal 12.65 bits; 10 sister dialects attest, with 90% agreeing on pʰai2 (tone_digit_error). | Replace `pʰai6` with `pʰai2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `博羅.tsv` | 3170 | 蚊 | `mun9` | MC surprisal 7.51 bits; peer surprisal 9.78 bits; 8 sister dialects attest, with 94% agreeing on mun1 (tone_digit_error). | Replace `mun9` with `mun1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `博羅郭前.tsv` | 350 | 卒 | `tsut8` | MC surprisal 6.27 bits; peer surprisal 6.12 bits; 8 sister dialects attest, with 100% agreeing on tsut7 (tone_digit_error). | Replace `tsut8` with `tsut7` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `博羅郭前.tsv` | 2469 | 鴨 | `ap8` | MC surprisal 7.39 bits; peer surprisal 7.73 bits; 10 sister dialects attest, with 90% agreeing on ap7 (tone_digit_error). | Replace `ap8` with `ap7` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `商州羅灣.tsv` | 385 | 副 | `fu8` | MC surprisal 5.82 bits; peer surprisal 7.04 bits; 9 sister dialects attest, with 100% agreeing on fu5 (tone_digit_error). | Replace `fu8` with `fu5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `商州羅灣.tsv` | 917 | 富 | `fu8` | MC surprisal 11.49 bits; peer surprisal 7.04 bits; 10 sister dialects attest, with 100% agreeing on fu5 (tone_digit_error). | Replace `fu8` with `fu5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `商州羅灣.tsv` | 1903 | 派 | `pʰai2` | MC surprisal 10.24 bits; peer surprisal 6.50 bits; 9 sister dialects attest, with 94% agreeing on pʰai5 (tone_digit_error). | Replace `pʰai2` with `pʰai5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `大埔百候.tsv` | 2294 | 跑 | `pʰau5` | MC surprisal 14.51 bits; peer surprisal 5.94 bits; 9 sister dialects attest, with 100% agreeing on pʰau1 (tone_digit_error). | Replace `pʰau5` with `pʰau1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `寧都洛口.tsv` | 2526 | 翻 | `fan2` | MC surprisal 6.71 bits; peer surprisal 6.76 bits; 10 sister dialects attest, with 90% agreeing on fan1 (tone_digit_error). | Replace `fan2` with `fan1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `揭西.tsv` | 2820 | 祈 | `kʰi3` | MC surprisal 8.02 bits; peer surprisal 5.89 bits; 10 sister dialects attest, with 100% agreeing on kʰi2 (tone_digit_error). | Replace `kʰi3` with `kʰi2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `深圳橫崗.tsv` | 2121 | 矮 | `ai2` | MC surprisal 6.24 bits; peer surprisal 7.20 bits; 10 sister dialects attest, with 100% agreeing on ai3 (tone_digit_error). | Replace `ai2` with `ai3` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `瀏陽小河.tsv` | 1151 | 替 | `tʰi2` | MC surprisal 7.17 bits; peer surprisal 7.35 bits; 9 sister dialects attest, with 94% agreeing on tʰi5 (tone_digit_error). | Replace `tʰi2` with `tʰi5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `興寧.tsv` | 2692 | 臍 | `tsʰi3` | MC surprisal 7.85 bits; peer surprisal 6.55 bits; 9 sister dialects attest, with 100% agreeing on tsʰi2 (tone_digit_error). | Replace `tsʰi3` with `tsʰi2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `萬載株山.tsv` | 561 | 派 | `pʰai2` | MC surprisal 6.10 bits; peer surprisal 7.27 bits; 10 sister dialects attest, with 90% agreeing on pʰai5 (tone_digit_error). | Replace `pʰai2` with `pʰai5` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `蒙山程村.tsv` | 1863 | 蘋 | `pʰin3` | MC surprisal 9.14 bits; peer surprisal 6.47 bits; 8 sister dialects attest, with 100% agreeing on pʰin2 (tone_digit_error). | Replace `pʰin3` with `pʰin2` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `西昌石壩.tsv` | 34 | 買 | `mai2` | MC surprisal 7.80 bits; peer surprisal 6.57 bits; 10 sister dialects attest, with 90% agreeing on mai1 (tone_digit_error). | Replace `mai2` with `mai1` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `金華珊瑚.tsv` | 298 | 以 | `i7` | MC surprisal 6.16 bits; peer surprisal 6.98 bits; 9 sister dialects attest, with 94% agreeing on i3 (tone_digit_error). | Replace `i7` with `i3` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `金華珊瑚.tsv` | 877 | 已 | `i7` | MC surprisal 6.16 bits; peer surprisal 7.03 bits; 8 sister dialects attest, with 100% agreeing on i3 (tone_digit_error). | Replace `i7` with `i3` (modal sister-dialect reflex); please verify against the published source before applying. | high |
| `龍南.tsv` | 160 | 廳 | `tʰiaŋ6` | MC surprisal 10.38 bits; peer surprisal 6.53 bits; 10 sister dialects attest, with 95% agreeing on tʰiaŋ1 (tone_digit_error). | Replace `tʰiaŋ6` with `tʰiaŋ1` (modal sister-dialect reflex); please verify against the published source before applying. | high |

### `variant_notation/tilde_variant`

1 candidate(s) across 1 file(s).

| File | Line | Char | Raw cell | Evidence | Suggested fix | Confidence |
|---|---:|---|---|---|---|---|
| `上杭梨嶺.tsv` | 586 | 無 | `ŋ6~əŋ6` | raw cell packs two variants with '~'; expected '/' or separate rows | ŋ6/əŋ6 | high |

## Per-file index

| File | Candidates | Bug classes |
|---|---:|---|
| `連城姑田.tsv` | 1 | ipa_corruption/invisible_space |
| `興國.tsv` | 10 | ipa_corruption/macron_for_nasal |
| `興國茶園.tsv` | 9 | ipa_corruption/macron_for_nasal |
| `宜章新田.tsv` | 3 | ipa_corruption/misplaced_combining_dot |
| `古晉河婆話.tsv` | 3 | ipa_corruption/orphan_ring_above, sound_correspondence/coda_mismatch, sound_correspondence/row_shift_or_homograph_glitched |
| `汝城延壽.tsv` | 3 | ipa_corruption/orphan_ring_above |
| `南雄.tsv` | 2 | ipa_corruption/stray_paren, sound_correspondence/tone_digit_error |
| `龍門路溪.tsv` | 61 | nonstandard_modifier/superscript_u, sound_correspondence/coda_mismatch |
| `上林澄泰.tsv` | 1 | sound_correspondence/aspiration_flip |
| `乳源必背.tsv` | 6 | sound_correspondence/aspiration_flip, sound_correspondence/coda_mismatch, sound_correspondence/place_or_manner_mismatch, sound_correspondence/row_shift_or_homograph_glitched |
| `始興.tsv` | 2 | sound_correspondence/aspiration_flip |
| `安遠.tsv` | 2 | sound_correspondence/aspiration_flip |
| `山口洋客家話.tsv` | 2 | sound_correspondence/aspiration_flip, sound_correspondence/place_or_manner_mismatch |
| `平遠.tsv` | 4 | sound_correspondence/aspiration_flip, sound_correspondence/place_or_manner_mismatch, sound_correspondence/row_shift_or_homograph_glitched |
| `惠州.tsv` | 1 | sound_correspondence/aspiration_flip |
| `揭西灰寨.tsv` | 3 | sound_correspondence/aspiration_flip |
| `田林高龍.tsv` | 6 | sound_correspondence/aspiration_flip, sound_correspondence/coda_mismatch, sound_correspondence/place_or_manner_mismatch |
| `賓陽山口羅.tsv` | 3 | sound_correspondence/aspiration_flip |
| `龍川佗城.tsv` | 4 | sound_correspondence/aspiration_flip, sound_correspondence/place_or_manner_mismatch |
| `來賓高安.tsv` | 1 | sound_correspondence/coda_mismatch |
| `信宜新寶.tsv` | 1 | sound_correspondence/coda_mismatch |
| `北流共和.tsv` | 1 | sound_correspondence/coda_mismatch |
| `南靖磜頭.tsv` | 1 | sound_correspondence/coda_mismatch |
| `定南.tsv` | 1 | sound_correspondence/coda_mismatch |
| `揭西.tsv` | 3 | sound_correspondence/coda_mismatch, sound_correspondence/place_or_manner_mismatch, sound_correspondence/tone_digit_error |
| `羅城沖灣.tsv` | 2 | sound_correspondence/coda_mismatch, sound_correspondence/row_shift_or_homograph_glitched |
| `興寧.tsv` | 2 | sound_correspondence/coda_mismatch, sound_correspondence/tone_digit_error |
| `虔南.tsv` | 1 | sound_correspondence/coda_mismatch |
| `象州石龍.tsv` | 3 | sound_correspondence/coda_mismatch, sound_correspondence/place_or_manner_mismatch, sound_correspondence/row_shift_or_homograph_glitched |
| `陽春元眼根.tsv` | 1 | sound_correspondence/coda_mismatch |
| `馬山老那興.tsv` | 1 | sound_correspondence/coda_mismatch |
| `龍南.tsv` | 2 | sound_correspondence/coda_mismatch, sound_correspondence/tone_digit_error |
| `龍川.tsv` | 1 | sound_correspondence/coda_mismatch |
| `五華.tsv` | 1 | sound_correspondence/place_or_manner_mismatch |
| `仁化長江.tsv` | 2 | sound_correspondence/place_or_manner_mismatch, sound_correspondence/tone_digit_error |
| `商州羅灣.tsv` | 4 | sound_correspondence/place_or_manner_mismatch, sound_correspondence/tone_digit_error |
| `尋鄔.tsv` | 1 | sound_correspondence/place_or_manner_mismatch |
| `平南國安.tsv` | 1 | sound_correspondence/place_or_manner_mismatch |
| `永定.tsv` | 1 | sound_correspondence/place_or_manner_mismatch |
| `羅定泗綸.tsv` | 1 | sound_correspondence/place_or_manner_mismatch |
| `蕉嶺.tsv` | 2 | sound_correspondence/place_or_manner_mismatch |
| `雷州大家.tsv` | 1 | sound_correspondence/place_or_manner_mismatch |
| `靈山舊州.tsv` | 1 | sound_correspondence/place_or_manner_mismatch |
| `上猶社溪.tsv` | 1 | sound_correspondence/row_shift_or_homograph_glitched |
| `五華橫陂.tsv` | 1 | sound_correspondence/row_shift_or_homograph_glitched |
| `南雄鄧坊.tsv` | 1 | sound_correspondence/row_shift_or_homograph_glitched |
| `大埔百候.tsv` | 2 | sound_correspondence/row_shift_or_homograph_glitched, sound_correspondence/tone_digit_error |
| `安吉郎村.tsv` | 1 | sound_correspondence/row_shift_or_homograph_glitched |
| `寧都洛口.tsv` | 2 | sound_correspondence/row_shift_or_homograph_glitched, sound_correspondence/tone_digit_error |
| `成都龍潭.tsv` | 1 | sound_correspondence/row_shift_or_homograph_glitched |
| `新豐.tsv` | 1 | sound_correspondence/row_shift_or_homograph_glitched |
| `柳城中回.tsv` | 1 | sound_correspondence/row_shift_or_homograph_glitched |
| `泰順司前.tsv` | 1 | sound_correspondence/row_shift_or_homograph_glitched |
| `石城屏山.tsv` | 1 | sound_correspondence/row_shift_or_homograph_glitched |
| `贛縣梅林.tsv` | 1 | sound_correspondence/row_shift_or_homograph_glitched |
| `贛縣楊梅.tsv` | 1 | sound_correspondence/row_shift_or_homograph_glitched |
| `金華大坑.tsv` | 1 | sound_correspondence/row_shift_or_homograph_glitched |
| `博羅.tsv` | 1 | sound_correspondence/tone_digit_error |
| `博羅郭前.tsv` | 2 | sound_correspondence/tone_digit_error |
| `深圳橫崗.tsv` | 1 | sound_correspondence/tone_digit_error |
| `瀏陽小河.tsv` | 1 | sound_correspondence/tone_digit_error |
| `萬載株山.tsv` | 1 | sound_correspondence/tone_digit_error |
| `蒙山程村.tsv` | 1 | sound_correspondence/tone_digit_error |
| `西昌石壩.tsv` | 1 | sound_correspondence/tone_digit_error |
| `金華珊瑚.tsv` | 2 | sound_correspondence/tone_digit_error |
| `上杭梨嶺.tsv` | 1 | variant_notation/tilde_variant |

## Suggested workflow

1. Apply mechanical fixes (`ipa_corruption`, `nonstandard_modifier`, `variant_notation`) first; they are low-risk and independently checkable.
2. Review `sound_correspondence` rows against the cited source and a second sister variety before changing a reading.
3. For polyphonic characters, keep all readings and add the corrected form as an additional reading rather than overwriting.

## Reproducibility

Generated by E4 `run_e4_surprisal.py` (seed 42). All output rows satisfy `line_verified == True`; see `mcpdict_qa_verified_pr.tsv` for the machine-readable table.
