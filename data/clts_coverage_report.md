# CLTS/BIPA Coverage Report — WP1 Phase B (W2)

Deterministic IPA → CLTS/BIPA normalization over **all** rows of
`hakka.sqlite3` (`char_readings`).

## 1. Validation basis

- CLTS catalog: `.cache/clts` (pyclts BIPA, 1193 catalog sounds).
- Every emitted token is validated with `pyclts` against class `Consonant` or `Vowel`; `Diphthong` input is decomposed into atomic vowels for unambiguous 5-slot decomposition.
- Tone classification is completely decoupled from segmental parsing: the trailing `([0-9]+[a-z]?)` token is looked up in the dialect's `tones_json`; no tone digit ever enters `clts_bipa`.

## 2. Headline coverage

- Rows normalized: **706,724**
- Distinct raw IPA strings: **31,586**
- Dialects: **229**
- Dirty rows: **62** (0.0088%)
- Rows with zero unknown BIPA segments: **706,724** (100.0000%)
- Clean-row coverage: **100.0000%** (target 100.0% on non-dirty rows)
- Segmental tokens emitted: **1,998,316**
- Distinct BIPA segment types: **147**

## 3. Coverage by tier

| tier | rows | dirty | multisyllable | uncovered | coverage | clean coverage | tokens |
|---|---:|---:|---:|---:|---:|---:|---:|
| core | 66,595 | 0 | 0 | 0 | 100.0000% | 100.0000% | 189,369 |
| mcpdict | 605,097 | 59 | 0 | 0 | 100.0000% | 100.0000% | 1,708,684 |
| standard | 12,528 | 0 | 0 | 0 | 100.0000% | 100.0000% | 35,973 |
| taiwan | 22,504 | 3 | 3 | 0 | 100.0000% | 100.0000% | 64,290 |

## 4. Complete inventory of emitted BIPA segments

| # | segment | CLTS class | occurrences |
|---:|---|---|---:|
| 1 | `i` | Vowel | 304,351 |
| 2 | `u` | Vowel | 188,391 |
| 3 | `a` | Vowel | 165,914 |
| 4 | `ŋ` | Consonant | 132,240 |
| 5 | `n` | Consonant | 128,942 |
| 6 | `k` | Consonant | 84,381 |
| 7 | `o` | Vowel | 69,473 |
| 8 | `t` | Consonant | 62,260 |
| 9 | `ɔ` | Vowel | 58,528 |
| 10 | `e` | Vowel | 58,218 |
| 11 | `s` | Consonant | 51,980 |
| 12 | `m` | Consonant | 49,117 |
| 13 | `tsʰ` | Consonant | 48,754 |
| 14 | `l` | Consonant | 47,945 |
| 15 | `ts` | Consonant | 43,311 |
| 16 | `tʰ` | Consonant | 40,307 |
| 17 | `p` | Consonant | 39,139 |
| 18 | `kʰ` | Consonant | 34,204 |
| 19 | `f` | Consonant | 32,905 |
| 20 | `ə` | Vowel | 32,855 |
| 21 | `pʰ` | Consonant | 32,171 |
| 22 | `ɛ` | Vowel | 30,589 |
| 23 | `ʔ` | Consonant | 28,269 |
| 24 | `h` | Consonant | 23,934 |
| 25 | `v` | Consonant | 16,250 |
| 26 | `tɕ` | Consonant | 15,163 |
| 27 | `ɕ` | Consonant | 14,496 |
| 28 | `ɿ` | Vowel | 13,809 |
| 29 | `tɕʰ` | Consonant | 13,635 |
| 30 | `y` | Vowel | 10,945 |
| 31 | `ʃ` | Consonant | 10,477 |
| 32 | `tʃ` | Consonant | 9,812 |
| 33 | `tʃʰ` | Consonant | 9,497 |
| 34 | `ã` | Vowel | 6,870 |
| 35 | `ɑ` | Vowel | 6,528 |
| 36 | `ȵ` | Consonant | 6,478 |
| 37 | `æ` | Vowel | 5,253 |
| 38 | `x` | Consonant | 5,107 |
| 39 | `ẽ` | Vowel | 4,752 |
| 40 | `ɯ` | Vowel | 4,000 |
| 41 | `ɤ` | Vowel | 3,839 |
| 42 | `ɔ̃` | Vowel | 3,688 |
| 43 | `ɛ̃` | Vowel | 3,194 |
| 44 | `ɬ` | Consonant | 2,942 |
| 45 | `ʒ` | Consonant | 2,707 |
| 46 | `ɐ` | Vowel | 2,602 |
| 47 | `j` | Consonant | 2,341 |
| 48 | `ɒ` | Vowel | 1,963 |
| 49 | `ʂ` | Consonant | 1,872 |
| 50 | `ʅ` | Vowel | 1,819 |
| 51 | `ʈʂ` | Consonant | 1,808 |
| 52 | `ĩ` | Vowel | 1,720 |
| 53 | `ɑ̟` | Vowel | 1,316 |
| 54 | `ʈʂʰ` | Consonant | 1,306 |
| 55 | `ø` | Vowel | 1,249 |
| 56 | `ɲ` | Consonant | 1,241 |
| 57 | `ʉ` | Vowel | 1,134 |
| 58 | `ʌ` | Vowel | 1,085 |
| 59 | `z` | Consonant | 1,036 |
| 60 | `ŋ̍` | Consonant | 1,001 |
| 61 | `e̞` | Vowel | 999 |
| 62 | `θ` | Consonant | 890 |
| 63 | `ũ` | Vowel | 825 |
| 64 | `ɪ` | Vowel | 752 |
| 65 | `œ` | Vowel | 711 |
| 66 | `ʐ` | Consonant | 699 |
| 67 | `aː` | Vowel | 698 |
| 68 | `b` | Consonant | 693 |
| 69 | `ʯ` | Vowel | 648 |
| 70 | `ɪ̃` | Vowel | 597 |
| 71 | `ɨ` | Vowel | 583 |
| 72 | `ɡ` | Consonant | 507 |
| 73 | `w` | Consonant | 494 |
| 74 | `ɜ` | Vowel | 412 |
| 75 | `m̩` | Consonant | 387 |
| 76 | `ɵ` | Vowel | 383 |
| 77 | `ç` | Consonant | 365 |
| 78 | `õ` | Vowel | 361 |
| 79 | `v̩` | Consonant | 360 |
| 80 | `ʋ` | Consonant | 354 |
| 81 | `ɐ̃` | Vowel | 337 |
| 82 | `ɸ` | Consonant | 307 |
| 83 | `ə̃` | Vowel | 290 |
| 84 | `ʮ` | Vowel | 257 |
| 85 | `ɒ̃` | Vowel | 236 |
| 86 | `ʑ` | Consonant | 223 |
| 87 | `ɵˑ` | Vowel | 220 |
| 88 | `ȶ` | Consonant | 216 |
| 89 | `c` | Consonant | 212 |
| 90 | `ẽ̞` | Vowel | 200 |
| 91 | `ɦ` | Consonant | 174 |
| 92 | `ȶʰ` | Consonant | 170 |
| 93 | `æ̃` | Vowel | 170 |
| 94 | `ɳ` | Consonant | 148 |
| 95 | `ɹ` | Consonant | 147 |
| 96 | `n̩` | Consonant | 144 |
| 97 | `ʋ̩` | Consonant | 141 |
| 98 | `ʊ` | Vowel | 135 |
| 99 | `ɹʰ` | Consonant | 134 |
| 100 | `cʰ` | Consonant | 133 |
| 101 | `eˀ` | Vowel | 130 |
| 102 | `ɘ` | Vowel | 127 |
| 103 | `d` | Consonant | 124 |
| 104 | `e̯` | Vowel | 120 |
| 105 | `ɜ̃` | Vowel | 97 |
| 106 | `uˀ` | Vowel | 74 |
| 107 | `kʷ` | Consonant | 72 |
| 108 | `əˀ` | Vowel | 67 |
| 109 | `ɐˀ` | Vowel | 60 |
| 110 | `ɑ̃` | Vowel | 53 |
| 111 | `ə˞` | Vowel | 51 |
| 112 | `oˀ` | Vowel | 48 |
| 113 | `ɤ̃` | Vowel | 47 |
| 114 | `ɛˀ` | Vowel | 44 |
| 115 | `kʰʷ` | Consonant | 35 |
| 116 | `uː` | Vowel | 35 |
| 117 | `vʰ` | Consonant | 34 |
| 118 | `dz` | Consonant | 34 |
| 119 | `iˀ` | Vowel | 33 |
| 120 | `y̜` | Vowel | 32 |
| 121 | `ỹ` | Vowel | 31 |
| 122 | `ȵ̍` | Consonant | 20 |
| 123 | `aˀ` | Vowel | 18 |
| 124 | `ɤˀ` | Vowel | 16 |
| 125 | `ɟ` | Consonant | 8 |
| 126 | `ɯ̃` | Vowel | 8 |
| 127 | `ɜˀ` | Vowel | 7 |
| 128 | `yˀ` | Vowel | 7 |
| 129 | `tsʰʷ` | Consonant | 7 |
| 130 | `sʷ` | Consonant | 7 |
| 131 | `hʷ` | Consonant | 6 |
| 132 | `ɔː` | Vowel | 6 |
| 133 | `mʷ` | Consonant | 6 |
| 134 | `pʷ` | Consonant | 4 |
| 135 | `pʰʷ` | Consonant | 3 |
| 136 | `r` | Consonant | 3 |
| 137 | `tsʷ` | Consonant | 3 |
| 138 | `lʷ` | Consonant | 2 |
| 139 | `l̩` | Consonant | 2 |
| 140 | `ʰʔ` | Consonant | 2 |
| 141 | `nʷ` | Consonant | 2 |
| 142 | `tʰʷ` | Consonant | 1 |
| 143 | `fʷ` | Consonant | 1 |
| 144 | `ŋʷ` | Consonant | 1 |
| 145 | `tʷ` | Consonant | 1 |
| 146 | `ŋ̥` | Consonant | 1 |
| 147 | `sʰ` | Consonant | 1 |

