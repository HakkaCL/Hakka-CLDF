# 客家話 CLDF 數據集與方言計量基座｜Hakka-CLDF

Cross-Linguistic Data Formats (CLDF 1.2) dataset, CLTS/BIPA phonological
normalization, Middle Chinese feature alignment, and quantitative dialectology
pipeline across **229 open-source Hakka and She varieties (1860–2024)**.

以 **CLDF 1.2** 標準編譯的客家話與畬話跨方言比較數據庫與可複現計量流水線，涵蓋
**229 個公開授權方言點**（另附梅縣 1995／2020 兩個歷時斷面，合計 231 個 CLDF 語言條目）、
**17,775 個漢字**、**714,323 條 CLTS/BIPA 規範字音**與 **105 項中古音類演變特徵**，
同時作為 [`HakkaCL/hakka`](https://github.com/HakkaCL/hakka) 與
[`HakkaCL/HakkaAtlas`](https://github.com/HakkaCL/HakkaAtlas) 的底層比較數據源。

---

## 核心內容

- **CLDF 1.2 雙模組數據集（`cldf/`）**：
  - `cldf/wordlist/`（Wordlist）：231 個語言條目（225 現代點＋4 歷史文獻斷面 1860–1926＋2 梅縣歷時斷面）、17,775 個漢字參數（附《廣韻》完整音韻地位與反切，`MC_Readings` 為 JSON 陣列，主音排首位）與 714,323 條 CLTS/BIPA 切分讀音（每條讀音另附 `MC_Pos`／`MC_EM_Posterior` 逐腔對齊），零錯誤通過 `cldf validate`。
    對齊候選分本字、全等異體、語義交疊三層並逐層降低先驗，讓缺音可由異體補入，同時避免義近字與註釋文字污染對齊。
  - `cldf/structure/`（StructureDataset）：105 項中古音演變與區域同言線特徵（96 項系統發生特徵＋9 項標誌性同言線）× 231 方言點，合計 24,255 筆結構編碼與 663 個狀態碼。
- **系統發生與客畬關係（`data/wp4/e1/`）**：225 個現代方言點的 96 特徵分支學 Gower 距離矩陣、CLTS 寬式音韻距離矩陣、標準 Holland (2002) `δ` / Gray (2010) `Q`-殘差診斷、SplitsTree/BEAST NEXUS 與客畬共享特徵檢驗。
- **82 個方言島七原鄉溯源（`data/wp4/e2/`）**：覆蓋 42 個嚴格方言島與 40 個遷徙擴散點（川渝、廣西、臺灣、海南、東南亞等），估計七大原鄉祖源混合權重、全 82 目標跨 8 條遷徙流組間檢定與多變量 OLS 接觸生態模型。
- **1860–2024 百年歷時音變（`data/wp4/e3/`）**：梅縣（1900–2020）、新安—惠陽—香港（1860–2024）、汀州—長汀（1919–2023）三條跨世紀軸線共 459 項音變檢驗（含 Holm 校正與詞頻擴散回歸）。
- **中古音驚奇度 × 鄰點共識質檢與普通話層次剝離（`data/wp4/e4/`）**：二維異常分類（於 559,380 共同交集上做零洩漏配對比較）產出 189 條經逐行核驗、橫跨 66 個檔案的 MCPDict 上游錯錄勘誤表（`docs/MCPDICT_QA_PR.md`）、150 組經 `o/ɔ` 歸一且排除簡繁衝突歧義字的泛客共享非常規讀音（交叉比對現代普通話音系與 1860–1926 歷史客語文獻，生成四向自動來源假說：**43 條固有異讀／古層底層**、**16 條現代推普滲透（100% 歷史有載）**、**91 條官話共向俗讀**與 **0 條歷史缺載普通話同向隔離項**）與 Top-500 審計表。

---

## 專案結構

```text
Hakka-CLDF/
  cldf/
    wordlist/              # CLDF 1.2 Wordlist（231 條目、17,775 字、元數據與 BibTeX）
    structure/             # CLDF 1.2 StructureDataset（105 中古音類特徵 × 231 點）
    build_manifest.json    # 構建清單與 SHA-256 校驗
  data/
    mc/                    # 105 項中古音特徵目錄與 231 點編碼矩陣
    wp4/e1..e4/            # 系統發生、方言島溯源、百年音變、驚奇度質檢結果表
  scripts/                 # 資料庫審計、CLTS 規範化、中古音對齊與 CLDF 編譯器
  experiments/             # E1–E4 計量實驗複現腳本
  specs/                   # 機器可讀欄位契約與映射規範（YAML）
  docs/                    # 來源譜系（PROVENANCE）、對齊診斷與上游勘誤清單
  tests/                   # pycldf 校驗、覆蓋率與版權防火牆測試套件
```

> 註：`cldf/wordlist/forms.csv`（約 82 MB）與大型中間表 `data/normalized_chars.tsv.gz`、`data/mc/mc_aligned_231.tsv.gz` 依 `.gitignore` 排除於 Git 之外；可直接自 [GitHub Releases (`v0.1.5`)](https://github.com/HakkaCL/Hakka-CLDF/releases/tag/v0.1.5) 下載預編譯之 `hakka-cldf-v0.1.5-cldf.tar.gz`（含 SHA-256 校驗碼），或由本地 `scripts/build_cldf.py` 確定性重建。

---

## 本機重建與驗證

需 Python 3.10+ 與相鄰倉庫 `../hakka`（含 `PyHakka v0.3+` SQLite 資料庫）；若需重跑 E4 普通話分層腳本另需 `pypinyin`：

```bash
python3 -m venv .venv
.venv/bin/pip install pycldf pyclts pyyaml pytest numpy scipy pandas matplotlib scikit-learn statsmodels pypinyin

# 編譯 CLDF Wordlist 與 StructureDataset（需已備妥 data/normalized_chars.tsv.gz 與 data/mc/）
.venv/bin/python scripts/build_cldf.py --data-dir data --mc-dir data/mc --out-dir cldf

# 執行 CLDF 規範校驗與完整測試套件
.venv/bin/cldf validate cldf/wordlist/Wordlist-metadata.json
.venv/bin/cldf validate cldf/structure/StructureDataset-metadata.json
.venv/bin/pytest -q
```

---

## 授權、資料分層與引用

- **程式碼與腳本**：[MIT License](LICENSE)。
- **兩層版權防火牆（Public v0.1.5 vs. 論文評估層）**：
  - **本公開倉庫（v0.1.5）**僅收錄純開源授權層的 **231 個語言條目**（229 基礎變體＋2 梅縣歷時斷面）、**17,775 個漢字參數**、**714,323 條 CLTS/BIPA 讀音**、**21 條 BibTeX 來源**與 **231 × 105 中古音結構矩陣**，**嚴格排除任何版權詞典釋義、例句及受限書目詞表**；全部資料均逐行保留上游來源與授權標記（[MCPDict](https://github.com/osfans/MCPDict) `MIT`、HKILANG `MIT`、[`Hakka-Char-Tables`](https://github.com/HakkaCL/Hakka-Char-Tables) `CC BY 4.0`、臺灣教育部《臺灣客語辭典》`CC BY-ND 3.0 TW`、[nk2028/qieyun-data](https://github.com/nk2028/qieyun-data) `CC0` / `CC BY 4.0`），詳見 [docs/PROVENANCE.md](docs/PROVENANCE.md)。
  - **論文受限評估層（不隨本公開倉庫再散布）**：配套論文在 RQ1 額外對照之 13 點《客家話通用詞典》（羅美珍等，2004）概念同源矩陣（1,347 概念、17,865 條詞形／同源編碼）出於版權尊重不公開再散布，僅於論文私有複現檔保留；其餘 229 變體音韻、支序、方言島、百年歷時音變與驚奇度審計皆可完全基於本公開倉庫複現。
- **學術引用**：詳見 [CITATION.cff](CITATION.cff)。