## 5. Remaining unparsed / unknown segments

**None.** Every segmental character in the corpus was resolved to a valid CLTS `Consonant` or `Vowel`; all dirty artifacts were handled by explicit, logged rules (see `dirty_rows.tsv`).

## 6. Dialect-conditioned non-contrastive mergers

The broad track (`clts_broad`) neutralizes `x → h`, `ʋ → v`, `ɑ → a` *only* when the dialect does not contrast both symbols. `ɔ/o` is reported but never merged (spec §4). The token-level changes below are the actual differences between `clts_bipa` and `clts_broad`.

| change | token occurrences |
|---|---:|
| `ȵ → ɲ` | 6,478 |
| `x → h` | 4,861 |
| `ɑ → a` | 1,325 |
| `ɑ̟ → a` | 1,316 |
| `e̞ → e` | 999 |
| `ɵˑ → ɵː` | 220 |
| `ȶ → c` | 216 |
| `ẽ̞ → ẽ` | 200 |
| `ȶʰ → cʰ` | 170 |
| `ʋ → v` | 122 |
| `ȵ̍ → ɲ̍` | 20 |

| dialect | tier | x | h | x/h | ʋ | v | ʋ/v | ɑ | a | ɑ/a | ɔ | o | ɔ/o (never merged) |
|---|---|:-:|:-:|---|---|:-:|:-:|---|---|---|---|:-:|:-:|---|
| changting | core | · | ✓ | only h | · | ✓ | only v | ✓ | · | ɑ→a | ✓ | ✓ | contrast |
| dabu-baihou | core | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| hongkong-newterritories | core | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| huidong-daling | core | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| huiyang | standard | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| huiyang-1987 | core | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| huiyang-danshui | core | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:1860新安 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | · | ✓ | only o |
| mcp:1900梅惠 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:1919汀州 | mcpdict | · | ✓ | only h | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:1926綜合 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:上杭 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:上杭古田 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:上杭梨嶺 | mcpdict | · | ✓ | only h | ✓ | ✓ | contrast | · | ✓ | only a | · | ✓ | only o |
| mcp:上杭藍溪 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:上林澄泰 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:上猶社溪 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:上猶群英 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:上猶雙溪 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:乳源必背 | mcpdict | ✓ | · | x→h | · | · | neither | ✓ | ✓ | contrast | · | ✓ | only o |
| mcp:五華 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:五華橫陂 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:五華華城 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:井岡山黃坳 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:亞庇客家話 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:仁化聞韶 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:仁化長江 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:來賓高安 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:來賓鳳凰 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:信宜新寶 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:信豐大橋 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:修水黃沙橋 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:儀隴馬鞍 | mcpdict | ✓ | · | x→h | · | · | neither | · | ✓ | only a | · | ✓ | only o |
| mcp:儋州南豐 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:北流共和 | mcpdict | ✓ | · | x→h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:南寧連塘坡 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | · | ✓ | only o |
| mcp:南康 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:南康唐江 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:南康鏡垻 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:南雄 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:南雄珠璣巷 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:南雄鄧坊 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:南靖磜頭 | mcpdict | ✓ | · | x→h | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:博羅 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:博羅郭前 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:古晉河婆話 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | · | ✓ | only o |
| mcp:商州羅灣 | mcpdict | · | ✓ | only h | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:大埔百候 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:大庾 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:大庾同心 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:奉新澡溪 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:始興 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:始興羅壩 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:始興隘子 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:始興馬市 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:安吉郎村 | mcpdict | ✓ | · | x→h | · | · | neither | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:安遠 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:安遠天心 | mcpdict | ✓ | ✓ | contrast | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:定南 | mcpdict | ✓ | · | x→h | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:宜章新田 | mcpdict | ✓ | · | x→h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:宜章水浸窩 | mcpdict | ✓ | · | x→h | · | · | neither | · | · | neither | ✓ | ✓ | contrast |
| mcp:富川白沙 | mcpdict | · | ✓ | only h | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:寧化 | mcpdict | · | ✓ | only h | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:寧化石壁 | mcpdict | · | ✓ | only h | · | ✓ | only v | ✓ | ✓ | contrast | · | ✓ | only o |
| mcp:寧國雲梯 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:寧明亭亮 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:寧都 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:寧都洛口 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:寧都田頭 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:尋鄔 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:山口洋客家話 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | · | ✓ | only o |
| mcp:崇左江州 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:崇義 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:平南國安 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:平南石門 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | · | ✓ | only o |
| mcp:平和九峰 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:平和大溪 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:平樂同安 | mcpdict | · | ✓ | only h | · | · | neither | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:平遠 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:平陽溪南 | mcpdict | ✓ | · | x→h | · | · | neither | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:廉江石角 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:德興大祀坪 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:惠州 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:成都和平 | mcpdict | ✓ | · | x→h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:成都西河 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:成都雙龍 | mcpdict | ✓ | · | x→h | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:成都龍潭 | mcpdict | ✓ | · | x→h | · | ✓ | only v | ✓ | ✓ | contrast | · | ✓ | only o |
| mcp:揭西 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:揭西灰寨 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:新田金陵 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:新田鷄公嘴 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:新豐 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:景寧東坑 | mcpdict | · | ✓ | only h | · | · | neither | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:景寧鄭坑 | mcpdict | ✓ | · | x→h | · | · | neither | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:會昌 | mcpdict | · | ✓ | only h | · | ✓ | only v | ✓ | · | ɑ→a | ✓ | ✓ | contrast |
| mcp:會昌站塘 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:柳城中回 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:桂平垌心 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:桂東 | mcpdict | ✓ | · | x→h | · | · | neither | ✓ | ✓ | contrast | ✓ | · | only ɔ |
| mcp:梅縣 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:榮昌盤龍 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:武宣田心 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:武寧畲話 | mcpdict | · | ✓ | only h | · | · | neither | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:武平 | mcpdict | ✓ | · | x→h | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:武平上四鄉 | mcpdict | ✓ | ✓ | contrast | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | · | only ɔ |
| mcp:武平南通 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:武平大禾 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:武平武東 | mcpdict | ✓ | ✓ | contrast | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:永定 | mcpdict | ✓ | ✓ | contrast | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:永定下洋 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:汝城 | mcpdict | ✓ | · | x→h | · | · | neither | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:汝城延壽 | mcpdict | ✓ | · | x→h | · | · | neither | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:河源 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:泰順司前 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | · | ✓ | only o |
| mcp:洵陽寨子溝口 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:浦北張黃 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:深圳橫崗 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:清流 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:清流李家 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:清流林畲 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:清流江坊 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:清流長校 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:潮州鳳凰山 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:瀏陽小河 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:瑞金 | mcpdict | · | ✓ | only h | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:瑞金武陽 | mcpdict | · | ✓ | only h | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:瓊中黎母山 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:田林高龍 | mcpdict | · | ✓ | only h | · | · | neither | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:石城 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:石城小松 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:石城屏山 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:石城高田 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:福安坂中 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:福州日溪 | mcpdict | ✓ | · | x→h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:紫金烏石 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:紫金蓼坑 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:紫金藍塘 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:紫金龍窩 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:縉雲廷坑 | mcpdict | ✓ | · | x→h | ✓ | · | ʋ→v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:縉雲西坑 | mcpdict | · | ✓ | only h | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:羅城沖灣 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | · | ✓ | only o |
| mcp:羅城蓮花 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:羅定泗綸 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:翁源 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:翁源周陂 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:肇慶大旺 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:臨桂小江 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:興國 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:興國茶園 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:興寧 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:花縣花東 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:英德魚灣 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:荔浦雙堆屯 | mcpdict | ✓ | ✓ | contrast | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:華安官畲 | mcpdict | ✓ | · | x→h | · | · | neither | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:萬載株山 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:蒙山程村 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:蒙山西河客家話 | mcpdict | ✓ | ✓ | contrast | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:蕉嶺 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:藤縣羅湖垌 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:虔南 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:虔南周布 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:虔南大吉山 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:虔南竹山 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:西昌石壩 | mcpdict | ✓ | · | x→h | · | · | neither | · | ✓ | only a | · | ✓ | only o |
| mcp:詔安官陂 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:詔安白葉 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:詔安秀篆 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:詔安霞葛 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:豐順 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:豐順鳳坪 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:象州石龍 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:貴溪樟坪 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:賓陽山口羅 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:賓陽紅花 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:贛縣梅林 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:贛縣楊梅 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:贛縣蟠龍 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:連南 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:連城 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:連城上堡 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:連城四堡 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:連城姑田 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:連城崗尾 | mcpdict | · | ✓ | only h | ✓ | ✓ | contrast | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:連城崗頭 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:連城文保 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:連城新泉 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | · | neither |
| mcp:連城賴源 | mcpdict | · | ✓ | only h | ✓ | ✓ | contrast | · | ✓ | only a | · | ✓ | only o |
| mcp:連平 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:連江小滄 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:遂川黃坑 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:金華大坑 | mcpdict | ✓ | · | x→h | · | · | neither | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:金華珊瑚 | mcpdict | ✓ | · | x→h | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:金華琴壇 | mcpdict | ✓ | · | x→h | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:鉛山太源 | mcpdict | ✓ | · | x→h | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:銅鼓 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:銅鼓三都 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:銅鼓官倉 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | · | ✓ | only o |
| mcp:銅鼓豐田 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:長汀 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:陸川新民話 | mcpdict | · | ✓ | only h | ✓ | · | ʋ→v | · | ✓ | only a | · | ✓ | only o |
| mcp:陸河 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:陽春元眼根 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:陽朔金寶 | mcpdict | · | ✓ | only h | · | · | neither | · | ✓ | only a | · | ✓ | only o |
| mcp:雩都 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | · | neither | ✓ | ✓ | contrast |
| mcp:雩都銀坑 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:雲浮富林 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:雷州大家 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:靈山舊州 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:馬山老那興 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:龍南 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:龍巖大池 | mcpdict | ✓ | · | x→h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:龍巖松洋 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:龍巖梅村 | mcpdict | · | ✓ | only h | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:龍巖梧宅 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | ✓ | contrast |
| mcp:龍巖涂潭 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| mcp:龍川 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:龍川佗城 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| mcp:龍泉碧龍 | mcpdict | ✓ | · | x→h | · | ✓ | only v | ✓ | ✓ | contrast | ✓ | ✓ | contrast |
| mcp:龍門路溪 | mcpdict | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| meixian | core | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |
| shenzhen-baoan | core | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| tw-dabu | taiwan | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| tw-hailu | taiwan | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| tw-nansixian | taiwan | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| tw-raoping | taiwan | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| tw-sixian | taiwan | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| tw-zhaoan | taiwan | · | ✓ | only h | · | · | neither | · | ✓ | only a | ✓ | ✓ | contrast |
| wuhua | core | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | · | ✓ | only o |
| xingning | core | · | ✓ | only h | · | ✓ | only v | · | ✓ | only a | ✓ | · | only ɔ |

## 7. Coverage by dialect

| dialect | tier | rows | dirty | uncovered | coverage | tokens | distinct segments |
|---|---|---:|---:|---:|---:|---:|---:|
| changting | core | 6,182 | 0 | 0 | 100.0000% | 15,965 | 32 |
| dabu-baihou | core | 4,884 | 0 | 0 | 100.0000% | 14,475 | 33 |
| hongkong-newterritories | core | 12,485 | 0 | 0 | 100.0000% | 35,864 | 24 |
| huidong-daling | core | 959 | 0 | 0 | 100.0000% | 2,706 | 22 |
| huiyang | standard | 12,528 | 0 | 0 | 100.0000% | 35,973 | 23 |
| huiyang-1987 | core | 1,649 | 0 | 0 | 100.0000% | 4,969 | 22 |
| huiyang-danshui | core | 1,052 | 0 | 0 | 100.0000% | 2,970 | 24 |
| mcp:1860新安 | mcpdict | 1,051 | 1 | 0 | 100.0000% | 2,905 | 28 |
| mcp:1900梅惠 | mcpdict | 13,644 | 1 | 0 | 100.0000% | 39,248 | 29 |
| mcp:1919汀州 | mcpdict | 1,309 | 0 | 0 | 100.0000% | 3,409 | 38 |
| mcp:1926綜合 | mcpdict | 10,711 | 0 | 0 | 100.0000% | 30,711 | 28 |
| mcp:上杭 | mcpdict | 3,647 | 0 | 0 | 100.0000% | 9,720 | 37 |
| mcp:上杭古田 | mcpdict | 1,712 | 0 | 0 | 100.0000% | 4,833 | 33 |
| mcp:上杭梨嶺 | mcpdict | 1,467 | 1 | 0 | 100.0000% | 4,861 | 39 |
| mcp:上杭藍溪 | mcpdict | 4,848 | 0 | 0 | 100.0000% | 13,144 | 35 |
| mcp:上林澄泰 | mcpdict | 996 | 0 | 0 | 100.0000% | 2,876 | 26 |
| mcp:上猶社溪 | mcpdict | 3,816 | 0 | 0 | 100.0000% | 9,187 | 36 |
| mcp:上猶群英 | mcpdict | 3,902 | 0 | 0 | 100.0000% | 10,473 | 32 |
| mcp:上猶雙溪 | mcpdict | 3,143 | 0 | 0 | 100.0000% | 8,641 | 31 |
| mcp:乳源必背 | mcpdict | 3,317 | 0 | 0 | 100.0000% | 9,564 | 28 |
| mcp:五華 | mcpdict | 4,478 | 0 | 0 | 100.0000% | 12,826 | 27 |
| mcp:五華橫陂 | mcpdict | 3,527 | 0 | 0 | 100.0000% | 10,010 | 28 |
| mcp:五華華城 | mcpdict | 4,392 | 0 | 0 | 100.0000% | 12,679 | 25 |
| mcp:井岡山黃坳 | mcpdict | 1,181 | 0 | 0 | 100.0000% | 3,513 | 30 |
| mcp:亞庇客家話 | mcpdict | 3,782 | 0 | 0 | 100.0000% | 10,695 | 24 |
| mcp:仁化聞韶 | mcpdict | 3,497 | 0 | 0 | 100.0000% | 9,705 | 32 |
| mcp:仁化長江 | mcpdict | 3,025 | 0 | 0 | 100.0000% | 7,922 | 30 |
| mcp:來賓高安 | mcpdict | 998 | 0 | 0 | 100.0000% | 2,923 | 32 |
| mcp:來賓鳳凰 | mcpdict | 3,623 | 0 | 0 | 100.0000% | 10,386 | 29 |
| mcp:信宜新寶 | mcpdict | 3,307 | 0 | 0 | 100.0000% | 9,708 | 30 |
| mcp:信豐大橋 | mcpdict | 3,784 | 0 | 0 | 100.0000% | 9,888 | 35 |
| mcp:修水黃沙橋 | mcpdict | 3,243 | 0 | 0 | 100.0000% | 9,284 | 34 |
| mcp:儀隴馬鞍 | mcpdict | 3,604 | 0 | 0 | 100.0000% | 10,642 | 32 |
| mcp:儋州南豐 | mcpdict | 3,581 | 2 | 0 | 100.0000% | 10,214 | 33 |
| mcp:北流共和 | mcpdict | 3,748 | 0 | 0 | 100.0000% | 10,657 | 28 |
| mcp:南寧連塘坡 | mcpdict | 3,599 | 0 | 0 | 100.0000% | 10,331 | 28 |
| mcp:南康 | mcpdict | 3,389 | 0 | 0 | 100.0000% | 7,911 | 36 |
| mcp:南康唐江 | mcpdict | 3,278 | 0 | 0 | 100.0000% | 8,152 | 35 |
| mcp:南康鏡垻 | mcpdict | 2,562 | 0 | 0 | 100.0000% | 6,390 | 34 |
| mcp:南雄 | mcpdict | 1,369 | 1 | 0 | 100.0000% | 3,813 | 37 |
| mcp:南雄珠璣巷 | mcpdict | 3,412 | 0 | 0 | 100.0000% | 8,938 | 34 |
| mcp:南雄鄧坊 | mcpdict | 3,386 | 0 | 0 | 100.0000% | 9,205 | 33 |
| mcp:南靖磜頭 | mcpdict | 3,031 | 0 | 0 | 100.0000% | 9,075 | 31 |
| mcp:博羅 | mcpdict | 4,142 | 0 | 0 | 100.0000% | 11,960 | 29 |
| mcp:博羅郭前 | mcpdict | 2,497 | 0 | 0 | 100.0000% | 7,258 | 24 |
| mcp:古晉河婆話 | mcpdict | 2,584 | 1 | 0 | 100.0000% | 7,509 | 28 |
| mcp:商州羅灣 | mcpdict | 3,713 | 0 | 0 | 100.0000% | 10,465 | 41 |
| mcp:大埔百候 | mcpdict | 2,563 | 0 | 0 | 100.0000% | 7,548 | 32 |
| mcp:大庾 | mcpdict | 3,680 | 0 | 0 | 100.0000% | 8,470 | 35 |
| mcp:大庾同心 | mcpdict | 3,409 | 0 | 0 | 100.0000% | 9,173 | 30 |
| mcp:奉新澡溪 | mcpdict | 1,182 | 0 | 0 | 100.0000% | 3,491 | 34 |
| mcp:始興 | mcpdict | 2,984 | 0 | 0 | 100.0000% | 8,523 | 28 |
| mcp:始興羅壩 | mcpdict | 2,881 | 0 | 0 | 100.0000% | 8,173 | 30 |
| mcp:始興隘子 | mcpdict | 2,943 | 0 | 0 | 100.0000% | 8,363 | 30 |
| mcp:始興馬市 | mcpdict | 2,985 | 0 | 0 | 100.0000% | 8,598 | 27 |
| mcp:安吉郎村 | mcpdict | 3,267 | 0 | 0 | 100.0000% | 9,662 | 32 |
| mcp:安遠 | mcpdict | 4,196 | 0 | 0 | 100.0000% | 9,973 | 40 |
| mcp:安遠天心 | mcpdict | 4,059 | 0 | 0 | 100.0000% | 10,099 | 37 |
| mcp:定南 | mcpdict | 3,870 | 0 | 0 | 100.0000% | 11,254 | 34 |
| mcp:宜章新田 | mcpdict | 3,111 | 3 | 0 | 100.0000% | 8,878 | 29 |
| mcp:宜章水浸窩 | mcpdict | 1,064 | 0 | 0 | 100.0000% | 3,035 | 31 |
| mcp:富川白沙 | mcpdict | 999 | 0 | 0 | 100.0000% | 2,918 | 33 |
| mcp:寧化 | mcpdict | 3,457 | 0 | 0 | 100.0000% | 10,133 | 29 |
| mcp:寧化石壁 | mcpdict | 2,841 | 0 | 0 | 100.0000% | 8,423 | 28 |
| mcp:寧國雲梯 | mcpdict | 1,776 | 0 | 0 | 100.0000% | 5,255 | 28 |
| mcp:寧明亭亮 | mcpdict | 991 | 0 | 0 | 100.0000% | 2,857 | 25 |
| mcp:寧都 | mcpdict | 2,407 | 0 | 0 | 100.0000% | 7,034 | 31 |
| mcp:寧都洛口 | mcpdict | 3,496 | 0 | 0 | 100.0000% | 10,246 | 30 |
| mcp:寧都田頭 | mcpdict | 3,911 | 0 | 0 | 100.0000% | 11,182 | 27 |
| mcp:尋鄔 | mcpdict | 3,378 | 0 | 0 | 100.0000% | 9,565 | 30 |
| mcp:山口洋客家話 | mcpdict | 3,029 | 0 | 0 | 100.0000% | 8,885 | 28 |
| mcp:崇左江州 | mcpdict | 991 | 0 | 0 | 100.0000% | 2,887 | 28 |
| mcp:崇義 | mcpdict | 3,613 | 0 | 0 | 100.0000% | 8,504 | 35 |
| mcp:平南國安 | mcpdict | 3,700 | 0 | 0 | 100.0000% | 10,532 | 32 |
| mcp:平南石門 | mcpdict | 3,425 | 0 | 0 | 100.0000% | 9,561 | 32 |
| mcp:平和九峰 | mcpdict | 497 | 0 | 0 | 100.0000% | 1,411 | 34 |
| mcp:平和大溪 | mcpdict | 1,044 | 0 | 0 | 100.0000% | 3,042 | 36 |
| mcp:平樂同安 | mcpdict | 3,819 | 0 | 0 | 100.0000% | 10,886 | 30 |
| mcp:平遠 | mcpdict | 5,108 | 1 | 0 | 100.0000% | 14,282 | 30 |
| mcp:平陽溪南 | mcpdict | 2,418 | 0 | 0 | 100.0000% | 7,073 | 31 |
| mcp:廉江石角 | mcpdict | 1,341 | 0 | 0 | 100.0000% | 3,912 | 29 |
| mcp:德興大祀坪 | mcpdict | 2,563 | 0 | 0 | 100.0000% | 6,752 | 38 |
| mcp:惠州 | mcpdict | 3,946 | 0 | 0 | 100.0000% | 11,756 | 27 |
| mcp:成都和平 | mcpdict | 3,819 | 0 | 0 | 100.0000% | 11,402 | 39 |
| mcp:成都西河 | mcpdict | 2,822 | 0 | 0 | 100.0000% | 8,148 | 34 |
| mcp:成都雙龍 | mcpdict | 2,243 | 0 | 0 | 100.0000% | 6,589 | 35 |
| mcp:成都龍潭 | mcpdict | 2,988 | 8 | 0 | 100.0000% | 8,073 | 40 |
| mcp:揭西 | mcpdict | 4,314 | 0 | 0 | 100.0000% | 12,708 | 28 |
| mcp:揭西灰寨 | mcpdict | 3,328 | 0 | 0 | 100.0000% | 9,967 | 28 |
| mcp:新田金陵 | mcpdict | 1,011 | 0 | 0 | 100.0000% | 2,854 | 31 |
| mcp:新田鷄公嘴 | mcpdict | 2,666 | 0 | 0 | 100.0000% | 7,489 | 30 |
| mcp:新豐 | mcpdict | 3,518 | 0 | 0 | 100.0000% | 10,033 | 24 |
| mcp:景寧東坑 | mcpdict | 2,002 | 1 | 0 | 100.0000% | 5,877 | 34 |
| mcp:景寧鄭坑 | mcpdict | 3,366 | 0 | 0 | 100.0000% | 9,561 | 31 |
| mcp:會昌 | mcpdict | 1,025 | 0 | 0 | 100.0000% | 2,932 | 37 |
| mcp:會昌站塘 | mcpdict | 3,514 | 0 | 0 | 100.0000% | 9,717 | 35 |
| mcp:柳城中回 | mcpdict | 4,211 | 0 | 0 | 100.0000% | 11,768 | 29 |
| mcp:桂平垌心 | mcpdict | 3,881 | 0 | 0 | 100.0000% | 11,385 | 30 |
| mcp:桂東 | mcpdict | 3,614 | 0 | 0 | 100.0000% | 9,840 | 37 |
| mcp:梅縣 | mcpdict | 5,130 | 0 | 0 | 100.0000% | 14,728 | 25 |
| mcp:榮昌盤龍 | mcpdict | 1,035 | 0 | 0 | 100.0000% | 3,080 | 31 |
| mcp:武宣田心 | mcpdict | 3,493 | 0 | 0 | 100.0000% | 10,252 | 32 |
| mcp:武寧畲話 | mcpdict | 981 | 0 | 0 | 100.0000% | 3,000 | 34 |
| mcp:武平 | mcpdict | 1,942 | 0 | 0 | 100.0000% | 5,276 | 28 |
| mcp:武平上四鄉 | mcpdict | 2,347 | 0 | 0 | 100.0000% | 6,563 | 33 |
| mcp:武平南通 | mcpdict | 3,561 | 0 | 0 | 100.0000% | 10,515 | 32 |
| mcp:武平大禾 | mcpdict | 3,675 | 0 | 0 | 100.0000% | 10,375 | 37 |
| mcp:武平武東 | mcpdict | 1,692 | 1 | 0 | 100.0000% | 4,473 | 37 |
| mcp:永定 | mcpdict | 3,112 | 0 | 0 | 100.0000% | 8,713 | 37 |
| mcp:永定下洋 | mcpdict | 2,276 | 0 | 0 | 100.0000% | 6,748 | 28 |
| mcp:汝城 | mcpdict | 3,230 | 0 | 0 | 100.0000% | 8,820 | 30 |
| mcp:汝城延壽 | mcpdict | 910 | 3 | 0 | 100.0000% | 2,700 | 30 |
| mcp:河源 | mcpdict | 3,805 | 0 | 0 | 100.0000% | 11,484 | 25 |
| mcp:泰順司前 | mcpdict | 2,526 | 0 | 0 | 100.0000% | 7,369 | 33 |
| mcp:洵陽寨子溝口 | mcpdict | 3,801 | 0 | 0 | 100.0000% | 11,186 | 43 |
| mcp:浦北張黃 | mcpdict | 2,988 | 0 | 0 | 100.0000% | 8,678 | 29 |
| mcp:深圳橫崗 | mcpdict | 3,362 | 0 | 0 | 100.0000% | 9,860 | 22 |
| mcp:清流 | mcpdict | 2,112 | 0 | 0 | 100.0000% | 5,033 | 43 |
| mcp:清流李家 | mcpdict | 1,685 | 0 | 0 | 100.0000% | 4,691 | 26 |
| mcp:清流林畲 | mcpdict | 3,118 | 0 | 0 | 100.0000% | 8,092 | 31 |
| mcp:清流江坊 | mcpdict | 2,436 | 0 | 0 | 100.0000% | 6,899 | 35 |
| mcp:清流長校 | mcpdict | 1,718 | 0 | 0 | 100.0000% | 4,895 | 32 |
| mcp:潮州鳳凰山 | mcpdict | 1,974 | 0 | 0 | 100.0000% | 5,785 | 26 |
| mcp:瀏陽小河 | mcpdict | 2,773 | 0 | 0 | 100.0000% | 8,231 | 37 |
| mcp:瑞金 | mcpdict | 3,906 | 0 | 0 | 100.0000% | 11,204 | 33 |
| mcp:瑞金武陽 | mcpdict | 3,317 | 0 | 0 | 100.0000% | 9,260 | 34 |
| mcp:瓊中黎母山 | mcpdict | 1,035 | 0 | 0 | 100.0000% | 3,030 | 26 |
| mcp:田林高龍 | mcpdict | 1,014 | 0 | 0 | 100.0000% | 2,910 | 30 |
| mcp:石城 | mcpdict | 4,131 | 0 | 0 | 100.0000% | 12,051 | 27 |
| mcp:石城小松 | mcpdict | 3,414 | 0 | 0 | 100.0000% | 9,803 | 30 |
| mcp:石城屏山 | mcpdict | 4,317 | 0 | 0 | 100.0000% | 12,816 | 31 |
| mcp:石城高田 | mcpdict | 4,422 | 0 | 0 | 100.0000% | 12,886 | 24 |
| mcp:福安坂中 | mcpdict | 1,696 | 0 | 0 | 100.0000% | 4,811 | 23 |
| mcp:福州日溪 | mcpdict | 3,686 | 0 | 0 | 100.0000% | 11,228 | 27 |
| mcp:紫金烏石 | mcpdict | 4,480 | 0 | 0 | 100.0000% | 12,853 | 26 |
| mcp:紫金蓼坑 | mcpdict | 4,464 | 0 | 0 | 100.0000% | 12,817 | 25 |
| mcp:紫金藍塘 | mcpdict | 4,488 | 0 | 0 | 100.0000% | 12,815 | 30 |
| mcp:紫金龍窩 | mcpdict | 4,465 | 0 | 0 | 100.0000% | 12,765 | 29 |
| mcp:縉雲廷坑 | mcpdict | 3,015 | 1 | 0 | 100.0000% | 8,667 | 35 |
| mcp:縉雲西坑 | mcpdict | 3,285 | 0 | 0 | 100.0000% | 9,431 | 36 |
| mcp:羅城沖灣 | mcpdict | 3,408 | 0 | 0 | 100.0000% | 9,617 | 29 |
| mcp:羅城蓮花 | mcpdict | 996 | 0 | 0 | 100.0000% | 2,902 | 27 |
| mcp:羅定泗綸 | mcpdict | 755 | 0 | 0 | 100.0000% | 2,191 | 31 |
| mcp:翁源 | mcpdict | 1,006 | 0 | 0 | 100.0000% | 2,977 | 28 |
| mcp:翁源周陂 | mcpdict | 3,225 | 0 | 0 | 100.0000% | 9,327 | 29 |
| mcp:肇慶大旺 | mcpdict | 3,533 | 2 | 0 | 100.0000% | 10,183 | 26 |
| mcp:臨桂小江 | mcpdict | 3,247 | 0 | 0 | 100.0000% | 8,194 | 37 |
| mcp:興國 | mcpdict | 3,471 | 10 | 0 | 100.0000% | 8,916 | 43 |
| mcp:興國茶園 | mcpdict | 3,318 | 9 | 0 | 100.0000% | 8,720 | 40 |
| mcp:興寧 | mcpdict | 3,674 | 0 | 0 | 100.0000% | 9,841 | 37 |
| mcp:花縣花東 | mcpdict | 3,345 | 0 | 0 | 100.0000% | 9,353 | 25 |
| mcp:英德魚灣 | mcpdict | 3,663 | 0 | 0 | 100.0000% | 10,542 | 30 |
| mcp:荔浦雙堆屯 | mcpdict | 3,513 | 0 | 0 | 100.0000% | 9,978 | 31 |
| mcp:華安官畲 | mcpdict | 3,191 | 0 | 0 | 100.0000% | 9,322 | 33 |
| mcp:萬載株山 | mcpdict | 1,027 | 0 | 0 | 100.0000% | 3,070 | 32 |
| mcp:蒙山程村 | mcpdict | 2,398 | 0 | 0 | 100.0000% | 6,951 | 26 |
| mcp:蒙山西河客家話 | mcpdict | 1,323 | 0 | 0 | 100.0000% | 3,844 | 29 |
| mcp:蕉嶺 | mcpdict | 3,235 | 0 | 0 | 100.0000% | 9,116 | 26 |
| mcp:藤縣羅湖垌 | mcpdict | 3,343 | 0 | 0 | 100.0000% | 9,654 | 29 |
| mcp:虔南 | mcpdict | 3,618 | 0 | 0 | 100.0000% | 10,577 | 33 |
| mcp:虔南周布 | mcpdict | 3,688 | 0 | 0 | 100.0000% | 9,997 | 32 |
| mcp:虔南大吉山 | mcpdict | 3,982 | 0 | 0 | 100.0000% | 11,604 | 28 |
| mcp:虔南竹山 | mcpdict | 3,845 | 0 | 0 | 100.0000% | 10,959 | 33 |
| mcp:西昌石壩 | mcpdict | 1,268 | 0 | 0 | 100.0000% | 3,744 | 34 |
| mcp:詔安官陂 | mcpdict | 1,077 | 0 | 0 | 100.0000% | 3,268 | 33 |
| mcp:詔安白葉 | mcpdict | 2,000 | 0 | 0 | 100.0000% | 5,852 | 37 |
| mcp:詔安秀篆 | mcpdict | 1,333 | 0 | 0 | 100.0000% | 3,905 | 32 |
| mcp:詔安霞葛 | mcpdict | 1,620 | 0 | 0 | 100.0000% | 4,695 | 33 |
| mcp:豐順 | mcpdict | 3,624 | 0 | 0 | 100.0000% | 10,423 | 27 |
| mcp:豐順鳳坪 | mcpdict | 1,732 | 0 | 0 | 100.0000% | 5,057 | 30 |
| mcp:象州石龍 | mcpdict | 2,741 | 0 | 0 | 100.0000% | 8,082 | 34 |
| mcp:貴溪樟坪 | mcpdict | 1,823 | 0 | 0 | 100.0000% | 5,310 | 24 |
| mcp:賓陽山口羅 | mcpdict | 998 | 0 | 0 | 100.0000% | 2,934 | 28 |
| mcp:賓陽紅花 | mcpdict | 4,455 | 0 | 0 | 100.0000% | 12,738 | 32 |
| mcp:贛縣梅林 | mcpdict | 1,455 | 0 | 0 | 100.0000% | 4,153 | 33 |
| mcp:贛縣楊梅 | mcpdict | 1,477 | 0 | 0 | 100.0000% | 4,299 | 33 |
| mcp:贛縣蟠龍 | mcpdict | 1,329 | 0 | 0 | 100.0000% | 3,407 | 34 |
| mcp:連南 | mcpdict | 1,330 | 0 | 0 | 100.0000% | 3,982 | 30 |
| mcp:連城 | mcpdict | 2,069 | 0 | 0 | 100.0000% | 5,430 | 31 |
| mcp:連城上堡 | mcpdict | 3,664 | 0 | 0 | 100.0000% | 10,091 | 35 |
| mcp:連城四堡 | mcpdict | 3,444 | 0 | 0 | 100.0000% | 9,576 | 34 |
| mcp:連城姑田 | mcpdict | 944 | 1 | 0 | 100.0000% | 2,607 | 30 |
| mcp:連城崗尾 | mcpdict | 2,877 | 0 | 0 | 100.0000% | 8,278 | 40 |
| mcp:連城崗頭 | mcpdict | 685 | 0 | 0 | 100.0000% | 1,891 | 30 |
| mcp:連城文保 | mcpdict | 4,213 | 0 | 0 | 100.0000% | 12,283 | 36 |
| mcp:連城新泉 | mcpdict | 1,330 | 0 | 0 | 100.0000% | 3,773 | 34 |
| mcp:連城賴源 | mcpdict | 1,525 | 0 | 0 | 100.0000% | 4,059 | 37 |
| mcp:連平 | mcpdict | 1,038 | 0 | 0 | 100.0000% | 3,007 | 29 |
| mcp:連江小滄 | mcpdict | 1,714 | 0 | 0 | 100.0000% | 4,917 | 25 |
| mcp:遂川黃坑 | mcpdict | 2,433 | 0 | 0 | 100.0000% | 6,482 | 35 |
| mcp:金華大坑 | mcpdict | 2,737 | 0 | 0 | 100.0000% | 8,403 | 35 |
| mcp:金華珊瑚 | mcpdict | 2,596 | 0 | 0 | 100.0000% | 7,122 | 40 |
| mcp:金華琴壇 | mcpdict | 2,986 | 0 | 0 | 100.0000% | 8,526 | 34 |
| mcp:鉛山太源 | mcpdict | 4,193 | 4 | 0 | 100.0000% | 12,160 | 38 |
| mcp:銅鼓 | mcpdict | 2,826 | 0 | 0 | 100.0000% | 8,102 | 34 |
| mcp:銅鼓三都 | mcpdict | 1,342 | 0 | 0 | 100.0000% | 3,891 | 33 |
| mcp:銅鼓官倉 | mcpdict | 3,879 | 0 | 0 | 100.0000% | 11,301 | 33 |
| mcp:銅鼓豐田 | mcpdict | 1,183 | 0 | 0 | 100.0000% | 3,481 | 33 |
| mcp:長汀 | mcpdict | 3,398 | 0 | 0 | 100.0000% | 8,792 | 30 |
| mcp:陸川新民話 | mcpdict | 3,346 | 0 | 0 | 100.0000% | 9,894 | 30 |
| mcp:陸河 | mcpdict | 1,064 | 0 | 0 | 100.0000% | 3,159 | 29 |
| mcp:陽春元眼根 | mcpdict | 1,416 | 5 | 0 | 100.0000% | 4,021 | 30 |
| mcp:陽朔金寶 | mcpdict | 3,444 | 0 | 0 | 100.0000% | 9,444 | 30 |
| mcp:雩都 | mcpdict | 3,841 | 0 | 0 | 100.0000% | 9,273 | 49 |
| mcp:雩都銀坑 | mcpdict | 3,222 | 0 | 0 | 100.0000% | 9,112 | 33 |
| mcp:雲浮富林 | mcpdict | 3,438 | 0 | 0 | 100.0000% | 9,855 | 31 |
| mcp:雷州大家 | mcpdict | 3,600 | 0 | 0 | 100.0000% | 10,295 | 24 |
| mcp:靈山舊州 | mcpdict | 3,725 | 0 | 0 | 100.0000% | 10,389 | 28 |
| mcp:馬山老那興 | mcpdict | 3,799 | 0 | 0 | 100.0000% | 10,731 | 29 |
| mcp:龍南 | mcpdict | 1,028 | 0 | 0 | 100.0000% | 3,017 | 33 |
| mcp:龍巖大池 | mcpdict | 991 | 0 | 0 | 100.0000% | 2,943 | 33 |
| mcp:龍巖松洋 | mcpdict | 1,806 | 0 | 0 | 100.0000% | 5,049 | 34 |
| mcp:龍巖梅村 | mcpdict | 1,183 | 0 | 0 | 100.0000% | 3,102 | 37 |
| mcp:龍巖梧宅 | mcpdict | 1,699 | 0 | 0 | 100.0000% | 4,539 | 31 |
| mcp:龍巖涂潭 | mcpdict | 1,214 | 0 | 0 | 100.0000% | 3,218 | 34 |
| mcp:龍川 | mcpdict | 1,027 | 0 | 0 | 100.0000% | 3,022 | 24 |
| mcp:龍川佗城 | mcpdict | 3,561 | 0 | 0 | 100.0000% | 10,184 | 28 |
| mcp:龍泉碧龍 | mcpdict | 3,270 | 0 | 0 | 100.0000% | 8,879 | 34 |
| mcp:龍門路溪 | mcpdict | 1,903 | 3 | 0 | 100.0000% | 5,599 | 42 |
| meixian | core | 5,456 | 0 | 0 | 100.0000% | 15,945 | 25 |
| shenzhen-baoan | core | 19,026 | 0 | 0 | 100.0000% | 53,782 | 24 |
| tw-dabu | taiwan | 3,832 | 1 | 0 | 100.0000% | 11,055 | 29 |
| tw-hailu | taiwan | 3,859 | 1 | 0 | 100.0000% | 11,145 | 30 |
| tw-nansixian | taiwan | 3,807 | 0 | 0 | 100.0000% | 10,779 | 29 |
| tw-raoping | taiwan | 3,746 | 0 | 0 | 100.0000% | 10,903 | 30 |
| tw-sixian | taiwan | 3,856 | 1 | 0 | 100.0000% | 10,902 | 29 |
| tw-zhaoan | taiwan | 3,404 | 0 | 0 | 100.0000% | 9,506 | 33 |
| wuhua | core | 5,788 | 0 | 0 | 100.0000% | 16,768 | 27 |
| xingning | core | 9,114 | 0 | 0 | 100.0000% | 25,925 | 29 |

## 8. Tone anomalies

| issue | rows |
|---|---:|
| NO_TONE | 234 |
| TONE_CLASS_NOT_IN_TONES_JSON | 77 |

Full row-level detail: `tone_anomalies.tsv`.

Dialects whose `tones_json` has **all** pitch values empty: **5**; dialects with at least one empty value: **8**. Those rows keep their `tone_class` but necessarily have an empty `tone_contour`.

## 9. Dirty rows

62 rows carry at least one logged artifact. Every row remains in the canonical table with `is_dirty=1`; the raw IPA is never mutated in `raw_ipa`. See `dirty_rows.tsv` for all reasons.

| dirty reason | rows |
|---|---:|
| `macron_instead_of_nasal_tilde` | 19 |
| `question_mark_in_ipa` | 13 |
| `vowel_after_coda_consonant` | 9 |
| `stranded_diacritic` | 6 |
| `leading_combining_mark` | 4 |
| `combining_dot_above` | 3 |
| `multi_syllable_char_entry` | 3 |
| `non_ipa_placeholder` | 2 |
| `internal_tone_digit` | 1 |
| `six_per_em_space` | 1 |
| `unsplit_tilde_variant:əŋ6` | 1 |
| `stray_paren` | 1 |

## 10. Acceptance thresholds

| criterion | target | observed | status |
|---|---|---|---|
| Valid BIPA coverage (all rows) | ≥ 99.5% | 100.0000% | PASS |
| Valid BIPA coverage (non-dirty rows) | 100.0% | 100.0000% | PASS |
| UnknownSound tokens | 0 | 0 | PASS |
| Human-QC sample | exactly 200 | 200 | PASS |

## 11. Method notes (for downstream workers)

- **Atomic segmentation.** Segmental strings are scanned left-to-right with greedy-longest-match over the CLTS base inventory (affricates, pre-nasalized/pre-glottalized stops, co-articulated consonants). Every candidate is validated with `pyclts` and only `Consonant` or `Vowel` objects are emitted. Diphthongs are decomposed into atomic vowels so nucleus/coda assignment is deterministic.
- **5-slot rule.** `onset` = material before the medial/nucleus; `medial` = a high glide (i/u/y/ɥ) immediately followed by another vowel; `nucleus` = the next vowel or a syllabic consonant (m̩/n̩/ŋ̍/v̩/...); `coda` = everything after the nucleus (offglides, nasals, stops). Zero onsets stay empty; a marked ʔ is retained.
- **Tone decoupling.** The trailing tone token is stripped before any segmental analysis and looked up in `dialects.tones_json`. Tone digits never enter `clts_bipa`/`clts_broad`.
- **Dirty rows.** Artifacts are logged in `dirty_rows.tsv` with a reason string; `raw_ipa` is preserved verbatim and `is_dirty=1`.
- **Broad track.** Unconditional author-style neutralizations plus dialect-conditioned `x→h`, `ʋ→v`, `ɑ→a`; `ɔ/o` is never merged.
- **Determinism.** Table rows are ordered by `char, dialect_id, seq`; the QC sample uses `seed=42` with proportional-within-stratum dialect allocation; gzip is written with `mtime=0`.

