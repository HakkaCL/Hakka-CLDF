#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build a 231-lect Middle Chinese (Guangyun) alignment and historical
phonological innovation matrix for the Hakka CLDF project (WP1 Phase D).

The pipeline is deliberately self-contained (only the Python standard library is
required) and deterministic.  It reads the frozen CLTS/BIPA character table,
joins ``form`` metadata (繁/簡/通) from the Hakka SQLite database, performs a
three-round unsupervised EM alignment against the 3,884 Guangyun 小韻
positions, and then projects the alignment onto 105 discrete, phylogenetically
interpretable historical-phonological innovation features.

Typical usage:
    python align_mc_231.py --out-dir . --diagnostics
    python align_mc_231.py --out-dir /tmp/w4check --skip-diagnostics
    python align_mc_231.py --lects meixian,changting --skip-diagnostics

Outputs (all inside ``--out-dir``):
    mc_aligned_231.tsv.gz
    mc_feature_catalog.json
    mc_innovations_231.tsv
    mc_alignment_diagnostics.md   (unless --skip-diagnostics)
    SUMMARY.md                    (unless --skip-diagnostics)
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import math
import re
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, NamedTuple, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# Paths and schema constants
# ---------------------------------------------------------------------------

PROJECT = Path(__file__).resolve().parent.parent
WORK = PROJECT / "work" / "w4_mc"
SPEC = PROJECT / "specs" / "mc_innovation_schema.yaml"
NORMALIZED = PROJECT / "data" / "normalized_chars.tsv.gz"
SUBGROUP_MAP = PROJECT / "data" / "subgroup_fix_map.json"
Hakka_DB = PROJECT.parent / "hakka" / "python" / "src" / "pyhakka" / "data" / "hakka.sqlite3"
SHARED = PROJECT.parent / "sinitic-lexicon-skills" / "shared"
GY_CSV = SHARED / "cache" / "廣韻.csv"
YITIZI = SHARED / "cache" / "yitizi.txt"
JIH = SHARED / "cache" / "JihThex.csv"
THAJIH = SHARED / "cache" / "ThaJihThex.csv"
STCHAR = SHARED / "cache" / "STCharacters.txt"
SOUND_LAWS = PROJECT.parent / "Hakka-TshetUinh" / "synthesis" / "sound_laws.md"

ALIGNED_COLUMNS = [
    "dialect_slug", "char", "seq", "clts_bipa", "clts_broad", "onset",
    "medial", "nucleus", "coda", "tone_class", "tone_contour", "mc_pos",
    "mc_initial", "mc_voicing", "mc_she", "mc_division", "mc_kaihe",
    "mc_tone", "em_posterior", "via_variant", "is_strict_1to1",
]
INNOVATION_COLUMNS = [
    "dialect_slug", "feature_id", "state_code", "dominant_reflex",
    "support_count", "total_count", "dominant_ratio", "secondary_reflex",
    "secondary_ratio", "entropy_bits",
]
DOMAINS = ["tone", "initial", "final", "coda", "isogloss"]
DOMAIN_GROUPS = ["tone", "initial", "final_and_coda", "isogloss"]
TIER_ORDER = ["core", "standard", "taiwan", "mcpdict"]
MISSING = "?"

# Guangyun 十六攝 rhyme-group membership (mirrors shared/phon_utils.py)
YUN_TO_SHE: Dict[str, str] = {}
for _she, _yuns in {
    "通": "東冬鍾屋沃燭董腫送宋用",
    "江": "江講絳覺",
    "止": "支脂之微紙旨止尾寘至志未",
    "遇": "魚虞模語麌姥御遇暮",
    "蟹": "齊祭泰佳皆夬灰咍廢薺駭賄海霽卦怪代隊",
    "臻": "真諄臻文殷欣魂痕軫準吻隱混很震稕問焮慁恨質術櫛物迄沒",
    "山": "寒桓刪山先仙元旱緩潸產銑獮阮翰換諫襉霰線願曷末黠鎋屑薛月",
    "效": "豪肴宵蕭皓巧小篠號效笑嘯",
    "果": "歌戈哿果箇過",
    "假": "麻馬禡",
    "宕": "陽唐養蕩漾宕藥鐸",
    "梗": "庚耕清青梗耿靜迥映諍勁徑陌麥昔錫",
    "曾": "蒸登拯等證嶝職德",
    "流": "尤侯幽有厚黝宥候幼",
    "深": "侵寢沁緝",
    "咸": "覃談鹽添咸銜嚴凡感敢琰忝豏檻儼范勘闞豔㮇陷鑑釅梵合盍葉怗洽狎業乏",
}.items():
    for _y in _yuns:
        YUN_TO_SHE[_y] = _she

QINGZHUO: Dict[str, str] = {}
for _m in "幫端知精莊章見影心生書曉":
    QINGZHUO[_m] = "全清"
for _m in "滂透徹清初昌溪":
    QINGZHUO[_m] = "次清"
for _m in "並定澄從邪崇俟常船羣匣":
    QINGZHUO[_m] = "全濁"
for _m in "明泥孃來日疑云以":
    QINGZHUO[_m] = "次濁"

MU_TO_ZU = {
    "幫": "幫", "滂": "幫", "並": "幫", "明": "幫",
    "端": "端", "透": "端", "定": "端", "泥": "端",
    "知": "知", "徹": "知", "澄": "知", "孃": "知",
    "精": "精", "清": "精", "從": "精", "心": "精", "邪": "精",
    "莊": "莊", "初": "莊", "崇": "莊", "生": "莊", "俟": "莊",
    "章": "章", "昌": "章", "常": "章", "書": "章", "船": "章",
    "見": "見", "溪": "見", "羣": "見", "疑": "見",
    "影": "影", "曉": "影", "匣": "影", "云": "影",
    "來": None, "日": None, "以": None,
}
MU_TO_YIN = {
    **{m: "脣" for m in "幫滂並明"},
    **{m: "舌" for m in "端透定泥知徹澄孃來"},
    **{m: "齒" for m in "精清從心邪莊初崇生俟章昌常書船日"},
    **{m: "牙" for m in "見溪羣疑"},
    **{m: "喉" for m in "影曉匣云以"},
}
PLACE_GRP = {}
for _m in "幫滂並明":
    PLACE_GRP[_m] = "唇"
for _m in "見溪羣疑影曉匣云以":
    PLACE_GRP[_m] = "牙喉"
for _m in "端透定泥知徹澄孃精清從心邪莊初崇生俟章昌常書船日來":
    PLACE_GRP[_m] = "舌齒"

HANZI_RE = re.compile(r"[\u3400-\u9fff\U00020000-\U000323af]")

POS_RE = re.compile(
    r"^([幫滂並明端透定泥知徹澄孃精清從心邪莊初崇生俟章昌常書船日見溪羣疑影曉匣云以來])"
    r"([開合])?([一二三四])([ABC])?(.+)([平上去入])$"
)

# ---------------------------------------------------------------------------
# Reflex normalisation
# ---------------------------------------------------------------------------

VOICED_OBSTRUENTS = {
    "b", "d", "ɖ", "ɡ", "g", "ɟ", "dz", "dʐ", "dʑ", "dʒ", "v", "ð",
    "z", "ʐ", "ʑ", "ʒ", "ɦ", "ɣ", "β", "ɸ",
}
FRICATIVES = {
    "f", "s", "ɕ", "ʃ", "ʂ", "θ", "ɸ", "x", "h", "ç", "ç", "χ", "ħ",
}
NASALS = {"m", "n", "ŋ", "ɲ", "ɳ", "ɴ"}
LATERALS = {"l", "ɭ", "ʎ"}
APPROXIMANTS = {"j", "w", "ʋ", "ɹ", "ɻ", "ɥ", "∅"}
UNASPIRATED = {"p", "t", "ʈ", "k", "ts", "tʃ", "ʈʂ", "tɕ", "c", "ȶ", "ʔ", "q"}
RETROFLEX = {"ʈ", "ʈʰ", "ɖ", "ʈʂ", "ʈʂʰ", "ɖʐ", "ʂ", "ʐ", "ɻ", "ɹ"}
POSTALVEOLAR = {"tʃ", "tʃʰ", "dʒ", "ʃ", "ʒ"}
PALATAL = {"tɕ", "tɕʰ", "dʑ", "ɕ", "ʑ", "ȶ", "ȶʰ", "c", "cʰ", "ɟ", "ç", "ɲ"}
ALVEOLAR = {"ts", "tsʰ", "dz", "s", "z", "t", "tʰ", "d", "n", "l", "ɬ"}
DENTAL = {"t̪", "t̪ʰ", "d̪", "n̪", "l̪", "θ", "ð"}
VELAR = {"k", "kʰ", "ɡ", "g", "ŋ", "x", "ɣ", "ɠ"}
LABIAL = {"p", "pʰ", "b", "m", "f", "v", "ʋ", "ɸ", "β", "ɱ"}
GLOTTAL = {"h", "ɦ", "ʔ", "ħ"}

VOWEL_MAP = {
    "a": "a", "ɑ": "a", "ɑ̟": "a", "ɐ": "a", "æ": "a", "ʌ": "a",
    "ɒ": "ɔ", "ɔ": "ɔ", "o": "o", "ɵ": "o",
    "e": "e", "ɛ": "e", "ə": "e", "ɤ": "e", "ɘ": "e", "ɜ": "e",
    "i": "i", "ɪ": "i", "u": "u", "ʊ": "u",
    "y": "y", "ʉ": "y", "ø": "ø", "œ": "ø",
    "ɿ": "ɿ", "ʅ": "ɿ", "ɯ": "ɿ", "ʮ": "ɿ", "ʯ": "ɿ",
}
SYLLABIC_NUCLEI = {"m̩", "n̩", "ŋ̍", "l̩", "r̩", "v̩", "ʋ̩", "ȵ̍"}


def _first_token(s: str) -> str:
    t = (s or "").strip()
    return t.split()[0] if t else ""


def _last_token(s: str) -> str:
    t = (s or "").strip()
    return t.split()[-1] if t else ""


def norm_onset(s: str) -> str:
    """Canonical onset spelling (spaces collapsed, ȵ unified to ɲ)."""
    t = " ".join((s or "").replace("ȵ", "ɲ").replace("ç", "ç").split())
    return t


def coda_class(coda: str, nucleus: str = "") -> str:
    """Coarse coda class used by the innovation features."""
    c = _last_token(coda).replace("ȵ", "ɲ")
    if "̃" in (nucleus or "") and c == "":
        return "NASAL_V"
    if c in {"p", "t", "k"}:
        return {"p": "P", "t": "T", "k": "K"}[c]
    if c == "ʔ":
        return "GLOTTAL"
    if c in {"m", "n", "ŋ"}:
        return {"m": "M", "n": "N", "ŋ": "NG"}[c]
    if c in {"", "i", "u", "ɯ", "o", "e", "a", "ɔ", "ɪ", "ʊ", "y", "ʉ"}:
        return "ZERO"
    return "OTHER"


def rhyme_shape(medial: str, nucleus: str, coda: str) -> str:
    """Canonical, vowel-normalised rhyme shape (e.g. ``iaŋ``, ``oi``, ``ɿ``)."""
    med = (medial or "").strip()
    nuc = (nucleus or "").strip()
    if nuc in SYLLABIC_NUCLEI or nuc == "":
        return "SYL"
    nasalised = "̃" in nuc
    base = nuc.replace("̃", "")
    v = VOWEL_MAP.get(base, base)
    if v not in {"a", "ɔ", "o", "e", "i", "u", "y", "ø", "ɿ"}:
        return "OTHER"
    c = _last_token(coda)
    if c == "ɯ":
        c = "u"
    out = med + v
    if c in {"i", "u"}:
        return out + c
    if c in {"p", "t", "k", "ʔ", "m", "n", "ŋ"}:
        return out + c
    if c == "":
        return out + ("~" if nasalised else "")
    if c in {"o", "e", "a", "ɔ", "ɪ", "ʊ", "y", "ʉ"}:
        return out + c
    return "OTHER"


def onset_category(onset: str) -> str:
    """Aspiration/phonation class of an onset."""
    o = norm_onset(onset)
    if not o:
        return "APPROX"
    if "ʰ" in o:
        return "ASP"
    first = o.split()[0]
    if first in VOICED_OBSTRUENTS:
        return "VOICED"
    if first in FRICATIVES:
        return "FRIC"
    if first in NASALS:
        return "NASAL"
    if first in LATERALS:
        return "LATERAL"
    if first in APPROXIMANTS:
        return "APPROX"
    if first in UNASPIRATED:
        return "UNASP"
    return "OTHER"


def onset_place(onset: str) -> str:
    o = norm_onset(onset)
    if not o:
        return "ZERO"
    toks = o.split()
    if any(t in RETROFLEX or t.startswith(("ɹ", "ɻ")) for t in toks):
        return "RETROFLEX"
    first = toks[0]
    if first in POSTALVEOLAR:
        return "POSTALVEOLAR"
    if first in PALATAL:
        return "PALATAL"
    if first in ALVEOLAR:
        return "ALVEOLAR"
    if first in DENTAL:
        return "DENTAL"
    if first in VELAR:
        return "VELAR"
    if first in LABIAL:
        return "LABIAL"
    if first in GLOTTAL:
        return "GLOTTAL"
    return "OTHER"


def onset_labial(onset: str) -> str:
    o = norm_onset(onset)
    toks = o.split()
    if not toks:
        return "ZERO"
    if "f" in toks:
        return "F"
    if any(t in {"v", "ʋ", "β"} for t in toks):
        return "V"
    first = toks[0]
    if first == "pʰ":
        return "ASP"
    if first in {"p", "b"}:
        return "P"
    if first == "m":
        return "M"
    return "OTHER"


def onset_sonorant(onset: str) -> str:
    o = norm_onset(onset)
    toks = o.split()
    if not toks:
        return "ZERO"
    first = toks[0]
    if first in {"n", "ɲ", "ɳ", "ȵ"}:
        return "N"
    if first in {"l", "ɭ", "ʎ"}:
        return "L"
    if first in {"ŋ", "ɴ"}:
        return "NG"
    if first in {"m"}:
        return "M"
    if first in APPROXIMANTS or first == "ʔ":
        return "ZERO"
    return "OTHER"


def onset_velar(onset: str) -> str:
    o = norm_onset(onset)
    toks = o.split()
    if not toks:
        return "ZERO"
    first = toks[0]
    if first in {"k", "kʰ", "ɡ", "g", "ŋ", "x", "ɣ"}:
        return "VELAR"
    if first in PALATAL:
        return "PALATAL"
    if first in POSTALVEOLAR:
        return "POSTALVEOLAR"
    if first in {"h", "ɦ", "f", "v", "s", "z", "ʂ", "ʐ", "ɕ", "ʑ"}:
        return "FRIC"
    return "OTHER"


def onset_fricative_labial(onset: str) -> str:
    o = norm_onset(onset)
    toks = o.split()
    if not toks:
        return "ZERO"
    if "f" in toks:
        return "F"
    if any(t in {"v", "ʋ", "β"} for t in toks):
        return "V"
    if toks[0] in {"h", "x", "ɦ", "ç"}:
        return "H"
    if toks[0] in {"k", "kʰ", "ɡ", "g"}:
        return "K"
    return "OTHER"


def onset_ri(onset: str) -> str:
    o = norm_onset(onset)
    toks = o.split()
    if not toks:
        return "ZERO"
    first = toks[0]
    if first == "ŋ":
        return "NG"
    if first in {"n", "ɲ", "ɳ"}:
        return "N"
    if first in {"ʐ", "ʒ", "z", "ʑ", "s", "ʃ", "ɕ"}:
        return "FRIC"
    if first in APPROXIMANTS or first == "ʔ":
        return "ZERO"
    return "OTHER"


def onset_ying(onset: str) -> str:
    o = norm_onset(onset)
    toks = o.split()
    if not toks:
        return "ZERO"
    first = toks[0]
    if first in {"v", "ʋ", "β"}:
        return "V"
    if first in {"w", "u"}:
        return "W"
    if first in {"j", "i"}:
        return "J"
    if first in {"", "ʔ", "ɦ", "h"}:
        return "ZERO"
    return "OTHER"


def entropy_bits(counter: Counter) -> float:
    total = sum(counter.values())
    if total <= 0:
        return 0.0
    h = 0.0
    for key in sorted(counter, key=lambda x: (str(x), str(type(x)))):
        n = counter[key]
        if n > 0:
            p = n / total
            h -= p * math.log2(p)
    return h


def _fmt(x: float) -> str:
    return f"{x:.6f}"


# ---------------------------------------------------------------------------
# Middle Chinese table
# ---------------------------------------------------------------------------

class MCPosition(NamedTuple):
    idx: int
    xy: str
    pos: str
    mu: str
    zu: str
    yin: str
    qz: str
    hu: str
    deng: str
    lei: str
    yun: str
    diao: str
    she: str
    ini_ctx: int
    fin_ctx: int
    tone_ctx: int


def _xy_sort_key(xy: str) -> Tuple[int, str]:
    m = re.match(r"^(\d+)(.*)$", xy)
    if not m:
        return (10**9, xy)
    return (int(m.group(1)), m.group(2))


def _project_relative(path: Path) -> str:
    """Stable relative path for catalog inputs (no local absolute paths)."""
    resolved = path.resolve()
    try:
        return resolved.relative_to(PROJECT).as_posix()
    except ValueError:
        try:
            return "../" + resolved.relative_to(PROJECT.parent).as_posix()
        except ValueError:
            return str(path)


def load_mc() -> Tuple[List[MCPosition], Dict[str, Tuple[int, ...]]]:
    """Load Guangyun positions and index them by character."""
    raw: Dict[str, Dict[str, Any]] = {}
    char_xy: Dict[str, List[str]] = defaultdict(list)
    with GY_CSV.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            ch_raw = (r.get("字頭") or "").strip()
            pos = (r.get("音韻地位") or "").strip()
            xy = (r.get("小韻號") or "").strip()
            m = POS_RE.match(pos)
            hm = HANZI_RE.search(ch_raw)
            if not hm or not m or not xy:
                continue
            ch = hm.group(0)
            mu, hu, deng, lei, yun, diao = m.groups()
            if xy not in raw:
                raw[xy] = dict(
                    xy=xy, pos=pos, mu=mu, zu=MU_TO_ZU.get(mu) or "",
                    yin=MU_TO_YIN.get(mu, ""), qz=QINGZHUO[mu],
                    hu=hu or "", deng=deng, lei=lei or "", yun=yun,
                    diao=diao, she=YUN_TO_SHE.get(yun[0], ""),
                )
            char_xy[ch].append(xy)

    # Context ids are assigned in sorted order for determinism.
    ini_keys, fin_keys, tone_keys = set(), set(), set()
    for e in raw.values():
        ini_keys.add((e["mu"], "三" if e["deng"] == "三" else "非三",
                      e["hu"] if e["mu"] in "見溪羣疑影曉匣" else ""))
        fin_keys.add((e["hu"], e["deng"], e["yun"],
                      "入" if e["diao"] == "入" else "舒", PLACE_GRP[e["mu"]]))
        tone_keys.add((e["qz"], e["diao"]))
    ini_id = {k: i for i, k in enumerate(sorted(ini_keys))}
    fin_id = {k: i for i, k in enumerate(sorted(fin_keys))}
    tone_id = {k: i for i, k in enumerate(sorted(tone_keys))}

    positions: List[MCPosition] = []
    xy_to_idx: Dict[str, int] = {}
    for xy in sorted(raw, key=_xy_sort_key):
        e = raw[xy]
        idx = len(positions)
        xy_to_idx[xy] = idx
        positions.append(MCPosition(
            idx=idx, xy=xy, pos=e["pos"], mu=e["mu"], zu=e["zu"],
            yin=e["yin"], qz=e["qz"], hu=e["hu"], deng=e["deng"],
            lei=e["lei"], yun=e["yun"], diao=e["diao"], she=e["she"],
            ini_ctx=ini_id[(e["mu"], "三" if e["deng"] == "三" else "非三",
                            e["hu"] if e["mu"] in "見溪羣疑影曉匣" else "")],
            fin_ctx=fin_id[(e["hu"], e["deng"], e["yun"],
                            "入" if e["diao"] == "入" else "舒", PLACE_GRP[e["mu"]])],
            tone_ctx=tone_id[(e["qz"], e["diao"])],
        ))
    char_pos = {
        ch: tuple(sorted({xy_to_idx[x] for x in xys}, key=lambda i: _xy_sort_key(positions[i].xy)))
        for ch, xys in char_xy.items()
    }
    return positions, char_pos


def load_variants() -> Tuple[
    Dict[str, Tuple[str, ...]],
    Dict[str, Tuple[str, ...]],
]:
    """Load orthographic variants in two evidence tiers.

    Returns ``(equivalence, overlap)`` adjacency maps.  Equivalence contains
    full glyph equivalence (YITIZI ``=`` groups, JihThex 全等), JihThex
    simplified/traditional forms, 其他異體, and OpenCC's ST bridge.  Overlap
    contains YITIZI's non-``=`` groups and JihThex's 語義交疊 column; these can
    supply a missing reading (e.g. 㨾 for 樣) but must receive a lower prior.

    Inline YITIZI comments are stripped before parsing: they contain example
    prose whose Hanzi previously leaked into the adjacency.
    """
    equivalent: Dict[str, set] = defaultdict(set)
    overlap: Dict[str, set] = defaultdict(set)
    if YITIZI.exists():
        for line in YITIZI.read_text(encoding="utf-8").splitlines():
            s = line.split("#", 1)[0].strip()
            if not s or ">" in s:
                continue
            is_equiv = s.startswith("=")
            chars = s.lstrip("=")
            if len(chars) < 2:
                continue
            han = [c for c in chars if HANZI_RE.fullmatch(c)]
            target = equivalent if is_equiv else overlap
            for c in han:
                target[c].update(x for x in han if x != c)
    for path in (JIH, THAJIH):
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#"):
                continue
            cols = line.split(",")
            if len(cols) < 2 or len(cols[0]) != 1:
                continue
            c0 = cols[0]
            if path == JIH:
                # 字, 全等, 語義交疊, 簡體, 繁體
                equiv_cells = [cols[1]] + cols[3:]
                overlap_cells = [cols[2]]
            else:
                equiv_cells = cols[1:]
                overlap_cells = []
            for cell in equiv_cells:
                for v in cell:
                    if HANZI_RE.fullmatch(v) and v != c0:
                        equivalent[c0].add(v)
                        equivalent[v].add(c0)
            for cell in overlap_cells:
                for v in cell:
                    if HANZI_RE.fullmatch(v) and v != c0:
                        overlap[c0].add(v)
                        overlap[v].add(c0)
    # OpenCC simplified -> traditional bridge.
    if STCHAR.exists():
        for line in STCHAR.read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) >= 2 and len(parts[0]) == 1:
                s = parts[0]
                for v in parts[1].split():
                    if len(v) == 1:
                        equivalent[s].add(v)
    return (
        {k: tuple(sorted(v)) for k, v in equivalent.items()},
        {k: tuple(sorted(v)) for k, v in overlap.items()},
    )


# ---------------------------------------------------------------------------
# Readings
# ---------------------------------------------------------------------------

class Reading(NamedTuple):
    char: str
    seq: int
    bipa: str
    broad: str
    onset: str
    medial: str
    nucleus: str
    coda: str
    tone: str
    contour: str
    source: str
    tier: str


def load_forms() -> Dict[Tuple[str, str, int], Optional[str]]:
    con = sqlite3.connect(str(Hakka_DB))
    try:
        cur = con.cursor()
        out: Dict[Tuple[str, str, int], Optional[str]] = {}
        for slug, ch, seq, form in cur.execute(
            "select d.slug, c.char, c.seq, c.form "
            "from char_readings c join dialects d on d.id = c.dialect_id "
            "where c.form is not null"
        ):
            out[(slug, ch, int(seq))] = form
        return out
    finally:
        con.close()


def load_readings(
    forms: Dict[Tuple[str, str, int], Optional[str]],
    keep_slugs: Optional[set] = None,
) -> Tuple[Dict[str, List[Reading]], Dict[str, int]]:
    """Read the frozen table, apply schema filters, and group by dialect."""
    rows_by: Dict[str, List[Reading]] = defaultdict(list)
    stats = Counter()
    with gzip.open(NORMALIZED, "rt", encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f, delimiter="\t")
        for r in rd:
            slug = r["dialect_slug"]
            if keep_slugs is not None and slug not in keep_slugs:
                continue
            stats["read"] += 1
            ch = (r.get("char") or "").strip()
            tier = r.get("tier") or ""
            if r.get("is_dirty") == "1" and (r.get("clts_bipa") or "") == "":
                stats["skip_dirty_empty"] += 1
                continue
            if r.get("is_multisyllable") == "1":
                stats["skip_multisyllable"] += 1
                continue
            if not (r.get("clts_bipa") or "").strip():
                stats["skip_empty_bipa"] += 1
                continue
            if not ch or len(ch) != 1 or ch == "□":
                stats["skip_non_hanzi"] += 1
                continue
            form = forms.get((slug, ch, int(r.get("seq") or 0)))
            if form == "簡" and tier in {"core", "standard", "taiwan"}:
                stats["skip_simplified_form"] += 1
                continue
            onset = (r.get("onset") or "").strip()
            medial = (r.get("medial") or "").strip()
            nucleus = (r.get("nucleus") or "").strip()
            coda = (r.get("coda") or "").strip()
            if not nucleus:
                stats["skip_no_nucleus"] += 1
                continue
            rows_by[slug].append(Reading(
                char=ch, seq=int(r.get("seq") or 0),
                bipa=(r.get("clts_bipa") or "").strip(),
                broad=(r.get("clts_broad") or "").strip(),
                onset=onset, medial=medial, nucleus=nucleus, coda=coda,
                tone=(r.get("tone_class") or "").strip(),
                contour=(r.get("tone_contour") or "").strip(),
                source=(r.get("source") or "").strip(),
                tier=tier,
            ))
            stats["kept"] += 1
            stats[f"tier:{tier}"] += 1
    return dict(rows_by), dict(stats)


def add_meixian_slices(rows_by: Dict[str, List[Reading]]) -> None:
    base = rows_by.get("meixian", [])
    rows_by["meixian-1995"] = [r for r in base if "梅縣詞典" in r.source]
    rows_by["meixian-2020"] = [r for r in base if "標準音詞典" in r.source]


# ---------------------------------------------------------------------------
# EM alignment
# ---------------------------------------------------------------------------

class CandidateSet(NamedTuple):
    indices: Tuple[int, ...]
    own_indices: Tuple[int, ...]
    priors: Tuple[float, ...]
    via_any: int


EQUIVALENT_PRIOR = 0.25
OVERLAP_PRIOR = 0.05


def make_candidate_lookup(
    char_pos: Dict[str, Tuple[int, ...]],
    equivalent: Dict[str, Tuple[str, ...]],
    overlap: Dict[str, Tuple[str, ...]],
):
    """Return a memoised candidate set for each character.

    A character's own Guangyun positions are always retained.  Positions from
    full-equivalence variants and simplified/traditional forms are added even
    when the character already has its own positions (e.g. 為 gains 去聲 from
    爲).  Overlap variants are retained as a weaker tier so that they can fill
    genuine coverage gaps without easily overriding own-character readings.
    """
    cache: Dict[str, CandidateSet] = {}

    def get(ch: str) -> CandidateSet:
        hit = cache.get(ch)
        if hit is not None:
            return hit
        own = char_pos.get(ch, ())
        own_set = set(own)
        equivalent_extra: set[int] = set()
        for v in equivalent.get(ch, ()):
            equivalent_extra.update(char_pos.get(v, ()))
        overlap_extra: set[int] = set()
        for v in overlap.get(ch, ()):
            overlap_extra.update(char_pos.get(v, ()))
        idxs = own_set | equivalent_extra | overlap_extra
        out = tuple(sorted(idxs))
        priors = tuple(
            1.0
            if idx in own_set
            else EQUIVALENT_PRIOR
            if idx in equivalent_extra
            else OVERLAP_PRIOR
            for idx in out
        )
        candidate_set = CandidateSet(
            indices=out,
            own_indices=tuple(own),
            via_any=1 if (idxs - set(own)) else 0,
            priors=priors,
        )
        cache[ch] = candidate_set
        return candidate_set

    return get


def em_align_lect(
    rows: Sequence[Reading],
    positions: Sequence[MCPosition],
    get_cand,
) -> List[Tuple[Reading, MCPosition, float, int]]:
    """Three-round unsupervised EM alignment for one lect.

    Returns ``(reading, position, posterior, strict_1to1)`` tuples.  Candidates
    are deduplicated by Guangyun 小韻; posterior ties break toward the lower
    (earlier) 小韻 number.
    """
    reading_count: Counter = Counter(r.char for r in rows)
    items: List[
        Tuple[str, str, str, Tuple[int, ...], str, Tuple[float, ...]]
    ] = []
    for r in rows:
        candidate_set = get_cand(r.char)
        cands = candidate_set.indices
        if not cands:
            continue
        onset = norm_onset(r.onset)
        fin = r.medial + r.nucleus + _last_token(r.coda)
        items.append(
            (onset, fin, r.tone, cands, r.char, candidate_set.priors)
        )
    if not items:
        return []

    # Initialise from the own-vs-variant prior.
    weights: List[List[float]] = []
    for _, _, _, _cands, _, priors in items:
        total = sum(priors) or 1.0
        weights.append([w / total for w in priors])
    n_ini = max((p.ini_ctx for p in positions), default=0) + 1
    n_fin = max((p.fin_ctx for p in positions), default=0) + 1
    n_tone = max((p.tone_ctx for p in positions), default=0) + 1

    for _round in range(3):
        ci = [Counter() for _ in range(n_ini)]
        cf = [Counter() for _ in range(n_fin)]
        ct = [Counter() for _ in range(n_tone)]
        for (onset, fin, tone, cands, _ch, _priors), ws in zip(items, weights):
            for pos_idx, w in zip(cands, ws):
                p = positions[pos_idx]
                ci[p.ini_ctx][onset] += w
                cf[p.fin_ctx][fin] += w
                ct[p.tone_ctx][tone] += w
        ci_tot = [sum(c.values()) for c in ci]
        cf_tot = [sum(c.values()) for c in cf]
        ct_tot = [sum(c.values()) for c in ct]
        new_weights: List[List[float]] = []
        for onset, fin, tone, cands, _ch, priors in items:
            ws: List[float] = []
            for pos_idx, prior in zip(cands, priors):
                p = positions[pos_idx]
                pi = (ci[p.ini_ctx][onset] + 0.1) / (ci_tot[p.ini_ctx] + 2.0)
                pf = (cf[p.fin_ctx][fin] + 0.1) / (cf_tot[p.fin_ctx] + 5.0)
                pt = (ct[p.tone_ctx][tone] + 0.1) / (ct_tot[p.tone_ctx] + 1.0)
                ws.append(pi * pf * pt * prior)
            tot = sum(ws) or 1.0
            new_weights.append([w / tot for w in ws])
        weights = new_weights

    aligned: List[Tuple[Reading, MCPosition, float, int]] = []
    item_i = 0
    for r in rows:
        candidate_set = get_cand(r.char)
        cands = candidate_set.indices
        if not cands:
            continue
        ws = weights[item_i]
        item_i += 1
        best = min(
            range(len(cands)),
            key=lambda i: (-ws[i], _xy_sort_key(positions[cands[i]].xy)),
        )
        strict = 1 if (len(cands) == 1 and reading_count[r.char] == 1) else 0
        aligned.append((r, positions[cands[best]], ws[best], strict))
    return aligned


# ---------------------------------------------------------------------------
# Per-lect aggregate profile
# ---------------------------------------------------------------------------

class Profile:
    """Aggregated, feature-ready counts for one lect."""

    __slots__ = (
        "slug", "tone", "initial", "coda", "final", "all_tone", "all_onset",
        "all_coda", "coda_ru", "coda_shu", "total", "y_count", "nasalized",
        "medial_i", "deng34", "medial_u", "hu_he", "voiced_total", "voiced_retained",
        "aligned_rows", "input_rows", "mean_posterior", "strict_rows",
    )

    def __init__(self, slug: str):
        self.slug = slug
        self.tone: Dict[Tuple[str, str], Counter] = defaultdict(Counter)
        self.initial: Dict[Tuple[str, str, str, str, str], Counter] = defaultdict(Counter)
        self.coda: Dict[Tuple[str, str, str, str], Counter] = defaultdict(Counter)
        self.final: Dict[Tuple[str, str, str, str, str, str, str], Counter] = defaultdict(Counter)
        self.all_tone: Counter = Counter()
        self.all_onset: Counter = Counter()
        self.all_coda: Counter = Counter()
        self.coda_ru: Counter = Counter()
        self.coda_shu: Counter = Counter()
        self.total = 0
        self.y_count = 0
        self.nasalized = 0
        self.medial_i = 0
        self.deng34 = 0
        self.medial_u = 0
        self.hu_he = 0
        self.voiced_total = 0
        self.voiced_retained = 0
        self.aligned_rows = 0
        self.input_rows = 0
        self.mean_posterior = 0.0
        self.strict_rows = 0

    def tone_anchor(self, diao: str) -> Optional[str]:
        return top_key(self.tone.get((diao, "全清"), Counter()))


def tone_sort_key(t: str):
    m = re.match(r"^(\d+)(.*)$", str(t))
    if m:
        return (int(m.group(1)), m.group(2))
    return (10**6, str(t))


def top_key(counter: Counter) -> Optional[str]:
    if not counter:
        return None
    return sorted(counter.items(), key=lambda kv: (-kv[1], tone_sort_key(kv[0])))[0][0]


def build_profile(
    slug: str,
    aligned: Sequence[Tuple[Reading, MCPosition, float, int]],
    input_rows: int,
    tone_exclude: Optional[set] = None,
) -> Profile:
    p = Profile(slug)
    tone_exclude = tone_exclude or set()
    p.input_rows = input_rows
    p.aligned_rows = len(aligned)
    if not aligned:
        return p
    p.mean_posterior = sum(a[2] for a in aligned) / len(aligned)
    p.strict_rows = sum(1 for a in aligned if a[3])

    cells: Counter = Counter()
    for r, pos, _post, _strict in aligned:
        onset = norm_onset(r.onset)
        cc = coda_class(r.coda, r.nucleus)
        sh = rhyme_shape(r.medial, r.nucleus, r.coda)
        cells[(pos.mu, pos.lei, pos.deng, pos.hu, pos.yun, pos.she,
               pos.diao, pos.qz, onset, cc, sh, r.tone, r.medial, r.nucleus)] += 1

    for key, n in sorted(cells.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
        (mu, lei, deng, hu, yun, she, diao, qz,
         onset, cc, sh, tone, medial, nucleus) = key
        if tone not in tone_exclude:
            p.tone[(diao, qz)][tone] += n
            p.all_tone[tone] += n
        p.initial[(mu, lei, deng, hu, diao)][onset] += n
        p.coda[(she, deng, hu, diao)][cc] += n
        # Rhyme-quality features are about 舒聲 vowels; a 舒聲 MC position with
        # a modern stop coda is a phonotactic mismatch (usually a polyphone
        # misalignment), so it is kept in the aligned table but not used here.
        if diao == "入" or cc not in ("P", "T", "K"):
            p.final[(mu, she, yun, deng, hu, lei, diao)][sh] += n
        p.all_onset[onset] += n
        p.all_coda[cc] += n
        if diao == "入":
            p.coda_ru[cc] += n
        else:
            p.coda_shu[cc] += n
        p.total += n
        if medial == "y" or sh.startswith(("y", "ø")):
            p.y_count += n
        if "~" in sh or "̃" in nucleus:
            p.nasalized += n
        if deng in ("三", "四") and hu in ("開", ""):
            p.deng34 += n
            if medial == "i":
                p.medial_i += n
        if hu == "合":
            p.hu_he += n
            # A 合口 reflex may surface as a u-medial or as a rounded nucleus
            # (u/o/ɔ/y/ø); both count as preservation of the 合口 feature.
            if medial == "u" or sh.startswith(("u", "o", "ɔ", "y", "ø")):
                p.medial_u += n
        if qz == "全濁":
            p.voiced_total += n
            if onset_category(onset) == "VOICED":
                p.voiced_retained += n
    return p


# ---------------------------------------------------------------------------
# Feature catalogue
# ---------------------------------------------------------------------------

def code(cid: str, label: str, description: str) -> Dict[str, str]:
    return {"code_id": cid, "label": label, "description": description}


MIXED = code("MIXED", "mixed / no dominant reflex",
             "No single reflex reaches the 40% threshold; top two variants are retained as a mixed state.")

TONE_VOICELESS_CODES = [
    code("CANON", "canonical voiceless reflex",
         "The cell's dominant tone equals the lect's own 清-anchor for this 調類."),
    code("TO_PING", "merged with 平清 anchor", "Dominant tone equals the 平·全清 anchor (陰平)."),
    code("TO_SHANG", "merged with 上清 anchor", "Dominant tone equals the 上·全清 anchor (陰上)."),
    code("TO_QU", "merged with 去清 anchor", "Dominant tone equals the 去·全清 anchor (陰去)."),
    code("TO_RU", "merged with 入清 anchor", "Dominant tone equals the 入·全清 anchor (陰入)."),
    code("INDEP", "independent register tone",
         "Dominant tone is not any of the four 清-anchors; the cell has its own register tone."),
    MIXED,
]
TONE_VOICED_CODES = [c for c in TONE_VOICELESS_CODES if c["code_id"] != "CANON"]

ASP_CODES = [
    code("ASP", "aspirated obstruent", "Dominant reflex is aspirated (pʰ/tʰ/kʰ/tsʰ/tɕʰ/...)."),
    code("UNASP", "unaspirated obstruent", "Dominant reflex is a voiceless unaspirated obstruent."),
    code("VOICED", "voiced obstruent retained", "Dominant reflex preserves a voiced obstruent (b/d/ɡ/v/z/...)."),
    code("FRIC", "fricative reflex", "Dominant reflex is a fricative (s/ʃ/ɕ/f/h/...)."),
    code("OTHER", "other reflex", "A reflex outside the main obstruent classes."),
    MIXED,
]
LAB_CODES = [
    code("F", "labiodental f", "Reflex is labiodental [f]."),
    code("V", "labiodental v/ʋ", "Reflex is labiodental [v] or [ʋ]."),
    code("P", "bilabial stop", "Reflex remains bilabial [p]/[pʰ]/[b]."),
    code("M", "bilabial nasal", "Reflex remains bilabial nasal [m]."),
    code("ASP", "aspirated bilabial", "Reflex is aspirated bilabial [pʰ]."),
    code("OTHER", "other reflex", "A reflex outside the labial classes."),
    MIXED,
]
SON_CODES = [
    code("N", "alveolar/palatal nasal", "Reflex is [n]/[ɲ]/[ȵ]."),
    code("L", "lateral l", "Reflex is [l]."),
    code("NG", "velar nasal", "Reflex is [ŋ]."),
    code("M", "bilabial nasal", "Reflex is [m]."),
    code("ZERO", "zero / approximant", "Reflex is zero or a glide."),
    code("OTHER", "other reflex", "A reflex outside the nasal/lateral classes."),
    MIXED,
]
PLACE_CODES = [
    code("LABIAL", "labial", "Labial place (p/pʰ/b/m/f/v)."),
    code("DENTAL", "dental", "Dental place."),
    code("ALVEOLAR", "alveolar", "Alveolar place (ts/s/t/n/l)."),
    code("RETROFLEX", "retroflex", "Retroflex place (ʈʂ/ʂ/ʐ/ɻ)."),
    code("POSTALVEOLAR", "postalveolar", "Postalveolar place (tʃ/ʃ/ʒ)."),
    code("PALATAL", "alveolo-palatal / palatal", "Palatal place (tɕ/ɕ/c/ȶ)."),
    code("VELAR", "velar", "Velar place (k/kʰ/ŋ/x)."),
    code("GLOTTAL", "glottal", "Glottal place (h/ɦ/ʔ)."),
    code("ZERO", "zero onset", "No consonantal onset."),
    code("OTHER", "other reflex", "A reflex outside the place inventory."),
    MIXED,
]
VELAR_CODES = [
    code("VELAR", "velar stop retained", "Reflex remains velar (k/kʰ/ɡ)."),
    code("PALATAL", "palatalised", "Reflex is alveolo-palatal/palatal (tɕ/tɕʰ/ɕ/c)."),
    code("POSTALVEOLAR", "postalveolar", "Reflex is postalveolar (tʃ/tʃʰ/ʃ)."),
    code("FRIC", "fricative", "Reflex is a fricative (h/x/f/s)."),
    code("OTHER", "other reflex", "A reflex outside the velar/palatal classes."),
    MIXED,
]
FRIC_CODES = [
    code("F", "labiodental f", "Reflex is [f]."),
    code("V", "labiodental v/ʋ", "Reflex is [v]/[ʋ]."),
    code("H", "laryngeal fricative", "Reflex is [h]/[x]/[ɦ]."),
    code("K", "velar stop", "Reflex is velar [k]/[kʰ]/[ɡ]."),
    code("OTHER", "other reflex", "A reflex outside the expected classes."),
    MIXED,
]
RI_CODES = [
    code("NG", "velar nasal", "Reflex is [ŋ]."),
    code("N", "alveolar/palatal nasal", "Reflex is [n]/[ɲ]."),
    code("ZERO", "zero / glide", "Reflex is zero or a glide."),
    code("FRIC", "fricative/affricate", "Reflex is [ʐ]/[ʒ]/[z]/[s] or similar."),
    code("OTHER", "other reflex", "A reflex outside the main 日母 classes."),
    MIXED,
]
YING_CODES = [
    code("V", "labiodental v/ʋ", "Reflex is [v]/[ʋ]."),
    code("ZERO", "zero onset", "Reflex has no consonantal onset."),
    code("W", "labial glide w", "Reflex is [w]."),
    code("J", "palatal glide j", "Reflex is [j]."),
    code("OTHER", "other reflex", "A reflex outside the glide classes."),
    MIXED,
]

CODA_M_CODES = [
    code("M", "-m retained", "Dominant coda is bilabial nasal [m]."),
    code("N", "-m > -n", "Dominant coda is alveolar [n]."),
    code("NG", "-m > -ŋ", "Dominant coda is velar [ŋ]."),
    code("NASAL_V", "nasalised vowel", "The nasal coda is realised as vowel nasalisation."),
    code("ZERO", "coda lost", "The nasal coda is lost."),
    code("OTHER", "other coda", "A coda outside the nasal inventory."),
    MIXED,
]
CODA_N_CODES = [
    code("N", "-n retained", "Dominant coda is alveolar [n]."),
    code("NG", "-n > -ŋ", "Dominant coda is velar [ŋ]."),
    code("M", "-n > -m", "Dominant coda is bilabial [m]."),
    code("NASAL_V", "nasalised vowel", "The nasal coda is realised as vowel nasalisation."),
    code("ZERO", "coda lost", "The nasal coda is lost."),
    code("OTHER", "other coda", "A coda outside the nasal inventory."),
    MIXED,
]
CODA_NG_CODES = [
    code("NG", "-ŋ retained", "Dominant coda is velar [ŋ]."),
    code("N", "-ŋ > -n", "Dominant coda is alveolar [n] (fronting)."),
    code("M", "-ŋ > -m", "Dominant coda is bilabial [m]."),
    code("NASAL_V", "nasalised vowel", "The nasal coda is realised as vowel nasalisation."),
    code("ZERO", "coda lost", "The nasal coda is lost."),
    code("OTHER", "other coda", "A coda outside the nasal inventory."),
    MIXED,
]
CODA_P_CODES = [
    code("P", "-p retained", "Dominant coda is [p]."),
    code("T", "-p > -t", "Dominant coda is [t]."),
    code("K", "-p > -k", "Dominant coda is [k]."),
    code("GLOTTAL", "-p > -ʔ", "Dominant coda is glottal stop."),
    code("ZERO", "stop coda lost", "No stop coda remains."),
    code("OTHER", "other coda", "A coda outside the stop inventory."),
    MIXED,
]
CODA_T_CODES = [
    code("T", "-t retained", "Dominant coda is [t]."),
    code("P", "-t > -p", "Dominant coda is [p]."),
    code("K", "-t > -k", "Dominant coda is [k]."),
    code("GLOTTAL", "-t > -ʔ", "Dominant coda is glottal stop."),
    code("ZERO", "stop coda lost", "No stop coda remains."),
    code("OTHER", "other coda", "A coda outside the stop inventory."),
    MIXED,
]
CODA_K_CODES = [
    code("K", "-k retained", "Dominant coda is [k]."),
    code("T", "-k > -t", "Dominant coda is [t]."),
    code("P", "-k > -p", "Dominant coda is [p]."),
    code("GLOTTAL", "-k > -ʔ", "Dominant coda is glottal stop."),
    code("ZERO", "stop coda lost", "No stop coda remains."),
    code("OTHER", "other coda", "A coda outside the stop inventory."),
    MIXED,
]
STOP_INV_CODES = [
    code("PTK", "three stop codas", "At least three stop coda types are productively retained."),
    code("TWO_TYPES", "two stop codas", "Exactly two stop coda types are productively retained."),
    code("ONE_TYPE", "one stop coda", "Only one stop coda type is productively retained."),
    code("GLOTTAL_ONLY", "glottal only", "Only a glottal stop coda remains."),
    code("NONE", "no stop codas", "No stop codas remain."),
    MIXED,
]
NASAL_INV_CODES = [
    code("M_N_NG", "three nasal codas", "At least three nasal coda types are productively retained."),
    code("TWO_TYPES", "two nasal codas", "Exactly two nasal coda types are productively retained."),
    code("ONE_TYPE", "one nasal coda", "Only one nasal coda type is productively retained."),
    code("NONE", "no nasal codas", "No nasal codas remain."),
    MIXED,
]
GLOTTAL_CODES = [
    code("NONE", "absent", "Glottal stop is absent or below 1% of tokens."),
    code("MINOR", "minor", "Glottal stop occurs in 1–10% of tokens."),
    code("MAJOR", "major", "Glottal stop occurs in 10–50% of tokens."),
    code("DOMINANT", "dominant", "Glottal stop occurs in ≥50% of tokens."),
]
NASALV_CODES = [
    code("NONE", "absent", "Nasalised vowels are absent or below 1% of tokens."),
    code("MINOR", "minor", "Nasalised vowels occur in 1–10% of tokens."),
    code("MAJOR", "major", "Nasalised vowels occur in 10–50% of tokens."),
    code("DOMINANT", "dominant", "Nasalised vowels occur in ≥50% of tokens."),
]
LOSS_CODES = [
    code("RETAINED", "retained", "Fewer than 10% of 入聲 syllables lose their stop coda."),
    code("PARTIAL_LOSS", "partial loss", "10–40% of 入聲 syllables lose their stop coda."),
    code("MAJOR_LOSS", "major loss", "40–80% of 入聲 syllables lose their stop coda."),
    code("COMPLETE_LOSS", "complete loss", "≥80% of 入聲 syllables lose their stop coda."),
]
M_MERGER_CODES = [
    code("M_STABLE", "-m stable", "-m is retained in ≥90% of 深/咸 tokens."),
    code("PARTIAL_MERGER", "partial -m merger", "-m is retained in 50–90% of tokens."),
    code("MERGED", "-m merged", "-m is retained in <50% of tokens."),
    code("NO_M", "no -m tokens", "No -m tokens are available."),
]
NG_FRONT_CODES = [
    code("NG_STABLE", "-ŋ stable", "-ŋ is fronted to -n in <10% of 梗/曾 tokens."),
    code("PARTIAL_FRONTING", "partial fronting", "-ŋ is fronted in 10–50% of tokens."),
    code("FRONTED", "fronted", "-ŋ is fronted to -n in ≥50% of tokens."),
    code("NO_NG", "no -ŋ tokens", "No -ŋ tokens are available."),
]
RU_MANNER_CODES = [
    code("STOP_DOMINANT", "stop coda dominant", "≥50% of 入聲 tokens have a stop coda."),
    code("NASAL_DOMINANT", "nasal coda dominant", "≥50% of 入聲 tokens have a nasal coda."),
    code("OPEN_DOMINANT", "open syllable dominant", "≥50% of 入聲 tokens have no consonantal coda."),
    MIXED,
]
RU_LARYNGEAL_CODES = [
    code("STOP", "stop coda", "≥50% of 入聲 tokens end in p/t/k."),
    code("GLOTTAL", "glottal coda", "≥50% of 入聲 tokens end in ʔ."),
    code("OPEN", "open syllable", "≥50% of 入聲 tokens have no coda."),
    MIXED,
]
SYMMETRY_CODES = [
    code("SYMMETRIC", "symmetric m/p n/t ŋ/k", "All three nasal/stop place pairs are present."),
    code("PARTIAL", "partially symmetric", "Two of the three place pairs are present."),
    code("ASYMMETRIC", "asymmetric", "Only one place pair is present."),
    code("NO_STOPS", "no stop codas", "No stop coda is present."),
]

ISO_HAKKA_CODES = [
    code("FULL", "full Hakka core bundle", "All four core Hakka diagnostics are present."),
    code("STRONG", "strong Hakka core bundle", "Three of four diagnostics are present."),
    code("PARTIAL", "partial Hakka core bundle", "Two of four diagnostics are present."),
    code("WEAK", "weak Hakka core bundle", "One of four diagnostics is present."),
    code("NONE", "no Hakka core bundle", "None of the four diagnostics is present."),
]
ISO_TINGZHOU_CODES = [
    code("FULL", "full Tingzhou bundle", "Entering loss, 陰/陽去 split and nasalised vowels all present."),
    code("PARTIAL", "partial Tingzhou bundle", "Two of the three Tingzhou diagnostics are present."),
    code("WEAK", "weak Tingzhou bundle", "One Tingzhou diagnostic is present."),
    code("NONE", "no Tingzhou bundle", "No Tingzhou diagnostic is present."),
]
ISO_SHE_CODES = [
    code("HIGH", "high She-contact profile", "All four She/contact indicators are present."),
    code("MODERATE", "moderate She-contact profile", "Two or three indicators are present."),
    code("LOW", "low She-contact profile", "One indicator is present."),
    code("NONE", "no She-contact profile", "No indicator is present."),
]
ISO_YUE_CODES = [
    code("YUE_LIKE", "Yue-like", "Voiced-仄 unaspirated leak plus stop-coda retention."),
    code("MANDARIN_LIKE", "Mandarin-like", "Voiced-仄 unaspirated leak plus stop-coda loss."),
    code("HAKKA_LIKE", "Hakka-like", "Voiced-仄 aspiration plus stop-coda retention."),
    code("MIXED_LOSS", "mixed / reduced", "Voiced-仄 aspiration plus stop-coda loss."),
]
ISO_ASP_CODES = [
    code("ALL_ASP", "all seven aspirated", "All seven voiced-obstruent initials are aspirated in 仄聲."),
    code("MOSTLY_ASP", "mostly aspirated", "Five or six of the seven initials are aspirated."),
    code("MIXED", "mixed", "Three or four of the seven initials are aspirated."),
    code("MOSTLY_UNASP", "mostly unaspirated", "Two or fewer of the seven initials are aspirated."),
]
ISO_NL_CODES = [
    code("DISTINCT_NL", "n/l distinct", "泥 is predominantly n and 來 is predominantly l."),
    code("MERGED_L", "n/l merged to l", "泥 is predominantly l, merging with 來."),
    code("MERGED_N", "n/l merged to n", "來 is predominantly n, merging with 泥."),
    code("PARTIAL", "partial merger", "One of the 泥 cells has merged but the other has not."),
    code("OTHER", "other", "The n/l pattern does not fit the canonical types."),
]
ISO_CODA_CODES = [
    code("CONSERVATIVE_6", "six codas retained", "All of -p -t -k -m -n -ŋ are retained."),
    code("MOSTLY_5", "five codas retained", "Five of the six codas are retained."),
    code("MODERATE_4", "four codas retained", "Four of the six codas are retained."),
    code("REDUCED_3", "three codas retained", "Three of the six codas are retained."),
    code("HEAVILY_REDUCED", "two or fewer codas", "Two or fewer of the six codas are retained."),
]
ISO_TONE_CODES = [
    code("SIX_STANDARD", "six-tone standard Hakka", "Six tones with 入聲 split but 去聲 merged."),
    code("SIX_SPLIT_QU", "six tones with 去聲 split", "Six tones with an independent or re-assigned 陽去."),
    code("SEVEN_SPLIT_QU", "seven or more tones with 去聲 split", "≥7 tones and an independent 陽去."),
    code("FIVE_TINGZHOU", "five-tone Tingzhou type", "Five tones, 陰/陽去 split and entering-coda loss."),
    code("REDUCED", "reduced inventory", "Four or fewer tones."),
    code("OTHER", "other tone system", "A tone system outside the canonical types."),
]
ISO_STRATA_CODES = [
    code("LOW", "low heterogeneity", "Mean tone-cell entropy < 0.5 bit."),
    code("MODERATE", "moderate heterogeneity", "Mean tone-cell entropy 0.5–1.2 bit."),
    code("HIGH", "high heterogeneity", "Mean tone-cell entropy > 1.2 bit."),
]


def _default_state_rule(kind: str, domain: str) -> str:
    if domain == "isogloss":
        return ("Composite bundle: each diagnostic component contributes one point; the state is the "
                "score band (e.g. 4/4 FULL). support_count is the number of satisfied components.")
    if kind == "tone_cell":
        return ("Compare the cell's dominant tone with the lect's 平/上/去/入 全清 anchors; CANON for "
                "voiceless cells matching their own anchor, TO_* for merger with another anchor, INDEP for "
                "an independent register tone, MIXED when the top state is <40%.")
    if kind == "tone_split":
        return ("Compare the dominant tones of the 全清 and 全濁 cells; SPLIT if different, MERGED if the "
                "same, MIXED if either dominant share is <40%.")
    if kind == "tone_inventory":
        return "Count tone labels with n≥max(3, 0.5% of tokens); sandhi/neutral labels are excluded."
    if kind.startswith("ratio_"):
        return "Share of readings with the target medial/nucleus; PRESENT/ABSENT thresholds are in the code labels."
    if kind.endswith("_inv"):
        return "Count productively retained coda types (threshold: n≥max(3, 2% of the relevant tokens))."
    return "Dominant reflex class; MIXED if the top class is below 40%."


def make_feature(
    fid: str,
    name: str,
    domain: str,
    description: str,
    table: str,
    where: Dict[str, Any],
    kind: str,
    codes: List[Dict[str, str]],
    *,
    min_sample: int = 5,
    metric: Optional[str] = None,
    code_shapes: Optional[Dict[str, List[str]]] = None,
    target_slot: Optional[str] = None,
    state_rule: str = "",
    sample_unit: str = "reading",
) -> Dict[str, Any]:
    group = "final_and_coda" if domain in ("final", "coda") else domain
    return {
        "id": fid,
        "name": name,
        "domain": domain,
        "domain_group": group,
        "description": description,
        "mc_condition": condition_text(table, where),
        "target_slot": target_slot or {"tone": "tone", "initial": "onset",
                                        "final": "rhyme", "coda": "coda"}.get(domain, "bundle"),
        "reflex_metric": metric or kind,
        "min_sample_size": min_sample,
        "sample_unit": sample_unit,
        "state_rule": state_rule or _default_state_rule(kind, domain),
        "codes": codes,
        "selector": {"table": table, **where},
        "kind": kind,
        "metric": metric,
        "code_shapes": code_shapes,
    }


def condition_text(table: str, where: Dict[str, Any]) -> str:
    labels = {
        "mu_in": "聲母", "deng_in": "等", "hu_in": "呼", "diao_in": "調",
        "qz_in": "清濁", "she_in": "攝", "yun_in": "韻", "lei": "重紐/等類",
    }
    parts = []
    for k, v in where.items():
        if k == "lei":
            parts.append("非C類" if v == "nonC" else f"{v}類")
        elif isinstance(v, (list, tuple)):
            vals = ["∅" if x == "" else str(x) for x in v]
            parts.append(f"{labels.get(k, k)}∈{{{','.join(vals)}}}")
        else:
            parts.append(f"{labels.get(k, k)}={v}")
    return " & ".join(parts) if parts else "全部對齊字音"


FEATURES: List[Dict[str, Any]] = []

# ---- Tone: 16 MC tone x voicing cells -------------------------------------
_TONE_NAMES = {
    ("平", "全清"): "平聲全清", ("平", "次清"): "平聲次清",
    ("平", "全濁"): "平聲全濁", ("平", "次濁"): "平聲次濁",
    ("上", "全清"): "上聲全清", ("上", "次清"): "上聲次清",
    ("上", "全濁"): "上聲全濁", ("上", "次濁"): "上聲次濁",
    ("去", "全清"): "去聲全清", ("去", "次清"): "去聲次清",
    ("去", "全濁"): "去聲全濁", ("去", "次濁"): "去聲次濁",
    ("入", "全清"): "入聲全清", ("入", "次清"): "入聲次清",
    ("入", "全濁"): "入聲全濁", ("入", "次濁"): "入聲次濁",
}
_tone_cells = []
for _diao in ("平", "上", "去", "入"):
    for _qz in ("全清", "次清", "全濁", "次濁"):
        _tone_cells.append((_diao, _qz))

for _i, (_diao, _qz) in enumerate(_tone_cells, 1):
    _voiceless = _qz in ("全清", "次清")
    FEATURES.append(make_feature(
        f"TONE_{_i:02d}",
        f"{_TONE_NAMES[(_diao, _qz)]}調類演變",
        "tone",
        f"中古{_diao}聲{_qz}字在該點的主導調類，按該點自身的平/上/去/入清聲錨點編碼，"
        "可區分「濁上歸陰平／歸去／歸上／獨立陽上」與「濁去歸去／歸上／獨立陽去」等結構類型。",
        "tone", {"diao_in": [_diao], "qz_in": [_qz]}, "tone_cell",
        TONE_VOICELESS_CODES if _voiceless else TONE_VOICED_CODES,
        min_sample=3,
        state_rule="Compare the cell's dominant tone with the lect's 平/上/去/入 全清 anchors; "
                   "CANON for voiceless cells matching their own anchor, TO_* for merger with another "
                   "anchor, INDEP for an independent register tone, MIXED when the top state is <40%.",
    ))

FEATURES.append(make_feature(
    "TONE_17", "調類數目（聲調庫存）", "tone",
    "該點對立調類的數目（以出現≥3次且≥0.5%的調類標籤計），區分四調、五調、六調標準客家、七調及八調以上系統。",
    "tone", {}, "tone_inventory",
    [code("T3_OR_LESS", "≤3 tones", "Three or fewer tone categories."),
     code("T4", "4 tones", "Four tone categories."),
     code("T5", "5 tones", "Five tone categories (e.g. Tingzhou)."),
     code("T6", "6 tones", "Six tone categories (standard Hakka)."),
     code("T7", "7 tones", "Seven tone categories."),
     code("T8_PLUS", "≥8 tones", "Eight or more tone categories.")],
    min_sample=5, target_slot="tone",
    state_rule="Count tone labels with n≥max(3, 0.5% of tokens).",
))
FEATURES.append(make_feature(
    "TONE_18", "入聲陰陽分立", "tone",
    "中古入聲全清與全濁的主導調類是否分立，區分陰入/陽入對立、合併及混合。",
    "tone", {"diao_in": ["入"]}, "tone_split",
    [code("SPLIT", "split 陰入/陽入", "入·全清 and 入·全濁 have different dominant tones."),
     code("MERGED", "merged", "入·全清 and 入·全濁 share one dominant tone."),
     MIXED],
    min_sample=3, target_slot="tone",
))
FEATURES.append(make_feature(
    "TONE_19", "去聲陰陽分立", "tone",
    "中古去聲全清與全濁的主導調類是否分立，區分濁去歸去（合併）、獨立陽去及混合。",
    "tone", {"diao_in": ["去"]}, "tone_split",
    [code("SPLIT", "split 陰去/陽去", "去·全清 and 去·全濁 have different dominant tones."),
     code("MERGED", "merged", "去·全清 and 去·全濁 share one dominant tone."),
     MIXED],
    min_sample=5, target_slot="tone",
))
FEATURES.append(make_feature(
    "TONE_20", "上聲陰陽分立", "tone",
    "中古上聲全清與全濁的主導調類是否分立，區分濁上歸陰平/歸去/歸上及獨立陽上。",
    "tone", {"diao_in": ["上"]}, "tone_split",
    [code("SPLIT", "split 陰上/陽上", "上·全清 and 上·全濁 have different dominant tones."),
     code("MERGED", "merged", "上·全清 and 上·全濁 share one dominant tone."),
     MIXED],
    min_sample=5, target_slot="tone",
))

# ---- Initials: 13 voiced-obstruent cells --------------------------------
for _i, (_mu, _diao_label, _diao_list, _min) in enumerate([
    ("並", "平", ["平"], 5), ("並", "仄", ["上", "去", "入"], 5),
    ("定", "平", ["平"], 5), ("定", "仄", ["上", "去", "入"], 5),
    ("從", "平", ["平"], 5), ("從", "仄", ["上", "去", "入"], 5),
    ("澄", "平", ["平"], 5), ("澄", "仄", ["上", "去", "入"], 5),
    ("崇", "平", ["平"], 3), ("崇", "仄", ["上", "去", "入"], 3),
], 1):
    _where = {"mu_in": [_mu], "diao_in": _diao_list}
    if _mu == "並":
        _where["lei"] = "nonC"
    FEATURES.append(make_feature(
        f"INIT_{_i:02d}", f"{_mu}母{_diao_label}聲清化送氣", "initial",
        f"中古{_mu}母（全濁）在{_diao_label}聲的現代反射：送氣清化、不送氣清化、保留濁音或擦化。"
        "這是客家話／贛語／畲話最關鍵的全濁清化診斷。",
        "initial", _where, "initial_asp", ASP_CODES, min_sample=_min, metric="aspiration",
    ))
FEATURES.append(make_feature(
    "INIT_11", "船母清化方式", "initial",
    "中古船母（全濁齒齦／齶擦音）的現代反射：擦音 s/ʃ、送氣塞擦音、不送氣塞音或保留濁音。",
    "initial", {"mu_in": ["船"]}, "initial_asp", ASP_CODES, min_sample=3, metric="aspiration",
))
for _i, (_mu, _diao_label, _diao_list) in enumerate([
    ("羣", "平", ["平"]), ("羣", "仄", ["上", "去", "入"]),
], 12):
    FEATURES.append(make_feature(
        f"INIT_{_i:02d}", f"{_mu}母{_diao_label}聲清化送氣", "initial",
        f"中古{_mu}母（全濁）在{_diao_label}聲的現代反射：送氣清化、不送氣清化、擦化或保留濁音。",
        "initial", {"mu_in": [_mu], "diao_in": _diao_list}, "initial_asp",
        ASP_CODES, min_sample=3, metric="aspiration",
    ))

# ---- Initials: 幫組三等 labiodentalisation ------------------------------
FEATURES.append(make_feature(
    "INIT_14", "非母（幫三C）輕脣化", "initial",
    "中古幫母三等C類（非母）的現代反射：唇齒 f、雙脣 p/pʰ 或擦化。",
    "initial", {"mu_in": ["幫"], "lei": "C"}, "initial_lab", LAB_CODES, min_sample=3, metric="labial",
))
FEATURES.append(make_feature(
    "INIT_15", "敷母（滂三C）輕脣化", "initial",
    "中古滂母三等C類（敷母）的現代反射：唇齒 f、送氣雙脣 pʰ 或擦化。",
    "initial", {"mu_in": ["滂"], "lei": "C"}, "initial_lab", LAB_CODES, min_sample=3, metric="labial",
))
FEATURES.append(make_feature(
    "INIT_16", "奉母（並三C）輕脣化", "initial",
    "中古並母三等C類（奉母）的現代反射：唇齒 f/v、送氣雙脣 pʰ 或保留濁音。",
    "initial", {"mu_in": ["並"], "lei": "C"}, "initial_lab", LAB_CODES, min_sample=3, metric="labial",
))
FEATURES.append(make_feature(
    "INIT_17", "微母（明三C）m/v 演變", "initial",
    "中古明母三等C類（微母）的現代反射：雙脣鼻音 m、唇齒 v/ʋ、w 或零聲母。",
    "initial", {"mu_in": ["明"], "lei": "C"}, "initial_lab", LAB_CODES, min_sample=3, metric="labial",
))

# ---- Initials: 泥/來, 疑, 來細音 ---------------------------------------
FEATURES.append(make_feature(
    "INIT_18", "泥母一等 n/l 分立", "initial",
    "中古泥母一等字的現代聲母：n（與來母分立）、l（泥來合流）或 ŋ。",
    "initial", {"mu_in": ["泥"], "deng_in": ["一"]}, "initial_son", SON_CODES, min_sample=5, metric="sonorant",
))
FEATURES.append(make_feature(
    "INIT_19", "泥/孃母三四等 n/l 分立", "initial",
    "中古泥母、孃母三四等字的現代聲母：n/ɲ、l、ŋ 或零聲母。",
    "initial", {"mu_in": ["泥", "孃"], "deng_in": ["三", "四"]}, "initial_son", SON_CODES,
    min_sample=3, metric="sonorant",
))
FEATURES.append(make_feature(
    "INIT_20", "來母三四等 l/t 演變", "initial",
    "中古來母三四等字的現代聲母：l、塞音化 t、n 或其他。長汀等汀州片有來母細音塞化。",
    "initial", {"mu_in": ["來"], "deng_in": ["三", "四"]}, "initial_son", SON_CODES,
    min_sample=5, metric="sonorant",
))
FEATURES.append(make_feature(
    "INIT_21", "疑母洪音 ŋ/∅", "initial",
    "中古疑母一二等字的現代聲母：ŋ、n、零聲母或其他。",
    "initial", {"mu_in": ["疑"], "deng_in": ["一", "二"]}, "initial_son", SON_CODES,
    min_sample=5, metric="sonorant",
))
FEATURES.append(make_feature(
    "INIT_22", "疑母細音 ŋ/ȵ/n/∅", "initial",
    "中古疑母三四等字的現代聲母：ŋ、n/ɲ、零聲母或其他。",
    "initial", {"mu_in": ["疑"], "deng_in": ["三", "四"]}, "initial_son", SON_CODES,
    min_sample=3, metric="sonorant",
))

# ---- Initials: 知莊章精 place distinctions ------------------------------
for _i, (_name, _mu_in, _deng, _min) in enumerate([
    ("知組二等", ["知", "徹", "澄"], ["二"], 3),
    ("知組三等", ["知", "徹", "澄"], ["三"], 5),
], 23):
    FEATURES.append(make_feature(
        f"INIT_{_i:02d}", f"{_name}聲母部位", "initial",
        f"中古{_name}的現代發音部位：捲舌／翹舌、齦、齦後、齶化或其他，用於判定知二／知三與精莊章的合流方向。",
        "initial", {"mu_in": _mu_in, "deng_in": _deng}, "initial_place", PLACE_CODES,
        min_sample=_min, metric="place",
    ))
FEATURES.append(make_feature(
    "INIT_25", "莊組聲母部位", "initial",
    "中古莊組（莊初崇生俟）的現代發音部位：捲舌、齦、齦後、齶化或其他，用於判定莊精合流。",
    "initial", {"mu_in": ["莊", "初", "崇", "生", "俟"]}, "initial_place", PLACE_CODES,
    min_sample=5, metric="place",
))
FEATURES.append(make_feature(
    "INIT_26", "章組聲母部位", "initial",
    "中古章組（章昌常書船）的現代發音部位：捲舌、齦後、齶化、齦或其他，用於判定章知／章精合流。",
    "initial", {"mu_in": ["章", "昌", "常", "書", "船"]}, "initial_place", PLACE_CODES,
    min_sample=5, metric="place",
))
FEATURES.append(make_feature(
    "INIT_27", "精組聲母部位", "initial",
    "中古精組（精清從心邪）的現代發音部位：齦、齶化、齦後、齒或其他，用於判定精見／精莊合流。",
    "initial", {"mu_in": ["精", "清", "從", "心", "邪"]}, "initial_place", PLACE_CODES,
    min_sample=5, metric="place",
))

# ---- Initials: 見溪羣 palatalisation -----------------------------------
for _i, (_mu, _min) in enumerate([("見", 5), ("溪", 5), ("羣", 3)], 28):
    FEATURES.append(make_feature(
        f"INIT_{_i:02d}", f"{_mu}母細音顎化", "initial",
        f"中古{_mu}母三四等細音字的現代反射：保留舌根 k/kʰ、顎化為 tɕ/tɕʰ/c、齦後 tʃ 或擦化。",
        "initial", {"mu_in": [_mu], "deng_in": ["三", "四"]}, "initial_velar", VELAR_CODES,
        min_sample=_min, metric="velar",
    ))

# ---- Initials: 曉/匣 合口 -------------------------------------------------
FEATURES.append(make_feature(
    "INIT_31", "曉母合口 f/v 化", "initial",
    "中古曉母合口字的現代反射：唇齒 f/v、喉擦 h/x 或舌根塞音 k。",
    "initial", {"mu_in": ["曉"], "hu_in": ["合"]}, "initial_fric", FRIC_CODES,
    min_sample=3, metric="fricative_labial",
))
FEATURES.append(make_feature(
    "INIT_32", "匣母合口 f/v 化", "initial",
    "中古匣母合口字的現代反射：唇齒 f/v、喉擦 h/x 或舌根塞音 k。",
    "initial", {"mu_in": ["匣"], "hu_in": ["合"]}, "initial_fric", FRIC_CODES,
    min_sample=3, metric="fricative_labial",
))

# ---- Initials: 日母, 影云以 ----------------------------------------------
FEATURES.append(make_feature(
    "INIT_33", "日母三四等 Reflex", "initial",
    "中古日母三四等字的現代聲母：ŋ、n/ɲ、零聲母、濁擦/擦音或舌面音。",
    "initial", {"mu_in": ["日"], "deng_in": ["三", "四"]}, "initial_ri", RI_CODES,
    min_sample=3, metric="ri",
))
for _i, (_mu, _name) in enumerate([("影", "影母合口三等"), ("云", "云母合口三等"), ("以", "以母合口三等")], 34):
    FEATURES.append(make_feature(
        f"INIT_{_i:02d}", f"{_name} v/∅/w", "initial",
        f"中古{_name}字的現代聲母：唇齒 v/ʋ、零聲母、w 或 j。",
        "initial", {"mu_in": [_mu], "hu_in": ["合"], "deng_in": ["三"]}, "initial_ying", YING_CODES,
        min_sample=3, metric="ying",
    ))

# ---- Finals: 24 features ------------------------------------------------
_FINAL_SPECS = [
    ("FIN_01", "遇攝一等（模）u/ou/o/y", "遇", ["一"], ["開", "合", ""], None,
     {"U": ["u"], "OU": ["ou", "eu", "ɔu"], "O": ["o", "ɔ"], "Y": ["y", "ø"], "I": ["i", "ɿ"],
      "SYL": ["SYL"]},
     [code("U", "u", "Rhyme is [u]."), code("OU", "ou/eu", "Rhyme is a mid-back diphthong."),
      code("O", "o/ɔ", "Rhyme is mid/open back [o]/[ɔ]."), code("Y", "y/ø", "Rhyme is front rounded."),
      code("I", "i/ɿ", "Rhyme is a front/apical vowel."),
      code("SYL", "syllabic nasal", "Rhyme is a syllabic nasal (e.g. 五 ŋ̍)."),
      code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_02", "遇攝三等（魚虞）u/iu/i/y", "遇", ["三"], ["開", "合", ""], None,
     {"U": ["u"], "IU": ["iu", "ieu", "iou"], "I": ["i", "ɿ"], "Y": ["y", "ø"], "OU": ["ou", "eu"],
      "SYL": ["SYL"]},
     [code("U", "u", "Rhyme is [u]."), code("IU", "iu", "Rhyme is [iu]."),
      code("I", "i/ɿ", "Rhyme is [i]/[ɿ]."), code("Y", "y/ø", "Rhyme is front rounded."),
      code("OU", "ou/eu", "Rhyme is a mid-back diphthong."),
      code("SYL", "syllabic nasal", "Rhyme is a syllabic nasal."),
      code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_03", "止攝開口精組 apical vowel", "止", ["三"], ["開", ""],
     ["精", "清", "從", "心", "邪"],
     {"APICAL": ["ɿ", "ɿi", "ɿe", "ɿu", "ʅ", "ʅi"], "I": ["i", "ie"], "EI": ["ei", "e", "ɛ"],
      "AI": ["ai"], "U": ["u"]},
     [code("APICAL", "apical ɿ/ʅ", "Rhyme is an apical vowel."), code("I", "i", "Rhyme is [i]."),
      code("EI", "ei/e", "Rhyme is a mid front vowel/diphthong."), code("AI", "ai", "Rhyme is [ai]."),
      code("U", "u", "Rhyme is [u]."), code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_04", "止攝開口知章組 apical/retroflex", "止", ["三"], ["開", ""],
     ["知", "徹", "澄", "莊", "初", "崇", "生", "章", "昌", "常", "書", "船", "日"],
     {"APICAL": ["ɿ", "ɿi", "ɿe", "ʅ", "ʅi"], "I": ["i", "ie"], "EI": ["ei", "e", "ɛ"],
      "AI": ["ai"], "U": ["u"]},
     [code("APICAL", "apical ɿ/ʅ", "Rhyme is an apical vowel."), code("I", "i", "Rhyme is [i]."),
      code("EI", "ei/e", "Rhyme is a mid front vowel/diphthong."), code("AI", "ai", "Rhyme is [ai]."),
      code("U", "u", "Rhyme is [u]."), code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_05", "蟹攝一等開口 ai/oi/a", "蟹", ["一"], ["開", ""], None,
     {"AI": ["ai"], "OI": ["oi", "ɔi"], "A": ["a"], "EI": ["ei", "ɛi"], "E": ["e", "ɛ"]},
     [code("AI", "ai", "Rhyme is [ai]."), code("OI", "oi/ɔi", "Rhyme is [oi]/[ɔi]."),
      code("A", "a", "Rhyme is [a]."), code("EI", "ei", "Rhyme is [ei]."),
      code("E", "e/ɛ", "Rhyme is [e]/[ɛ]."), code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_06", "蟹攝一等合口 oi/ui/ai", "蟹", ["一"], ["合"], None,
     {"OI": ["oi", "ɔi", "uɔi", "uoi"], "UI": ["ui", "uei"], "AI": ["ai", "uai"],
      "EI": ["ei", "ɛi", "e", "ɛ"], "UE": ["ue", "ua"], "I": ["i"]},
     [code("OI", "oi/ɔi", "Rhyme is [oi]/[ɔi]."), code("UI", "ui/uei", "Rhyme is [ui]/[uei]."),
      code("AI", "ai/uai", "Rhyme is [ai]/[uai]."), code("EI", "ei/e", "Rhyme is [ei]/[e]."),
      code("UE", "ue/ua", "Rhyme is [ue]/[ua]."), code("I", "i", "Rhyme is [i]."),
      code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_07", "山攝三四等開口 -i- 介音", "山", ["三", "四"], ["開", ""], None,
     {"IEN": ["ien", "iɛn", "ie~", "i~"], "IAN": ["ian", "ia~"], "EN": ["en", "ɛn", "e~", "eŋ"],
      "AN": ["an", "a~"], "IN": ["in", "i~"], "YEN": ["yen", "yɛn", "ye~"],
      "ING": ["iŋ"], "IENG": ["ieŋ", "iɛŋ"], "ANG": ["aŋ"]},
     [code("IEN", "ien", "Rhyme is [ien]/[iɛn]."), code("IAN", "ian", "Rhyme is [ian]."),
      code("EN", "en", "Rhyme is [en] (medial lost)."), code("AN", "an", "Rhyme is [an]."),
      code("IN", "in", "Rhyme is [in]."), code("YEN", "yen", "Rhyme is front rounded."),
      code("ING", "iŋ", "Rhyme is [iŋ] (Tingzhou -n > -ŋ)."),
      code("IENG", "ieŋ", "Rhyme is [ieŋ]."), code("ANG", "aŋ", "Rhyme is [aŋ]."),
      code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_08", "效攝一等 au/ou/ɔ", "效", ["一"], ["開", ""], None,
     {"AU": ["au", "ao", "aɔ", "ɔo"], "OU": ["ou", "eu", "ɔu", "əu"], "O": ["o"],
      "Ɔ": ["ɔ"], "A": ["a"]},
     [code("AU", "au", "Rhyme is [au]."), code("OU", "ou/eu", "Rhyme is [ou]/[eu]."),
      code("O", "o", "Rhyme is [o]."), code("Ɔ", "ɔ", "Rhyme is [ɔ]."),
      code("A", "a", "Rhyme is [a]."), code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_09", "效攝三四等 iau/iɔ/iu", "效", ["三", "四"], ["開", ""], None,
     {"IAU": ["iau", "iao", "iaɔ", "ieu"], "IO": ["io", "iɔ"], "IU": ["iu"],
      "AU": ["au", "ao"], "OU": ["ou"]},
     [code("IAU", "iau", "Rhyme is [iau]."), code("IO", "io/iɔ", "Rhyme is [io]/[iɔ]."),
      code("IU", "iu", "Rhyme is [iu]."), code("AU", "au", "Rhyme is [au]."),
      code("OU", "ou", "Rhyme is [ou]."), code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_10", "流攝一等 eu/iu/ou", "流", ["一"], ["開", ""], None,
     {"EU": ["eu", "ɛu", "eɯ", "ieu", "iou"], "IU": ["iu"], "OU": ["ou", "əu"],
      "AU": ["au"], "U": ["u"], "E": ["e", "ɛ"]},
     [code("EU", "eu/ɛu/ieu", "Rhyme is a mid front/central diphthong."), code("IU", "iu", "Rhyme is [iu]."),
      code("OU", "ou", "Rhyme is [ou]."), code("AU", "au", "Rhyme is [au]."),
      code("U", "u", "Rhyme is [u]."), code("E", "e/ɛ", "Rhyme is [e]/[ɛ]."),
      code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_11", "流攝三等 iu/u", "流", ["三"], ["開", ""], None,
     {"IU": ["iu", "ieu", "iou"], "U": ["u"], "EU": ["eu", "ɛu"], "OU": ["ou"]},
     [code("IU", "iu", "Rhyme is [iu]."), code("U", "u", "Rhyme is [u]."),
      code("EU", "eu", "Rhyme is [eu]."), code("OU", "ou", "Rhyme is [ou]."),
      code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_12", "梗攝二三等 aŋ/iaŋ vs en/in", "梗", ["二", "三"], ["開", ""], None,
     {"ANG": ["aŋ"], "IANG": ["iaŋ", "uaŋ"], "EN": ["en", "ɛn", "eŋ"], "IN": ["in", "iŋ"],
      "A": ["a", "ia", "ua"]},
     [code("ANG", "aŋ", "Colloquial [aŋ]."), code("IANG", "iaŋ", "Colloquial [iaŋ]."),
      code("EN", "en", "Literary [en]."), code("IN", "in", "Literary [in]."),
      code("A", "a/ia", "Open [a]/[ia]."), code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_13", "果攝一等 o/ou/ɔ/uo", "果", ["一"], ["開", ""], None,
     {"O": ["o"], "OU": ["ou", "eu"], "Ɔ": ["ɔ"], "UO": ["uo"], "A": ["a"]},
     [code("O", "o", "Rhyme is [o]."), code("OU", "ou/eu", "Rhyme is [ou]/[eu]."),
      code("Ɔ", "ɔ", "Rhyme is [ɔ]."), code("UO", "uo", "Rhyme is [uo]."),
      code("A", "a", "Rhyme is [a]."), code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_14", "假攝二三等 a/ia/ua", "假", ["二", "三"], ["開", "合", ""], None,
     {"A": ["a"], "IA": ["ia"], "UA": ["ua"], "E": ["e", "ɛ"], "O": ["o"]},
     [code("A", "a", "Rhyme is [a]."), code("IA", "ia", "Rhyme is [ia]."),
      code("UA", "ua", "Rhyme is [ua]."), code("E", "e/ɛ", "Rhyme is [e]/[ɛ]."),
      code("O", "o", "Rhyme is [o]."), code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_15", "通攝一三等 uŋ/oŋ/iuŋ", "通", ["一", "三"], ["合", ""], None,
     {"UNG": ["uŋ"], "ONG": ["oŋ", "ɔŋ"], "IUNG": ["iuŋ", "ioŋ"], "UN": ["un"], "U": ["u"],
      "ENG": ["eŋ"], "IENG": ["ieŋ", "iɛŋ"]},
     [code("UNG", "uŋ", "Rhyme is [uŋ]."), code("ONG", "oŋ/ɔŋ", "Rhyme is [oŋ]/[ɔŋ]."),
      code("IUNG", "iuŋ/ioŋ", "Rhyme is [iuŋ]/[ioŋ]."), code("UN", "un", "Rhyme is [un]."),
      code("U", "u", "Rhyme is [u]."), code("ENG", "eŋ", "Rhyme is [eŋ]."),
      code("IENG", "ieŋ", "Rhyme is [ieŋ]."), code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_16", "臻攝開口一等 en/in", "臻", ["一"], ["開", ""], None,
     {"EN": ["en", "ɛn"], "IN": ["in"], "IEN": ["ien"], "ANG": ["aŋ"], "E": ["e"],
      "UN": ["un", "uen"], "ENG": ["eŋ"], "E_NASAL": ["e~", "ɛ~"], "AN": ["an"]},
     [code("EN", "en", "Rhyme is [en]."), code("IN", "in", "Rhyme is [in]."),
      code("IEN", "ien", "Rhyme is [ien]."), code("ANG", "aŋ", "Rhyme is [aŋ]."),
      code("E", "e", "Rhyme is [e]."), code("UN", "un/uen", "Rhyme is [un]/[uen]."),
      code("ENG", "eŋ", "Rhyme is [eŋ]."), code("E_NASAL", "e~", "Rhyme is nasalised [e~]."),
      code("AN", "an", "Rhyme is [an]."), code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_17", "山攝開口一等 an/on/aŋ", "山", ["一"], ["開", ""], None,
     {"AN": ["an"], "ON": ["on", "ɔn"], "ANG": ["aŋ"], "A": ["a"],
      "A_NASAL": ["a~", "ã"]},
     [code("AN", "an", "Rhyme is [an]."), code("ON", "on/ɔn", "Rhyme is [on]/[ɔn]."),
      code("ANG", "aŋ", "Rhyme is [aŋ]."), code("A", "a", "Rhyme is [a]."),
      code("A_NASAL", "a~", "Rhyme is nasalised [a~]."), code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_18", "咸攝開口一等 am/aŋ/an", "咸", ["一"], ["開", ""], None,
     {"AM": ["am", "em", "ɛm", "ɔm", "om", "a~m"], "ANG": ["aŋ", "ɔŋ", "oŋ"], "AN": ["an", "en"],
      "A": ["a", "a~"]},
     [code("AM", "am/em/ɔm", "Rhyme is a bilabial nasal-coda rhyme."), code("ANG", "aŋ/ɔŋ", "Rhyme is [aŋ]/[ɔŋ]."),
      code("AN", "an/en", "Rhyme is [an]/[en]."), code("A", "a/a~", "Rhyme is [a] or nasalised [a~]."),
      code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_19", "宕攝開口一等 oŋ/aŋ/o", "宕", ["一"], ["開", ""], None,
     {"ONG": ["oŋ", "ɔŋ"], "ANG": ["aŋ"], "O": ["o", "ɔ"], "UO": ["uo", "uoŋ", "uɔŋ"],
      "O_NASAL": ["ɔ~", "o~"]},
     [code("ONG", "oŋ/ɔŋ", "Rhyme is [oŋ]/[ɔŋ]."), code("ANG", "aŋ", "Rhyme is [aŋ]."),
      code("O", "o/ɔ", "Rhyme is [o]/[ɔ]."), code("UO", "uo", "Rhyme is [uo]."),
      code("O_NASAL", "ɔ~/o~", "Rhyme is a nasalised back vowel."),
      code("OTHER", "other", "Other reflex."), MIXED]),
    ("FIN_20", "江攝二等 oŋ/ioŋ/aŋ", "江", ["二"], ["開", "合", ""], None,
     {"ONG": ["oŋ", "ɔŋ"], "IONG": ["ioŋ", "iɔŋ"], "ANG": ["aŋ"], "O": ["o", "ɔ"]},
     [code("ONG", "oŋ/ɔŋ", "Rhyme is [oŋ]/[ɔŋ]."), code("IONG", "ioŋ", "Rhyme is [ioŋ]."),
      code("ANG", "aŋ", "Rhyme is [aŋ]."), code("O", "o/ɔ", "Rhyme is [o]/[ɔ]."),
      code("OTHER", "other", "Other reflex."), MIXED]),
]
for _spec in _FINAL_SPECS:
    (_fid, _name, _she, _deng, _hu, _mu_in, _shapes, _codes) = _spec
    _where: Dict[str, Any] = {"she_in": [_she], "deng_in": _deng,
                              "diao_in": ["平", "上", "去"]}
    if _hu:
        _where["hu_in"] = _hu
    if _mu_in:
        _where["mu_in"] = _mu_in
    FEATURES.append(make_feature(
        _fid, _name, "final",
        f"中古{_she}攝{'/'.join(_deng)}等{'、'.join(_hu) if _hu else ''}字的韻母主元音／介音反射，"
        "按離散元音類別編碼，避免用作者拼寫逐字比較。",
        "final", _where, "final_shape", _codes, min_sample=5 if _she not in ("江", "臻") else 3,
        code_shapes=_shapes,
        state_rule="Map each observed rhyme shape to a discrete vowel class; MIXED if the top class is <40%.",
    ))

FEATURES.append(make_feature(
    "FIN_21", "撮口呼 y/ø 是否存在", "final",
    "該點是否出現前圓唇元音 y/ʉ/ø/œ（撮口呼），是畲話、吳語、粵語及官話接觸的重要標記。",
    "final", {}, "ratio_y",
    [code("Y_PRESENT", "present", "Front rounded vowels occur in ≥5% of readings."),
     code("Y_MARGINAL", "marginal", "Front rounded vowels occur in 0.5–5% of readings."),
     code("Y_ABSENT", "absent", "Front rounded vowels occur in <0.5% of readings.")],
    min_sample=5, target_slot="rhyme", sample_unit="reading",
    state_rule="Share of readings with a front rounded nucleus or y-medial.",
))
FEATURES.append(make_feature(
    "FIN_22", "三四等 -i- 介音保留", "final",
    "中古三四等開口字是否保留 -i- 介音（或前高元音），區分完整保留、部分保留與丟失。",
    "final", {"deng_in": ["三", "四"], "hu_in": ["開", ""]}, "ratio_medial_i",
    [code("PRESERVED", "preserved", "-i- medial occurs in ≥70% of 三四等開口 readings."),
     code("PARTIAL", "partial", "-i- medial occurs in 30–70%."),
     code("LOST", "lost", "-i- medial occurs in <30%.")],
    min_sample=5, target_slot="rhyme", sample_unit="reading",
    state_rule="Share of 三四等開口 readings with an explicit i-medial.",
))
FEATURES.append(make_feature(
    "FIN_23", "合口 -u-／圓唇反射保留", "final",
    "中古合口字是否保留 -u- 介音或圓唇主元音（u/o/ɔ/y/ø），區分完整保留、部分保留與丟失。",
    "final", {"hu_in": ["合"]}, "ratio_medial_u",
    [code("PRESERVED", "preserved", "u-medial or rounded nucleus occurs in ≥60% of 合口 readings."),
     code("PARTIAL", "partial", "u-medial or rounded nucleus occurs in 30–60%."),
     code("LOST", "lost", "u-medial or rounded nucleus occurs in <30%.")],
    min_sample=5, target_slot="rhyme", sample_unit="reading",
    state_rule="Share of 合口 readings with an explicit u-medial or rounded nucleus.",
))
FEATURES.append(make_feature(
    "FIN_24", "蟹攝二等開口 ai/ei/a", "final",
    "中古蟹攝二等開口字的韻母反射：ai、ei、a、ie 或 e/ɛ。",
    "final", {"she_in": ["蟹"], "deng_in": ["二"], "hu_in": ["開", ""],
              "diao_in": ["平", "上", "去"]},
    "final_shape",
    [code("AI", "ai", "Rhyme is [ai]."), code("EI", "ei", "Rhyme is [ei]."),
     code("A", "a", "Rhyme is [a]."), code("IE", "ie", "Rhyme is [ie]."),
     code("IAI", "iai", "Rhyme is [iai]."), code("IA", "ia", "Rhyme is [ia]."),
     code("E", "e/ɛ", "Rhyme is [e]/[ɛ]."), code("OTHER", "other", "Other reflex."), MIXED],
    min_sample=5,
    code_shapes={"AI": ["ai"], "EI": ["ei", "ɛi"], "A": ["a"], "IE": ["ie", "iɛ"],
                 "IAI": ["iai"], "IA": ["ia"], "E": ["e", "ɛ"]},
))

# ---- Codas: 16 features --------------------------------------------------
_CODA_SPECS = [
    ("CODA_01", "深/咸攝 -m 保留", "m", ["深", "咸"], ["平", "上", "去"], CODA_M_CODES,
     "中古 -m 韻尾在深攝／咸攝舒聲字的現代反射：m 保留、n/ŋ 合流、鼻化或丟失。", 5),
    ("CODA_02", "臻/山攝 -n 保留", "n", ["臻", "山"], ["平", "上", "去"], CODA_N_CODES,
     "中古 -n 韻尾在臻攝／山攝舒聲字的現代反射：n 保留、ŋ 合流、鼻化或丟失。", 5),
    ("CODA_03", "通/宕/江/梗/曾攝 -ŋ 保留", "ng", ["通", "宕", "江", "梗", "曾"], ["平", "上", "去"], CODA_NG_CODES,
     "中古 -ŋ 韻尾在通/宕/江/梗/曾攝舒聲字的現代反射：ŋ 保留、n 前移、鼻化或丟失。", 5),
    ("CODA_04", "深/咸攝 -p 保留", "p", ["深", "咸"], ["入"], CODA_P_CODES,
     "中古 -p 韻尾在深攝／咸攝入聲字的現代反射：p 保留、t/k 合流、喉塞化或丟失。", 3),
    ("CODA_05", "臻/山攝 -t 保留", "t", ["臻", "山"], ["入"], CODA_T_CODES,
     "中古 -t 韻尾在臻攝／山攝入聲字的現代反射：t 保留、p/k 合流、喉塞化或丟失。", 3),
    ("CODA_06", "通/宕/江/梗/曾攝 -k 保留", "k", ["通", "宕", "江", "梗", "曾"], ["入"], CODA_K_CODES,
     "中古 -k 韻尾在通/宕/江/梗/曾攝入聲字的現代反射：k 保留、t/p 合流、喉塞化或丟失。", 5),
    ("CODA_07", "塞音韻尾庫存", "stop_inv", [], [], STOP_INV_CODES,
     "該點入聲字中能產的塞音韻尾類型數目（p/t/k），區分三尾、兩尾、單尾、僅喉塞及無塞尾。", 5),
    ("CODA_08", "鼻音韻尾庫存", "nasal_inv", [], [], NASAL_INV_CODES,
     "該點舒聲字中能產的鼻音韻尾類型數目（m/n/ŋ），區分三尾、兩尾、單尾及無鼻尾。", 5),
    ("CODA_09", "喉塞韻尾 ʔ 出現率", "glottal", [], [], GLOTTAL_CODES,
     "入聲字中喉塞韻尾 -ʔ 的出現比率，反映入聲弱化／喉塞化。", 5),
    ("CODA_10", "鼻化元音出現率", "nasal_v", [], [], NASALV_CODES,
     "全部字音中鼻化元音的出現比率，反映鼻音韻尾弱化。", 5),
    ("CODA_11", "入聲韻尾丟失率", "loss", [], [], LOSS_CODES,
     "入聲字中塞音韻尾完全丟失（開音節或僅剩喉塞／鼻化）的比率。", 5),
    ("CODA_12", "深/咸 -m > -n/ŋ 合流", "m_merger", ["深", "咸"], ["平", "上", "去"], M_MERGER_CODES,
     "深攝／咸攝 -m 韻尾是否與 -n/-ŋ 合流。", 5),
    ("CODA_13", "梗/曾 -ŋ > -n 前移", "ng_front", ["梗", "曾"], ["平", "上", "去"], NG_FRONT_CODES,
     "梗攝／曾攝 -ŋ 韻尾是否前移為 -n（梅縣、四縣等客家常見）。", 5),
    ("CODA_14", "入聲韻尾方式（塞/鼻/開）", "ru_manner", [], [], RU_MANNER_CODES,
     "入聲字韻尾的主要方式：塞音、鼻音或開音節。", 5),
    ("CODA_15", "入聲喉塞化 vs 塞尾", "ru_laryngeal", [], [], RU_LARYNGEAL_CODES,
     "入聲字韻尾以塞音、喉塞或開音節為主。", 5),
    ("CODA_16", "鼻／塞韻尾對稱性", "symmetry", [], [], SYMMETRY_CODES,
     "m/p、n/t、ŋ/k 三組鼻塞對應是否完整，反映韻尾系統的結構對稱。", 5),
]
for _spec in _CODA_SPECS:
    (_fid, _name, _slot, _she, _diao, _codes, _desc, _min) = _spec
    _where = {}
    if _she:
        _where["she_in"] = _she
    if _diao:
        _where["diao_in"] = _diao
    if _slot in ("stop_inv", "nasal_inv"):
        _rule = "Count productively retained coda types (threshold: n≥max(3, 2% of the relevant tokens))."
    elif _slot in ("glottal", "nasal_v", "loss"):
        _rule = "Share of the relevant tokens with the target coda/vowel property; thresholds are in the code labels."
    elif _slot in ("m_merger", "ng_front"):
        _rule = "Share of the relevant nasal-coda tokens merged/fronted; thresholds are in the code labels."
    elif _slot in ("ru_manner", "ru_laryngeal"):
        _rule = "Dominant 入聲 coda manner (stop/nasal/open or stop/glottal/open)."
    elif _slot == "symmetry":
        _rule = "Count complete m/p, n/t, ŋ/k place pairs (each pair needs ≥3 tokens)."
    else:
        _rule = "Dominant coda class; MIXED if the top class is <40%."
    FEATURES.append(make_feature(
        _fid, _name, "coda", _desc, "coda", _where,
        "coda_" + _slot, _codes, min_sample=_min, target_slot="coda",
        state_rule=_rule,
    ))

# ---- Isogloss: 9 composite features ------------------------------------
FEATURES.append(make_feature(
    "ISO_01", "客家核心特徵束", "isogloss",
    "四項核心客家診斷的加總：全濁仄聲送氣、濁上歸陰平/次濁上分化、曉匣合口 f/v、古鼻塞尾保留。",
    "isogloss", {}, "iso_hakka", ISO_HAKKA_CODES, min_sample=1, sample_unit="component",
))
FEATURES.append(make_feature(
    "ISO_02", "汀州特徵束", "isogloss",
    "三項汀州片診斷的加總：入聲塞尾丟失、陰去/陽去分立、鼻化元音。",
    "isogloss", {}, "iso_tingzhou", ISO_TINGZHOU_CODES, min_sample=1, sample_unit="component",
))
FEATURES.append(make_feature(
    "ISO_03", "畲話／接觸特徵束", "isogloss",
    "四項畲話／接觸診斷的加總：撮口 y、喉塞尾 ʔ、鼻化元音、濁阻塞音保留。",
    "isogloss", {}, "iso_she", ISO_SHE_CODES, min_sample=1, sample_unit="component",
))
FEATURES.append(make_feature(
    "ISO_04", "粵／官話方言島特徵束", "isogloss",
    "兩項接觸診斷：全濁仄聲不送氣洩漏、-m/-p/-t/-k 保留或丟失，區分粵語型、官話型、客家型與混合型。",
    "isogloss", {}, "iso_yue", ISO_YUE_CODES, min_sample=1, sample_unit="component",
))
FEATURES.append(make_feature(
    "ISO_05", "全濁送氣指數", "isogloss",
    "並定從澄崇船羣七母在仄聲的送氣比例，統計有多少個聲母以送氣為主流。",
    "isogloss", {}, "iso_asp", ISO_ASP_CODES, min_sample=1, sample_unit="component",
))
FEATURES.append(make_feature(
    "ISO_06", "泥來分合指數", "isogloss",
    "泥母一等、泥/孃母三四等與來母三四等的 n/l 分合類型。",
    "isogloss", {}, "iso_nl", ISO_NL_CODES, min_sample=1, sample_unit="component",
))
FEATURES.append(make_feature(
    "ISO_07", "韻尾保守指數", "isogloss",
    "-p/-t/-k/-m/-n/-ŋ 六類韻尾中，保留比例≥50%的類型數。",
    "isogloss", {}, "iso_coda", ISO_CODA_CODES, min_sample=1, sample_unit="component",
))
FEATURES.append(make_feature(
    "ISO_08", "聲調創新指數", "isogloss",
    "調類數目與入聲／去聲／上聲陰陽分立的組合類型。",
    "isogloss", {}, "iso_tone", ISO_TONE_CODES, min_sample=1, sample_unit="component",
))
FEATURES.append(make_feature(
    "ISO_09", "文白異讀異質度", "isogloss",
    "16 個中古調類×清濁格的調類分佈平均熵，反映文白／層次混雜程度。",
    "isogloss", {}, "iso_strata", ISO_STRATA_CODES, min_sample=1, sample_unit="tone_cell",
))

assert len(FEATURES) == 105, len(FEATURES)
assert len({f["id"] for f in FEATURES}) == 105


# ---------------------------------------------------------------------------
# Feature computation
# ---------------------------------------------------------------------------

METRIC_FUNCS = {
    "aspiration": onset_category,
    "labial": onset_labial,
    "sonorant": onset_sonorant,
    "place": onset_place,
    "velar": onset_velar,
    "fricative_labial": onset_fricative_labial,
    "ri": onset_ri,
    "ying": onset_ying,
}

CODA_CODE_MAP = {
    "coda_m": {"M": "M", "N": "N", "NG": "NG", "NASAL_V": "NASAL_V", "ZERO": "ZERO", "OTHER": "OTHER"},
    "coda_n": {"N": "N", "NG": "NG", "M": "M", "NASAL_V": "NASAL_V", "ZERO": "ZERO", "OTHER": "OTHER"},
    "coda_ng": {"NG": "NG", "N": "N", "M": "M", "NASAL_V": "NASAL_V", "ZERO": "ZERO", "OTHER": "OTHER"},
    "coda_p": {"P": "P", "T": "T", "K": "K", "GLOTTAL": "GLOTTAL", "ZERO": "ZERO", "OTHER": "OTHER"},
    "coda_t": {"T": "T", "P": "P", "K": "K", "GLOTTAL": "GLOTTAL", "ZERO": "ZERO", "OTHER": "OTHER"},
    "coda_k": {"K": "K", "T": "T", "P": "P", "GLOTTAL": "GLOTTAL", "ZERO": "ZERO", "OTHER": "OTHER"},
}


def _match_where(key: Tuple, where: Dict[str, Any], layout: Sequence[str]) -> bool:
    kd = dict(zip(layout, key))
    for field, cond in where.items():
        if field == "lei":
            if cond == "C" and kd.get("lei") != "C":
                return False
            if cond == "nonC" and kd.get("lei") == "C":
                return False
        elif field.endswith("_in"):
            name = field[:-3]
            values = cond if isinstance(cond, (list, tuple, set)) else [cond]
            if kd.get(name) not in values:
                return False
        elif field in kd:
            if kd[field] != cond:
                return False
    return True


def gather(profile: Profile, table: str, where: Dict[str, Any]) -> Counter:
    out: Counter = Counter()
    if table == "tone":
        for key, cnt in profile.tone.items():
            if _match_where(key, where, ("diao", "qz")):
                out.update(cnt)
    elif table == "initial":
        for key, cnt in profile.initial.items():
            if _match_where(key, where, ("mu", "lei", "deng", "hu", "diao")):
                out.update(cnt)
    elif table == "coda":
        for key, cnt in profile.coda.items():
            if _match_where(key, where, ("she", "deng", "hu", "diao")):
                out.update(cnt)
    elif table == "final":
        for key, cnt in profile.final.items():
            if _match_where(key, where, ("mu", "she", "yun", "deng", "hu", "lei", "diao")):
                out.update(cnt)
    return out


def classify_distribution(
    counts: Counter,
    code_of,
    codes: List[Dict[str, str]],
    min_sample: int,
    mixed_threshold: float = 0.40,
) -> Dict[str, Any]:
    total = sum(counts.values())
    valid = {c["code_id"] for c in codes}
    state_counts: Counter = Counter()
    raw_to_code: Dict[str, str] = {}
    for raw, n in counts.items():
        c = code_of(raw)
        if c not in valid:
            c = "OTHER" if "OTHER" in valid else sorted(valid)[0]
        raw_to_code[raw] = c
        state_counts[c] += n

    if total == 0:
        return _missing_result(codes)

    ordered_states = sorted(state_counts.items(), key=lambda kv: (-kv[1], str(kv[0])))
    top_state, top_n = ordered_states[0]
    top_share = top_n / total
    if top_share < mixed_threshold and len(ordered_states) > 1 and "MIXED" in valid:
        state = "MIXED"
        support = sum(n for _, n in ordered_states[:2])
    else:
        state = top_state
        support = top_n

    raw_order = sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0])))
    dominant_reflex = raw_order[0][0]
    secondary_reflex = ""
    secondary_count = 0
    if state == "MIXED":
        # Make the mixed nature explicit: show the top reflex of each of the
        # two leading states, and report the runner-up's own share.
        top1_code = ordered_states[0][0]
        top2_code = ordered_states[1][0]
        raw1 = next((raw for raw, _n in raw_order if raw_to_code.get(raw) == top1_code), raw_order[0][0])
        raw2 = next((raw for raw, _n in raw_order if raw_to_code.get(raw) == top2_code), "")
        dominant_reflex = f"{raw1}/{raw2}" if raw2 else raw1
        secondary_reflex = raw2
        secondary_count = counts.get(raw2, 0)
    else:
        # Keep state_code and dominant_reflex internally consistent: the
        # reported reflex is the top raw value *within* the assigned state.
        assigned = [raw for raw, _n in raw_order if raw_to_code.get(raw) == state]
        if assigned:
            dominant_reflex = assigned[0]
        for raw, n in raw_order:
            if raw_to_code.get(raw) != state:
                secondary_reflex = raw
                secondary_count = n
                break

    dom_ratio = support / total if total else 0.0
    sec_ratio = secondary_count / total if total else 0.0
    result = {
        "state_code": state if total >= min_sample else MISSING,
        "dominant_reflex": _disp(dominant_reflex),
        "support_count": support,
        "total_count": total,
        "dominant_ratio": dom_ratio,
        "secondary_reflex": _disp(secondary_reflex) if secondary_reflex else "",
        "secondary_ratio": sec_ratio,
        "entropy_bits": entropy_bits(counts),
    }
    return result


def _disp(raw: str) -> str:
    if raw == "":
        return "∅"
    return str(raw)


def _missing_result(codes: List[Dict[str, str]]) -> Dict[str, Any]:
    return {
        "state_code": MISSING,
        "dominant_reflex": "",
        "support_count": 0,
        "total_count": 0,
        "dominant_ratio": 0.0,
        "secondary_reflex": "",
        "secondary_ratio": 0.0,
        "entropy_bits": 0.0,
    }


def _binary_entropy(p: float) -> float:
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return -(p * math.log2(p) + (1 - p) * math.log2(1 - p))


def compute_tone_cell(profile: Profile, feature: Dict[str, Any]) -> Dict[str, Any]:
    where = feature["selector"]
    diao = where["diao_in"][0]
    qz = where["qz_in"][0]
    counts = profile.tone.get((diao, qz), Counter())
    total = sum(counts.values())
    anchors = {d: profile.tone_anchor(d) for d in ("平", "上", "去", "入")}
    own = anchors.get(diao)
    voiceless = qz in ("全清", "次清")

    def code_of(tone: str) -> str:
        # For voiceless cells the own anchor is definitionally the modal tone;
        # check the *other* anchors first so that tone-category syncretism
        # (e.g. 平=上, 去=上) is visible as TO_* rather than a vacuous CANON.
        if voiceless:
            for d in ("平", "上", "去", "入"):
                if d != diao and anchors.get(d) is not None and tone == anchors[d]:
                    return "TO_" + {"平": "PING", "上": "SHANG", "去": "QU", "入": "RU"}[d]
            if own is not None and tone == own:
                return "CANON"
            return "INDEP"
        if own is not None and tone == own:
            return "TO_" + {"平": "PING", "上": "SHANG", "去": "QU", "入": "RU"}[diao]
        for d in ("平", "上", "去", "入"):
            if d != diao and anchors.get(d) is not None and tone == anchors[d]:
                return "TO_" + {"平": "PING", "上": "SHANG", "去": "QU", "入": "RU"}[d]
        return "INDEP"

    return classify_distribution(counts, code_of, feature["codes"], feature["min_sample_size"])


def compute_tone_split(profile: Profile, feature: Dict[str, Any]) -> Dict[str, Any]:
    diao = feature["selector"]["diao_in"][0]
    c1 = profile.tone.get((diao, "全清"), Counter())
    c2 = profile.tone.get((diao, "全濁"), Counter())
    total = sum(c1.values()) + sum(c2.values())
    if not c1 or not c2 or total == 0:
        return _missing_result(feature["codes"])
    t1 = top_key(c1)
    t2 = top_key(c2)
    r1 = c1[t1] / sum(c1.values())
    r2 = c2[t2] / sum(c2.values())
    combined = c1 + c2
    if r1 < 0.40 or r2 < 0.40:
        state = "MIXED"
        support = c1[t1] + c2[t2]
    elif t1 == t2:
        state = "MERGED"
        support = c1[t1] + c2[t2]
    else:
        state = "SPLIT"
        support = c1[t1] + c2[t2]
    raw_order = sorted(combined.items(), key=lambda kv: (-kv[1], str(kv[0])))
    secondary = ""
    for raw, _n in raw_order:
        if raw not in (t1, t2):
            secondary = raw
            break
    return {
        "state_code": state if total >= feature["min_sample_size"] else MISSING,
        "dominant_reflex": f"{_disp(t1)}/{_disp(t2)}",
        "support_count": support,
        "total_count": total,
        "dominant_ratio": support / total if total else 0.0,
        "secondary_reflex": _disp(secondary) if secondary else "",
        "secondary_ratio": combined[secondary] / total if secondary and total else 0.0,
        "entropy_bits": entropy_bits(combined),
    }


def compute_tone_inventory(profile: Profile, feature: Dict[str, Any]) -> Dict[str, Any]:
    counts = profile.all_tone
    total = sum(counts.values())
    if total == 0:
        return _missing_result(feature["codes"])
    threshold = max(3, int(math.ceil(0.005 * total)))
    inv = sorted([t for t, n in counts.items() if n >= threshold], key=tone_sort_key)
    n = len(inv)
    state = ("T3_OR_LESS" if n <= 3 else "T4" if n == 4 else "T5" if n == 5
             else "T6" if n == 6 else "T7" if n == 7 else "T8_PLUS")
    support = sum(counts[t] for t in inv)
    secondary = ""
    for t, _c in sorted(counts.items(), key=lambda kv: (-kv[1], tone_sort_key(kv[0]))):
        if t not in inv:
            secondary = t
            break
    return {
        "state_code": state if total >= feature["min_sample_size"] else MISSING,
        "dominant_reflex": "/".join(_disp(t) for t in inv),
        "support_count": support,
        "total_count": total,
        "dominant_ratio": support / total,
        "secondary_reflex": _disp(secondary) if secondary else "",
        "secondary_ratio": counts[secondary] / total if secondary else 0.0,
        "entropy_bits": entropy_bits(counts),
    }


def compute_initial(profile: Profile, feature: Dict[str, Any]) -> Dict[str, Any]:
    counts = gather(profile, "initial", feature["selector"])
    fn = METRIC_FUNCS[feature["metric"]]
    return classify_distribution(counts, fn, feature["codes"], feature["min_sample_size"])


def compute_final(profile: Profile, feature: Dict[str, Any]) -> Dict[str, Any]:
    counts = gather(profile, "final", feature["selector"])
    shape_to_code: Dict[str, str] = {}
    for cid, shapes in (feature.get("code_shapes") or {}).items():
        for sh in shapes:
            shape_to_code[sh] = cid

    def code_of(sh: str) -> str:
        return shape_to_code.get(sh, "OTHER")

    return classify_distribution(counts, code_of, feature["codes"], feature["min_sample_size"])


def compute_coda(profile: Profile, feature: Dict[str, Any]) -> Dict[str, Any]:
    kind = feature["kind"]
    if kind in CODA_CODE_MAP:
        counts = gather(profile, "coda", feature["selector"])
        mapping = CODA_CODE_MAP[kind]
        return classify_distribution(counts, lambda c: mapping.get(c, "OTHER"),
                                     feature["codes"], feature["min_sample_size"])
    return compute_coda_custom(profile, feature)


def compute_coda_custom(profile: Profile, feature: Dict[str, Any]) -> Dict[str, Any]:
    kind = feature["kind"]
    codes = feature["codes"]
    min_sample = feature["min_sample_size"]
    ru = profile.coda_ru
    shu = profile.coda_shu
    total_ru = sum(ru.values())
    total_shu = sum(shu.values())
    total_all = profile.total

    if kind == "coda_stop_inv":
        types = {p: ru.get(p, 0) for p in ("P", "T", "K")}
        threshold = max(3, int(math.ceil(0.02 * total_ru))) if total_ru else 3
        kept = {p: n for p, n in types.items() if n >= threshold}
        n = len(kept)
        if n >= 3:
            state = "PTK"
        elif n == 2:
            state = "TWO_TYPES"
        elif n == 1:
            state = "ONE_TYPE"
        elif ru.get("GLOTTAL", 0) >= threshold:
            state = "GLOTTAL_ONLY"
        else:
            state = "NONE"
        support = sum(kept.values())
        secondary = ""
        for p, _n in sorted(ru.items(), key=lambda kv: (-kv[1], str(kv[0]))):
            if p not in kept:
                secondary = p
                break
        return {
            "state_code": state if total_ru >= min_sample else MISSING,
            "dominant_reflex": "/".join(sorted(kept)) if kept else _disp(top_key(ru) or ""),
            "support_count": support,
            "total_count": total_ru,
            "dominant_ratio": support / total_ru if total_ru else 0.0,
            "secondary_reflex": _disp(secondary) if secondary else "",
            "secondary_ratio": ru.get(secondary, 0) / total_ru if secondary and total_ru else 0.0,
            "entropy_bits": entropy_bits(ru),
        }

    if kind == "coda_nasal_inv":
        types = {p: shu.get(p, 0) for p in ("M", "N", "NG")}
        threshold = max(3, int(math.ceil(0.02 * total_shu))) if total_shu else 3
        kept = {p: n for p, n in types.items() if n >= threshold}
        n = len(kept)
        state = "M_N_NG" if n >= 3 else "TWO_TYPES" if n == 2 else "ONE_TYPE" if n == 1 else "NONE"
        support = sum(kept.values())
        secondary = ""
        for p, _n in sorted(shu.items(), key=lambda kv: (-kv[1], str(kv[0]))):
            if p not in kept:
                secondary = p
                break
        return {
            "state_code": state if total_shu >= min_sample else MISSING,
            "dominant_reflex": "/".join(sorted(kept)) if kept else _disp(top_key(shu) or ""),
            "support_count": support,
            "total_count": total_shu,
            "dominant_ratio": support / total_shu if total_shu else 0.0,
            "secondary_reflex": _disp(secondary) if secondary else "",
            "secondary_ratio": shu.get(secondary, 0) / total_shu if secondary and total_shu else 0.0,
            "entropy_bits": entropy_bits(shu),
        }

    if kind == "coda_glottal":
        num = ru.get("GLOTTAL", 0)
        share = num / total_ru if total_ru else 0.0
        state = ("NONE" if share < 0.01 else "MINOR" if share < 0.10
                 else "MAJOR" if share < 0.50 else "DOMINANT")
        return {
            "state_code": state if total_ru >= min_sample else MISSING,
            "dominant_reflex": "ʔ" if num else "∅",
            "support_count": num,
            "total_count": total_ru,
            "dominant_ratio": share,
            "secondary_reflex": "p/t/k" if ru.get("P", 0) + ru.get("T", 0) + ru.get("K", 0) else "",
            "secondary_ratio": (total_ru - num) / total_ru if total_ru else 0.0,
            "entropy_bits": entropy_bits(ru),
        }

    if kind == "coda_nasal_v":
        num = profile.nasalized
        share = num / total_all if total_all else 0.0
        state = ("NONE" if share < 0.01 else "MINOR" if share < 0.10
                 else "MAJOR" if share < 0.50 else "DOMINANT")
        return {
            "state_code": state if total_all >= min_sample else MISSING,
            "dominant_reflex": "nasal_v" if num else "∅",
            "support_count": num,
            "total_count": total_all,
            "dominant_ratio": share,
            "secondary_reflex": "oral" if num < total_all else "",
            "secondary_ratio": (total_all - num) / total_all if total_all else 0.0,
            "entropy_bits": _binary_entropy(share),
        }

    if kind == "coda_loss":
        num = ru.get("ZERO", 0) + ru.get("GLOTTAL", 0) + ru.get("NASAL_V", 0)
        share = num / total_ru if total_ru else 0.0
        state = ("RETAINED" if share < 0.10 else "PARTIAL_LOSS" if share < 0.40
                 else "MAJOR_LOSS" if share < 0.80 else "COMPLETE_LOSS")
        return {
            "state_code": state if total_ru >= min_sample else MISSING,
            "dominant_reflex": "open" if share >= 0.50 else "p/t/k",
            "support_count": num,
            "total_count": total_ru,
            "dominant_ratio": share,
            "secondary_reflex": "p/t/k" if share >= 0.50 else "open",
            "secondary_ratio": (total_ru - num) / total_ru if total_ru else 0.0,
            "entropy_bits": entropy_bits(ru),
        }

    if kind == "coda_m_merger":
        counts = gather(profile, "coda", feature["selector"])
        m = counts.get("M", 0)
        other = counts.get("N", 0) + counts.get("NG", 0)
        total = m + other
        if total == 0:
            state = "NO_M"
        else:
            share = m / total
            state = "M_STABLE" if share >= 0.90 else "PARTIAL_MERGER" if share >= 0.50 else "MERGED"
        return {
            "state_code": state if total >= min_sample else MISSING,
            "dominant_reflex": "m" if m >= other else ("n/ŋ" if other else "∅"),
            "support_count": m if m >= other else other,
            "total_count": total,
            "dominant_ratio": (max(m, other) / total) if total else 0.0,
            "secondary_reflex": "n/ŋ" if m >= other and other else ("m" if other else ""),
            "secondary_ratio": (min(m, other) / total) if total else 0.0,
            "entropy_bits": _binary_entropy(m / total) if total else 0.0,
        }

    if kind == "coda_ng_front":
        counts = gather(profile, "coda", feature["selector"])
        ng = counts.get("NG", 0)
        n = counts.get("N", 0)
        total = ng + n
        if total == 0:
            state = "NO_NG"
        else:
            share_n = n / total
            state = "NG_STABLE" if share_n < 0.10 else "PARTIAL_FRONTING" if share_n < 0.50 else "FRONTED"
        return {
            "state_code": state if total >= min_sample else MISSING,
            "dominant_reflex": "n" if n >= ng else "ŋ",
            "support_count": max(n, ng),
            "total_count": total,
            "dominant_ratio": (max(n, ng) / total) if total else 0.0,
            "secondary_reflex": "ŋ" if n >= ng and ng else ("n" if ng else ""),
            "secondary_ratio": (min(n, ng) / total) if total else 0.0,
            "entropy_bits": _binary_entropy(n / total) if total else 0.0,
        }

    if kind == "coda_ru_manner":
        stop = ru.get("P", 0) + ru.get("T", 0) + ru.get("K", 0)
        nasal = ru.get("M", 0) + ru.get("N", 0) + ru.get("NG", 0)
        opn = ru.get("ZERO", 0) + ru.get("GLOTTAL", 0) + ru.get("NASAL_V", 0)
        total = stop + nasal + opn
        parts = [("STOP_DOMINANT", stop), ("NASAL_DOMINANT", nasal), ("OPEN_DOMINANT", opn)]
        best = sorted(parts, key=lambda kv: (-kv[1], kv[0]))[0]
        share = best[1] / total if total else 0.0
        state = best[0] if share >= 0.50 else "MIXED"
        return {
            "state_code": state if total >= min_sample else MISSING,
            "dominant_reflex": {"STOP_DOMINANT": "p/t/k", "NASAL_DOMINANT": "m/n/ŋ",
                                "OPEN_DOMINANT": "∅/ʔ"}.get(best[0], ""),
            "support_count": best[1] if share >= 0.50 else stop + nasal,
            "total_count": total,
            "dominant_ratio": share if share >= 0.50 else (stop + nasal) / total if total else 0.0,
            "secondary_reflex": "",
            "secondary_ratio": 0.0,
            "entropy_bits": entropy_bits(ru),
        }

    if kind == "coda_ru_laryngeal":
        stop = ru.get("P", 0) + ru.get("T", 0) + ru.get("K", 0)
        glot = ru.get("GLOTTAL", 0)
        opn = ru.get("ZERO", 0) + ru.get("NASAL_V", 0)
        total = stop + glot + opn
        parts = [("STOP", stop), ("GLOTTAL", glot), ("OPEN", opn)]
        best = sorted(parts, key=lambda kv: (-kv[1], kv[0]))[0]
        share = best[1] / total if total else 0.0
        state = best[0] if share >= 0.50 else "MIXED"
        return {
            "state_code": state if total >= min_sample else MISSING,
            "dominant_reflex": {"STOP": "p/t/k", "GLOTTAL": "ʔ", "OPEN": "∅"}.get(best[0], ""),
            "support_count": best[1],
            "total_count": total,
            "dominant_ratio": share,
            "secondary_reflex": "",
            "secondary_ratio": 0.0,
            "entropy_bits": entropy_bits(ru),
        }

    if kind == "coda_symmetry":
        pairs = [("M", "P"), ("N", "T"), ("NG", "K")]
        present = 0
        support = 0
        total = sum(profile.all_coda.values())
        for nas, stop in pairs:
            if profile.all_coda.get(nas, 0) >= 3 and profile.all_coda.get(stop, 0) >= 3:
                present += 1
                support += profile.all_coda.get(nas, 0) + profile.all_coda.get(stop, 0)
        state = "SYMMETRIC" if present >= 3 else "PARTIAL" if present == 2 else "ASYMMETRIC" if present == 1 else "NO_STOPS"
        return {
            "state_code": state if total >= min_sample else MISSING,
            "dominant_reflex": f"{present}/3",
            "support_count": support,
            "total_count": total,
            "dominant_ratio": support / total if total else 0.0,
            "secondary_reflex": "",
            "secondary_ratio": 0.0,
            "entropy_bits": entropy_bits(profile.all_coda),
        }

    raise ValueError(f"unknown coda kind {kind}")


def compute_ratio(profile: Profile, feature: Dict[str, Any]) -> Dict[str, Any]:
    kind = feature["kind"]
    if kind == "ratio_y":
        num, den = profile.y_count, profile.total
        codes = ("Y_PRESENT", "Y_MARGINAL", "Y_ABSENT")
        cuts = (0.05, 0.005)
    elif kind == "ratio_medial_i":
        num, den = profile.medial_i, profile.deng34
        codes = ("PRESERVED", "PARTIAL", "LOST")
        cuts = (0.70, 0.30)
    else:
        num, den = profile.medial_u, profile.hu_he
        codes = ("PRESERVED", "PARTIAL", "LOST")
        cuts = (0.60, 0.30)
    share = num / den if den else 0.0
    if den < feature["min_sample_size"]:
        state = MISSING
    elif share >= cuts[0]:
        state = codes[0]
    elif share >= cuts[1]:
        state = codes[1]
    else:
        state = codes[2]
    return {
        "state_code": state,
        "dominant_reflex": "y/ø" if kind == "ratio_y" and num else ("i" if kind == "ratio_medial_i" and num else ("u" if num else "∅")),
        "support_count": num,
        "total_count": den,
        "dominant_ratio": share,
        "secondary_reflex": "∅" if num < den else "",
        "secondary_ratio": 1.0 - share if den else 0.0,
        "entropy_bits": _binary_entropy(share),
    }


def compute_base(profile: Profile, feature: Dict[str, Any]) -> Dict[str, Any]:
    kind = feature["kind"]
    if kind == "tone_cell":
        return compute_tone_cell(profile, feature)
    if kind == "tone_inventory":
        return compute_tone_inventory(profile, feature)
    if kind == "tone_split":
        return compute_tone_split(profile, feature)
    if kind.startswith("initial_"):
        return compute_initial(profile, feature)
    if kind == "final_shape":
        return compute_final(profile, feature)
    if kind.startswith("ratio_"):
        return compute_ratio(profile, feature)
    if kind.startswith("coda_"):
        return compute_coda(profile, feature)
    raise ValueError(f"unknown feature kind {kind}")


# ---- Isogloss composites --------------------------------------------------

def _initial_counts(profile: Profile, mus: Iterable[str], diaos: Iterable[str],
                    lei_non_c: bool = False) -> Counter:
    out: Counter = Counter()
    mus = set(mus)
    diaos = set(diaos)
    for (mu, lei, _deng, _hu, diao), cnt in profile.initial.items():
        if mu in mus and diao in diaos:
            if lei_non_c and mu == "並" and lei == "C":
                continue
            out.update(cnt)
    return out


def _share(counts: Counter, pred) -> Tuple[int, int, float]:
    total = sum(counts.values())
    num = sum(n for k, n in counts.items() if pred(k))
    return num, total, (num / total if total else 0.0)


CODA_GROUPS = [
    ("P", ["深", "咸"], ["入"]),
    ("T", ["臻", "山"], ["入"]),
    ("K", ["通", "宕", "江", "梗", "曾"], ["入"]),
    ("M", ["深", "咸"], ["平", "上", "去"]),
    ("N", ["臻", "山"], ["平", "上", "去"]),
    ("NG", ["通", "宕", "江", "梗", "曾"], ["平", "上", "去"]),
]


def retention_by_type(profile: Profile, groups) -> Tuple[int, int]:
    """Return (retained tokens, eligible tokens) for a list of coda groups."""
    num = 0
    tot = 0
    for cc, shes, diaos in groups:
        counts = gather(profile, "coda", {"she_in": shes, "diao_in": diaos})
        t = sum(counts.values())
        num += counts.get(cc, 0)
        tot += t
    return num, tot


def iso_hakka(profile: Profile, results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    c1 = _initial_counts(profile, ("並", "定", "羣"), ("上", "去", "入"), lei_non_c=True)
    asp, t1, p1 = _share(c1, lambda k: onset_category(k) == "ASP")
    c2 = profile.tone.get(("上", "全濁"), Counter())
    P = profile.tone_anchor("平")
    q2 = c2.get(P, 0) if P else 0
    t2 = sum(c2.values())
    p2 = q2 / t2 if t2 else 0.0
    c3h = Counter()
    for (mu, _lei, _deng, hu, _diao), cnt in profile.initial.items():
        if mu in ("曉", "匣") and hu == "合":
            c3h.update(cnt)
    fv, t3, p3 = _share(c3h, lambda k: onset_fricative_labial(k) in ("F", "V"))
    stop, t4a = retention_by_type(profile, CODA_GROUPS[:3])
    nas, t4b = retention_by_type(profile, CODA_GROUPS[3:])
    p4a = stop / t4a if t4a else 0.0
    p4b = nas / t4b if t4b else 0.0
    ok = [p1 >= 0.50, p2 >= 0.25, p3 >= 0.40, (p4a >= 0.50 and p4b >= 0.50)]
    score = sum(ok)
    state = ["NONE", "WEAK", "PARTIAL", "STRONG", "FULL"][score]
    names = ["aspiration", "shang_ping", "xiao_xia_f", "coda_conservation"]
    secondary = ""
    for i, good in enumerate(ok):
        if not good:
            secondary = names[i]
            break
    return {
        "state_code": state,
        "dominant_reflex": f"{score}/4",
        "support_count": score,
        "total_count": 4,
        "dominant_ratio": score / 4.0,
        "secondary_reflex": secondary,
        "secondary_ratio": 1.0 - score / 4.0,
        "entropy_bits": _binary_entropy(score / 4.0),
    }


def iso_tingzhou(profile: Profile, results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    open_ru = sum(profile.coda_ru.get(k, 0) for k in ("ZERO", "GLOTTAL", "NASAL_V"))
    t_ru = sum(profile.coda_ru.values())
    p1 = open_ru / t_ru if t_ru else 0.0
    qu = results["TONE_19"]["state_code"] == "SPLIT"
    p3 = profile.nasalized / profile.total if profile.total else 0.0
    ok = [p1 >= 0.50, qu, p3 >= 0.05]
    score = sum(ok)
    state = ["NONE", "WEAK", "PARTIAL", "FULL"][score]
    return {
        "state_code": state,
        "dominant_reflex": f"{score}/3",
        "support_count": score,
        "total_count": 3,
        "dominant_ratio": score / 3.0,
        "secondary_reflex": "" if score == 3 else ["entering_loss", "qu_split", "nasal_vowel"][ok.index(False)],
        "secondary_ratio": 1.0 - score / 3.0,
        "entropy_bits": _binary_entropy(score / 3.0),
    }


def iso_she(profile: Profile, results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    p1 = profile.y_count / profile.total if profile.total else 0.0
    t_ru = sum(profile.coda_ru.values())
    g = profile.coda_ru.get("GLOTTAL", 0)
    p2 = g / t_ru if t_ru else 0.0
    p3 = profile.nasalized / profile.total if profile.total else 0.0
    v = profile.voiced_retained
    p4 = v / profile.voiced_total if profile.voiced_total else 0.0
    ok = [p1 >= 0.02, p2 >= 0.02, p3 >= 0.02, p4 >= 0.20]
    score = sum(ok)
    state = "HIGH" if score == 4 else "MODERATE" if score >= 2 else "LOW" if score == 1 else "NONE"
    return {
        "state_code": state,
        "dominant_reflex": f"{score}/4",
        "support_count": score,
        "total_count": 4,
        "dominant_ratio": score / 4.0,
        "secondary_reflex": "" if score == 4 else ["y_vowel", "glottal", "nasal_v", "voiced_retention"][ok.index(False)],
        "secondary_ratio": 1.0 - score / 4.0,
        "entropy_bits": _binary_entropy(score / 4.0),
    }


def iso_yue(profile: Profile, results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    c = _initial_counts(profile, ("並", "定", "從", "澄", "崇", "船", "羣"),
                        ("上", "去", "入"), lei_non_c=True)
    unasp, t1, p1 = _share(c, lambda k: onset_category(k) in ("UNASP", "VOICED"))
    stop, t2 = retention_by_type(profile, CODA_GROUPS[:3])
    p2 = stop / t2 if t2 else 0.0
    a = p1 >= 0.40
    b = p2 >= 0.50
    state = ("YUE_LIKE" if a and b else "MANDARIN_LIKE" if a and not b
             else "HAKKA_LIKE" if not a and b else "MIXED_LOSS")
    support = int(a) + int(b)
    return {
        "state_code": state,
        "dominant_reflex": f"unasp={p1:.2f};stop={p2:.2f}",
        "support_count": support,
        "total_count": 2,
        "dominant_ratio": support / 2.0,
        "secondary_reflex": "stop_retention" if b else "stop_loss",
        "secondary_ratio": 0.5,
        "entropy_bits": _binary_entropy(0.5 * (p1 + p2)),
    }


def iso_asp(profile: Profile, results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    mus = ("並", "定", "從", "澄", "崇", "船", "羣")
    support = 0
    total = 0
    hit = 0
    for mu in mus:
        c = _initial_counts(profile, (mu,), ("上", "去", "入"), lei_non_c=(mu == "並"))
        n_asp, n_tot, share = _share(c, lambda k: onset_category(k) == "ASP")
        support += n_asp
        total += n_tot
        if n_tot >= 3 and share >= 0.50:
            hit += 1
    state = ("ALL_ASP" if hit == 7 else "MOSTLY_ASP" if hit >= 5
             else "MIXED" if hit >= 3 else "MOSTLY_UNASP")
    return {
        "state_code": state,
        "dominant_reflex": f"{hit}/7",
        "support_count": hit,
        "total_count": 7,
        "dominant_ratio": hit / 7.0,
        "secondary_reflex": f"asp_tokens={support}/{total}" if total else "",
        "secondary_ratio": 1.0 - hit / 7.0,
        "entropy_bits": _binary_entropy(hit / 7.0),
    }


def iso_nl(profile: Profile, results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    c1 = Counter()
    for (mu, _lei, deng, _hu, _diao), cnt in profile.initial.items():
        if mu == "泥" and deng == "一":
            c1.update(cnt)
    c2 = Counter()
    for (mu, _lei, deng, _hu, _diao), cnt in profile.initial.items():
        if mu in ("泥", "孃") and deng in ("三", "四"):
            c2.update(cnt)
    c3 = Counter()
    for (mu, _lei, deng, _hu, _diao), cnt in profile.initial.items():
        if mu == "來" and deng in ("三", "四"):
            c3.update(cnt)

    def nl(c: Counter) -> Tuple[int, int]:
        n = sum(v for k, v in c.items() if onset_sonorant(k) == "N")
        l = sum(v for k, v in c.items() if onset_sonorant(k) == "L")
        return n, l

    n1, l1 = nl(c1)
    n2, l2 = nl(c2)
    n3, l3 = nl(c3)
    if n1 + l1 + n2 + l2 + n3 + l3 == 0:
        state = "OTHER"
        support = 0
    elif (n1 + n2) >= (l1 + l2) and l3 >= n3 and (n1 + n2) > 0:
        state = "DISTINCT_NL"
        support = n1 + n2 + l3
    elif (l1 + l2) > (n1 + n2) and l3 >= n3:
        state = "MERGED_L"
        support = l1 + l2 + l3
    elif n3 > l3 and (n1 + n2) >= (l1 + l2):
        state = "MERGED_N"
        support = n1 + n2 + n3
    else:
        state = "PARTIAL"
        support = max(n1, l1) + max(n2, l2) + max(n3, l3)
    if state in ("DISTINCT_NL", "MERGED_L", "MERGED_N"):
        support = 3
    elif state == "PARTIAL":
        support = 2
    else:
        support = 0
    return {
        "state_code": state,
        "dominant_reflex": f"N={n1 + n2};L={l1 + l2};lai_L={l3}",
        "support_count": support,
        "total_count": 3,
        "dominant_ratio": support / 3.0,
        "secondary_reflex": "",
        "secondary_ratio": 0.0,
        "entropy_bits": 0.0,
    }


def iso_coda(profile: Profile, results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    retained = 0
    support = 0
    total = 0
    for cc, shes, diaos in CODA_GROUPS:
        counts = gather(profile, "coda", {"she_in": shes, "diao_in": diaos})
        t = sum(counts.values())
        n = counts.get(cc, 0)
        total += t
        if t and n / t >= 0.50:
            retained += 1
            support += n
    state = ("CONSERVATIVE_6" if retained == 6 else "MOSTLY_5" if retained == 5
             else "MODERATE_4" if retained == 4 else "REDUCED_3" if retained == 3
             else "HEAVILY_REDUCED")
    return {
        "state_code": state,
        "dominant_reflex": f"{retained}/6",
        "support_count": retained,
        "total_count": 6,
        "dominant_ratio": retained / 6.0,
        "secondary_reflex": "",
        "secondary_ratio": 1.0 - retained / 6.0,
        "entropy_bits": _binary_entropy(retained / 6.0),
    }


def iso_tone(profile: Profile, results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    inv = results["TONE_17"]["state_code"]
    n = {"T3_OR_LESS": 3, "T4": 4, "T5": 5, "T6": 6, "T7": 7, "T8_PLUS": 8}.get(inv, 6)
    ru = results["TONE_18"]["state_code"]
    qu = results["TONE_19"]["state_code"]
    shang = results["TONE_20"]["state_code"]
    loss = results["CODA_11"]["state_code"]
    if n >= 7 and qu == "SPLIT":
        state = "SEVEN_SPLIT_QU"
    elif n == 6 and ru == "SPLIT" and qu != "SPLIT":
        state = "SIX_STANDARD"
    elif n == 6 and qu == "SPLIT":
        state = "SIX_SPLIT_QU"
    elif n == 5 and qu == "SPLIT" and loss in ("MAJOR_LOSS", "COMPLETE_LOSS"):
        state = "FIVE_TINGZHOU"
    elif n <= 4:
        state = "REDUCED"
    else:
        state = "OTHER"
    support = sum(1 for x in (ru, qu, shang) if x == "SPLIT")
    total = 3
    return {
        "state_code": state,
        "dominant_reflex": f"n={n};ru={ru};qu={qu};shang={shang}",
        "support_count": support,
        "total_count": total,
        "dominant_ratio": support / total,
        "secondary_reflex": "",
        "secondary_ratio": 1.0 - support / total,
        "entropy_bits": _binary_entropy(support / total),
    }


def iso_strata(profile: Profile, results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    hs = []
    for diao in ("平", "上", "去", "入"):
        for qz in ("全清", "次清", "全濁", "次濁"):
            c = profile.tone.get((diao, qz), Counter())
            if sum(c.values()) >= 3:
                hs.append(entropy_bits(c))
    if not hs:
        return _missing_result(ISO_STRATA_CODES)
    mean_h = sum(hs) / len(hs)
    state = "LOW" if mean_h < 0.50 else "MODERATE" if mean_h <= 1.20 else "HIGH"
    support = sum(1 for h in hs if h <= 1.00)
    return {
        "state_code": state,
        "dominant_reflex": f"meanH={mean_h:.2f}",
        "support_count": support,
        "total_count": len(hs),
        "dominant_ratio": support / len(hs),
        "secondary_reflex": "",
        "secondary_ratio": 1.0 - support / len(hs),
        "entropy_bits": mean_h,
    }


ISO_FUNCS = {
    "iso_hakka": iso_hakka,
    "iso_tingzhou": iso_tingzhou,
    "iso_she": iso_she,
    "iso_yue": iso_yue,
    "iso_asp": iso_asp,
    "iso_nl": iso_nl,
    "iso_coda": iso_coda,
    "iso_tone": iso_tone,
    "iso_strata": iso_strata,
}


def compute_features(profile: Profile) -> Dict[str, Dict[str, Any]]:
    results: Dict[str, Dict[str, Any]] = {}
    for f in FEATURES:
        if f["kind"] in ISO_FUNCS:
            continue
        results[f["id"]] = compute_base(profile, f)
    for f in FEATURES:
        if f["kind"] in ISO_FUNCS:
            results[f["id"]] = ISO_FUNCS[f["kind"]](profile, results)
    return results


# ---------------------------------------------------------------------------
# Output writers
# ---------------------------------------------------------------------------

def build_catalog(lect_count: int) -> Dict[str, Any]:
    domain_counts = Counter(f["domain"] for f in FEATURES)
    group_counts = Counter(f["domain_group"] for f in FEATURES)
    features = []
    for f in FEATURES:
        item = {
            "id": f["id"],
            "name": f["name"],
            "domain": f["domain"],
            "domain_group": f["domain_group"],
            "description": f["description"],
            "mc_condition": f["mc_condition"],
            "target_slot": f["target_slot"],
            "reflex_metric": f["reflex_metric"],
            "min_sample_size": f["min_sample_size"],
            "sample_unit": f["sample_unit"],
            "state_rule": f["state_rule"],
            "codes": f["codes"],
            "selector": f["selector"],
        }
        if f.get("code_shapes"):
            item["shape_classes"] = f["code_shapes"]
        features.append(item)
    return {
        "schema_version": "1.0",
        "generated_by": "work/w4_mc/align_mc_231.py",
        "lect_count": lect_count,
        "lects": {
            "base_count": 229,
            "diachronic_slices": [
                {"slug": "meixian-1995", "parent_slug": "meixian",
                 "source_contains": "梅縣詞典", "year": 1995},
                {"slug": "meixian-2020", "parent_slug": "meixian",
                 "source_contains": "標準音詞典", "year": 2020},
            ],
            "total_count": lect_count,
        },
        "inputs": {
            "normalized_chars": _project_relative(NORMALIZED),
            "guangyun_csv": _project_relative(GY_CSV),
            "hakka_db": _project_relative(Hakka_DB),
            "subgroup_fix_map": _project_relative(SUBGROUP_MAP),
        },
        "feature_count": len(features),
        "domain_counts": {d: domain_counts.get(d, 0) for d in DOMAINS},
        "domain_group_counts": {d: group_counts.get(d, 0) for d in DOMAIN_GROUPS},
        "min_sample_size_default": 5,
        "missing_value": MISSING,
        "features": features,
    }


def write_catalog(path: Path, catalog: Dict[str, Any]) -> str:
    data = json.dumps(catalog, ensure_ascii=False, indent=2, sort_keys=False) + "\n"
    path.write_text(data, encoding="utf-8")
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def write_innovations(path: Path, results_by_lect: Dict[str, Dict[str, Dict[str, Any]]]) -> str:
    buf = []
    w = csv.writer(_LineWriter(buf), delimiter="\t", lineterminator="\n")
    w.writerow(INNOVATION_COLUMNS)
    for slug in sorted(results_by_lect):
        res = results_by_lect[slug]
        for f in FEATURES:
            r = res[f["id"]]
            w.writerow([
                slug, f["id"], r["state_code"], r["dominant_reflex"],
                int(r["support_count"]), int(r["total_count"]),
                _fmt(r["dominant_ratio"]), r["secondary_reflex"],
                _fmt(r["secondary_ratio"]), _fmt(r["entropy_bits"]),
            ])
    data = "".join(buf)
    path.write_text(data, encoding="utf-8")
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


class _LineWriter:
    """Tiny file-like object collecting csv output into a list of strings."""

    def __init__(self, sink: List[str]):
        self.sink = sink

    def write(self, s: str) -> int:
        self.sink.append(s)
        return len(s)


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

def _tier_of(slug: str, tiers: Dict[str, str]) -> str:
    if slug.startswith("meixian-"):
        return "core"
    return tiers.get(slug, "unknown")


def load_tier_map() -> Dict[str, str]:
    con = sqlite3.connect(str(Hakka_DB))
    try:
        return {slug: tier for slug, tier in con.execute("select slug, tier from dialects")}
    finally:
        con.close()


def load_tone_exclusions(meta: Dict[str, Dict[str, Any]]) -> Dict[str, set]:
    """Labels used for 變調/小稱/輕聲 are not lexical tone categories."""
    out: Dict[str, set] = {}
    for slug, m in meta.items():
        excl = set()
        try:
            tones = json.loads(m.get("tones_json") or "{}")
        except json.JSONDecodeError:
            tones = {}
        for k, v in tones.items():
            name = (v or {}).get("name") or ""
            if any(marker in name for marker in ("變", "变", "小稱", "小称", "輕", "轻", "连读", "連讀")):
                excl.add(str(k))
        out[slug] = excl
    return out


def load_dialect_meta() -> Dict[str, Dict[str, Any]]:
    con = sqlite3.connect(str(Hakka_DB))
    con.row_factory = sqlite3.Row
    try:
        out = {}
        for r in con.execute("select * from dialects"):
            out[r["slug"]] = dict(r)
        return out
    finally:
        con.close()


def run(
    out_dir: Path,
    keep_slugs: Optional[set] = None,
    skip_diagnostics: bool = False,
) -> Dict[str, Any]:
    t0 = time.time()
    out_dir.mkdir(parents=True, exist_ok=True)
    positions, char_pos = load_mc()
    equivalent_variants, overlap_variants = load_variants()
    forms = load_forms()
    rows_by, stats = load_readings(forms, keep_slugs=keep_slugs)
    if keep_slugs is None or "meixian" in keep_slugs:
        add_meixian_slices(rows_by)
    get_cand = make_candidate_lookup(
        char_pos,
        equivalent_variants,
        overlap_variants,
    )

    lects = sorted(rows_by)
    tiers = load_tier_map()
    meta = load_dialect_meta()
    tone_excl = load_tone_exclusions(meta)

    aligned_by: Dict[str, List[Tuple[Reading, MCPosition, float, int]]] = {}
    profiles: Dict[str, Profile] = {}
    results_by: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for slug in lects:
        aligned = em_align_lect(rows_by[slug], positions, get_cand)
        aligned_by[slug] = aligned
        parent = slug.split("-")[0] if slug.startswith("meixian-") else slug
        profiles[slug] = build_profile(slug, aligned, len(rows_by[slug]), tone_excl.get(parent, set()))
        results_by[slug] = compute_features(profiles[slug])

    catalog = build_catalog(len(lects))
    catalog_sha = write_catalog(out_dir / "mc_feature_catalog.json", catalog)
    innov_sha = write_innovations(out_dir / "mc_innovations_231.tsv", results_by)

    # Aligned table: concatenate per-lect blocks; write incrementally to keep memory low.
    aligned_path = out_dir / "mc_aligned_231.tsv.gz"
    n_aligned = 0
    with open(aligned_path, "wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, compresslevel=6) as gz:
            import io
            with io.TextIOWrapper(gz, encoding="utf-8", newline="") as f:
                w = csv.writer(f, delimiter="\t", lineterminator="\n")
                w.writerow(ALIGNED_COLUMNS)
                for slug in lects:
                    for r, pos, post, strict in sorted(aligned_by[slug], key=lambda x: (x[0].char, x[0].seq)):
                        candidate_set = get_cand(r.char)
                        via = 0 if pos.idx in candidate_set.own_indices else 1
                        w.writerow([
                            slug, r.char, r.seq, r.bipa, r.broad, r.onset, r.medial,
                            r.nucleus, r.coda, r.tone, r.contour, pos.pos,
                            pos.mu, pos.qz, pos.she, pos.deng, pos.hu, pos.diao,
                            _fmt(post), via, strict,
                        ])
                        n_aligned += 1

    elapsed = time.time() - t0
    summary = {
        "out_dir": str(out_dir),
        "lects": lects,
        "lect_count": len(lects),
        "stats": stats,
        "mc_positions": len(positions),
        "mc_distinct_pos": len({p.pos for p in positions}),
        "mc_characters": len(char_pos),
        "aligned_rows": n_aligned,
        "runtime_seconds": elapsed,
        "catalog_sha256": catalog_sha,
        "innovations_sha256": innov_sha,
        "tiers": tiers,
        "meta": meta,
        "profiles": profiles,
        "results": results_by,
        "aligned_by": aligned_by,
        "catalog": catalog,
    }
    if not skip_diagnostics:
        write_diagnostics(out_dir, summary)
    return summary


# ---------------------------------------------------------------------------
# Diagnostics (Markdown)
# ---------------------------------------------------------------------------

def _pct(n: int, d: int) -> str:
    return f"{100.0 * n / d:.1f}%" if d else "—"


def _feature_map(results: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    return results


def _core_table(lects: Sequence[str], results_by: Dict[str, Dict[str, Dict[str, Any]]]) -> List[str]:
    rows = []
    rows.append("| 方言點 | 全濁仄送氣 | 濁去 | 泥來 | 入聲尾 | 調類數 | 韻尾保守 | 客家束 | 汀州束 |")
    rows.append("|---|---|---|---|---|---|---|---|---|")
    for slug in lects:
        r = results_by[slug]
        rows.append("| `{}` | {} ({}) | {} ({}) | {} ({}) | {} ({}) | {} ({}) | {} ({}) | {} | {} |".format(
            slug,
            r["INIT_02"]["state_code"], r["INIT_02"]["dominant_reflex"],
            r["TONE_11"]["state_code"], r["TONE_11"]["dominant_reflex"],
            r["INIT_18"]["state_code"], r["INIT_18"]["dominant_reflex"],
            r["CODA_06"]["state_code"], r["CODA_06"]["dominant_reflex"],
            r["TONE_17"]["state_code"], r["TONE_17"]["dominant_reflex"],
            r["ISO_07"]["state_code"], r["ISO_07"]["dominant_reflex"],
            r["ISO_01"]["state_code"], r["ISO_02"]["state_code"],
        ))
    return rows


def write_diagnostics(out_dir: Path, summary: Dict[str, Any]) -> None:
    lects: List[str] = summary["lects"]
    results_by = summary["results"]
    profiles = summary["profiles"]
    catalog = summary["catalog"]
    meta = summary["meta"]
    tiers = summary["tiers"]
    stats = summary["stats"]
    domain_counts = catalog["domain_counts"]
    group_counts = catalog["domain_group_counts"]

    # Per-tier coverage
    tier_rows = []
    tier_rows.append("| Tier | Lects | Input readings | Aligned | Coverage | Mean posterior | Strict 1:1 |")
    tier_rows.append("|---|---:|---:|---:|---:|---:|---:|")
    for tier in TIER_ORDER:
        slugs = [s for s in lects if _tier_of(s, tiers) == tier]
        if not slugs:
            continue
        inp = sum(profiles[s].input_rows for s in slugs)
        ali = sum(profiles[s].aligned_rows for s in slugs)
        post = (sum(profiles[s].mean_posterior * profiles[s].aligned_rows for s in slugs) / ali) if ali else 0.0
        strict = sum(profiles[s].strict_rows for s in slugs)
        tier_rows.append(f"| {tier} | {len(slugs)} | {inp:,} | {ali:,} | {_pct(ali, inp)} | {post:.3f} | {_pct(strict, ali)} |")

    # Per-lect coverage (sorted, top/bottom)
    cov = sorted(
        ((s, profiles[s].input_rows, profiles[s].aligned_rows,
          profiles[s].aligned_rows / profiles[s].input_rows if profiles[s].input_rows else 0.0)
         for s in lects),
        key=lambda x: (x[3], x[0]),
    )
    cov_rows = []
    cov_rows.append("| 方言點 | Input | Aligned | Coverage | Mean posterior |")
    cov_rows.append("|---|---:|---:|---:|---:|")
    sample = cov[:12] + cov[-12:] if len(cov) > 24 else cov
    for s, inp, ali, ratio in sample:
        cov_rows.append(f"| `{s}` | {inp:,} | {ali:,} | {ratio:.1%} | {profiles[s].mean_posterior:.3f} |")

    # Feature completeness
    miss_rows = []
    miss_rows.append("| Feature | Domain | Min sample | Missing lects | Missing rate | Mean dominant ratio | Mean entropy (bit) |")
    miss_rows.append("|---|---|---:|---:|---:|---:|---:|")
    by_feature: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for s in lects:
        for fid, r in results_by[s].items():
            by_feature[fid].append(r)
    for f in catalog["features"]:
        vals = by_feature[f["id"]]
        miss = sum(1 for r in vals if r["state_code"] == MISSING)
        ratios = [r["dominant_ratio"] for r in vals if r["state_code"] != MISSING]
        ents = [r["entropy_bits"] for r in vals if r["state_code"] != MISSING]
        miss_rows.append("| {} | {} | {} | {} | {} | {} | {} |".format(
            f["id"], f["domain"], f["min_sample_size"], miss,
            _pct(miss, len(vals)),
            f"{sum(ratios) / len(ratios):.3f}" if ratios else "—",
            f"{sum(ents) / len(ents):.3f}" if ents else "—",
        ))

    # Domain missing summary
    dom_rows = []
    dom_rows.append("| Domain group | Features | Mean missing rate | Worst feature | Worst rate |")
    dom_rows.append("|---|---:|---:|---|---:|")
    for g in DOMAIN_GROUPS:
        fids = [f["id"] for f in catalog["features"] if f["domain_group"] == g]
        rates = []
        worst = ("", 0.0)
        for fid in fids:
            vals = by_feature[fid]
            miss = sum(1 for r in vals if r["state_code"] == MISSING)
            rate = miss / len(vals) if vals else 0.0
            rates.append(rate)
            if rate > worst[1]:
                worst = (fid, rate)
        dom_rows.append(f"| {g} | {len(fids)} | {sum(rates) / len(rates):.1%} | {worst[0]} | {worst[1]:.1%} |")

    # Core 10 + standard
    core_slugs = [s for s in lects if _tier_of(s, tiers) == "core"]
    core_slugs += [s for s in lects if _tier_of(s, tiers) == "standard"]
    core_slugs = sorted(set(core_slugs), key=lambda s: (tiers.get(s, "z"), s))

    # She / island / historical highlights (authoritative flags from W1's fix map)
    fix = json.loads(SUBGROUP_MAP.read_text(encoding="utf-8"))
    she = [s for s in fix["flags"]["she_slugs"] if s in lects]
    island = [s for s in fix["flags"]["strict_island_slugs"] if s in lects]
    dispersed = [s for s in fix["flags"]["dispersed_slugs"] if s in lects]
    hist = [s for s in fix["flags"]["historical_slugs"] if s in lects]
    slice_rows = []
    slice_rows.append("| Slice | N | Mean y-present | Mean ʔ-coda | Mean nasalised | Mean coda conservatism | Mean tone inventory |")
    slice_rows.append("|---|---:|---:|---:|---:|---:|---:|")
    for label, group in (("She 畲話", she), ("Strict island 嚴格方言島", island),
                         ("Dispersed 散居方言島", dispersed), ("Historical 歷史文獻", hist)):
        if not group:
            continue
        ys = [results_by[s]["FIN_21"]["dominant_ratio"] for s in group]
        gl = [results_by[s]["CODA_09"]["dominant_ratio"] for s in group]
        nv = [results_by[s]["CODA_10"]["dominant_ratio"] for s in group]
        cc = [results_by[s]["ISO_07"]["dominant_ratio"] for s in group]
        ti = Counter(results_by[s]["TONE_17"]["dominant_reflex"] for s in group)
        ti_disp = "; ".join(f"{k}×{v}" for k, v in ti.most_common(3))
        slice_rows.append(f"| {label} | {len(group)} | {sum(ys)/len(ys):.1%} | {sum(gl)/len(gl):.1%} | {sum(nv)/len(nv):.1%} | {sum(cc)/len(cc):.1%} | {ti_disp} |")

    lines = []
    lines.append("# W4 — 231-Lect 《廣韻》 EM Alignment & Innovation Diagnostics\n")
    lines.append(f"- **Runtime**: {summary['runtime_seconds']:.1f}s")
    lines.append(f"- **Lect universe**: {summary['lect_count']} (229 base + 2 Meixian diachronic slices)")
    lines.append(f"- **Guangyun positions**: {summary['mc_positions']:,} 小韻 / {summary['mc_distinct_pos']:,} distinct 音韻地位")
    base_kept = sum(profiles[s].input_rows for s in lects if not s.startswith("meixian-"))
    slice_input_rows = sum(profiles[s].input_rows for s in lects if s.startswith("meixian-"))
    lines.append(f"- **Rows read**: {stats.get('read', 0):,}; **base rows kept**: {base_kept:,}; "
                 f"**Meixian slice rows**: +{slice_input_rows:,}; **EM-aligned**: {summary['aligned_rows']:,}")
    lines.append(f"- **Filtered**: dirty+empty={stats.get('skip_dirty_empty', 0):,}, multisyllable={stats.get('skip_multisyllable', 0):,}, "
                 f"simplified form={stats.get('skip_simplified_form', 0):,}, non-Hanzi={stats.get('skip_non_hanzi', 0):,}")
    lines.append(f"- **Features**: {catalog['feature_count']} ({domain_counts}); groups {group_counts}")
    total_cells = sum(len(results_by[s]) for s in lects)
    missing_cells = sum(1 for s in lects for r in results_by[s].values() if r["state_code"] == MISSING)
    lines.append(f"- **Missing `?` cells**: {missing_cells:,} / {total_cells:,} ({_pct(missing_cells, total_cells)})")
    lines.append(f"- **Catalog SHA256**: `{summary['catalog_sha256']}`")
    lines.append(f"- **Matrix SHA256**: `{summary['innovations_sha256']}`\n")

    lines.append("## 1. Per-tier alignment coverage\n")
    lines.extend(tier_rows)
    lines.append("")
    lines.append("## 2. Per-lect coverage (lowest 12 / highest 12)\n")
    lines.extend(cov_rows)
    lines.append("")
    lines.append("## 3. Feature completeness heatmap\n")
    lines.extend(dom_rows)
    lines.append("")
    lines.append("<details><summary>Full per-feature missingness ({})</summary>\n".format(len(catalog["features"])))
    lines.extend(miss_rows)
    lines.append("\n</details>\n")
    lines.append("## 4. Core-dialect validation against `Hakka-TshetUinh/synthesis/sound_laws.md`\n")
    lines.extend(_core_table(core_slugs, results_by))
    lines.append("")
    lines.append("## 5. Notable She / Island / Historical slices\n")
    lines.extend(slice_rows)
    lines.append("")
    if she:
        top_she = sorted(she, key=lambda x: (-results_by[x]["CODA_09"]["dominant_ratio"], x))[:6]
        lines.append("**Top She ʔ-coda lects**: " + "、".join(
            f"`{x}` ({results_by[x]['CODA_09']['dominant_ratio']:.1%})" for x in top_she) + "\n")
    if island:
        top_isl = sorted(island, key=lambda x: (-results_by[x]["FIN_21"]["dominant_ratio"], x))[:6]
        lines.append("**Top island y-vowel lects**: " + "、".join(
            f"`{x}` ({results_by[x]['FIN_21']['dominant_ratio']:.1%})" for x in top_isl) + "\n")
    if hist:
        lines.append("**Historical slices**:\n")
        lines.append("| Lect | Input | Aligned | Coverage | Tone inventory | Coda index |")
        lines.append("|---|---:|---:|---:|---|---|")
        for x in hist:
            p = profiles[x]
            lines.append(f"| `{x}` | {p.input_rows:,} | {p.aligned_rows:,} | {_pct(p.aligned_rows, p.input_rows)} | "
                         f"{results_by[x]['TONE_17']['state_code']} | {results_by[x]['ISO_07']['state_code']} |")
        lines.append("")
    if she:
        lines.append("**She lects**: " + ", ".join(f"`{s}`" for s in she) + "\n")
    if hist:
        lines.append("**Historical lects**: " + ", ".join(f"`{s}`" for s in hist) + "\n")
    lines.append("## 6. Subgroup composition (W1 normalized map)\n")
    lines.append("| Subgroup | Lects |")
    lines.append("|---|---:|")
    for sg, n in sorted(fix.get("subgroup_counts_normalized", {}).items(), key=lambda kv: (-kv[1], kv[0])):
        lines.append(f"| {sg} | {n} |")
    lines.append("")
    lines.append("## 7. Method notes\n")
    lines.append("- EM uses three rounds of unsupervised alignment over `(onset, rhyme=medial+nucleus+coda, tone)` "
                 "with Guangyun contexts `(聲母, 等, 呼)`, `(呼, 等, 韻, 舒/入, 聲母部位)`, and `(清濁, 調類)`, "
                 "following `sinitic-lexicon-skills/shared/phon_utils.py` and `profile_mc_rules.py`.")
    lines.append("- Reflexes are computed from `clts_broad` (BIPA kept in `clts_bipa` for diagnostics), so author-spelling "
                 "variants such as `x` vs `h` do not create spurious innovation states.")
    lines.append("- `form == '簡'` rows are excluded for `core`, `standard`, and `taiwan` tiers; `mcpdict` rows carry no "
                 "`form` metadata and are retained.")
    lines.append("- State codes are discrete and multistate; `?` is emitted when `total_count < min_sample_size` "
                 "(default 5; 3 for rare MC cells).")
    lines.append("")
    (out_dir / "mc_alignment_diagnostics.md").write_text("\n".join(lines), encoding="utf-8")


def write_summary(out_dir: Path, summary: Dict[str, Any]) -> None:
    lects = summary["lects"]
    results_by = summary["results"]
    profiles = summary["profiles"]
    catalog = summary["catalog"]
    stats = summary["stats"]
    tiers = summary["tiers"]
    meta = summary["meta"]
    core = [s for s in lects if _tier_of(s, tiers) == "core"] + [s for s in lects if _tier_of(s, tiers) == "standard"]
    core = sorted(set(core), key=lambda s: (tiers.get(s, "z"), s))
    slices = [s for s in lects if s.startswith("meixian-")]

    def st(slug, fid):
        return results_by[slug][fid]["state_code"]

    core6 = ("meixian", "huiyang", "dabu-baihou", "xingning", "wuhua", "changting")
    checks = [
        ("全濁仄聲送氣（並/定/羣）",
         all(st(s, "INIT_02") in ("ASP", "MIXED") and st(s, "INIT_04") in ("ASP", "MIXED")
             and st(s, "INIT_13") in ("ASP", "MIXED") for s in core6),
         "; ".join(f"{s}={st(s,'INIT_02')}/{st(s,'INIT_04')}/{st(s,'INIT_13')}" for s in core6)),
        ("長汀入聲塞尾丟失 + 5 調",
         st("changting", "CODA_11") in ("COMPLETE_LOSS", "MAJOR_LOSS") and st("changting", "TONE_17") == "T5",
         f"CODA_11={st('changting','CODA_11')}, CODA_04/05/06={st('changting','CODA_04')}/{st('changting','CODA_05')}/{st('changting','CODA_06')}, TONE_17={st('changting','TONE_17')}"),
        ("泥來合流（淡水/香港/寶安）",
         all(st(s, "INIT_18") == "L" for s in ("huiyang-danshui", "hongkong-newterritories", "shenzhen-baoan")),
         "、".join(f"{s}={st(s,'INIT_18')}({results_by[s]['INIT_18']['dominant_reflex']})" for s in ("huiyang-danshui", "hongkong-newterritories", "shenzhen-baoan"))),
        ("泥來分立（梅縣/長汀/興寧/大埔/惠陽1987）",
         all(st(s, "INIT_18") == "N" for s in ("meixian", "changting", "xingning", "dabu-baihou", "huiyang-1987")),
         "、".join(f"{s}={st(s,'INIT_18')}({results_by[s]['INIT_18']['dominant_reflex']})" for s in ("meixian", "changting", "xingning", "dabu-baihou", "huiyang-1987"))),
        ("濁去歸上（五華）vs 歸去（梅縣/惠陽）vs 獨立陽去（長汀）",
         st("wuhua", "TONE_11") == "TO_SHANG" and st("meixian", "TONE_11") == "TO_QU"
         and st("huiyang", "TONE_11") == "TO_QU" and st("changting", "TONE_11") == "INDEP",
         f"wuhua={st('wuhua','TONE_11')}({results_by['wuhua']['TONE_11']['dominant_reflex']}), meixian={st('meixian','TONE_11')}({results_by['meixian']['TONE_11']['dominant_reflex']}), huiyang={st('huiyang','TONE_11')}({results_by['huiyang']['TONE_11']['dominant_reflex']}), changting={st('changting','TONE_11')}({results_by['changting']['TONE_11']['dominant_reflex']})"),
        ("梅縣/四縣 -p/-t/-k 與 -m/-n/-ŋ 保留",
         all(st(s, fid) == code for s in ("meixian", "tw-sixian")
             for fid, code in (("CODA_04", "P"), ("CODA_05", "T"), ("CODA_06", "K"),
                               ("CODA_01", "M"), ("CODA_02", "N"), ("CODA_03", "NG"))),
         "、".join(f"{s}: {st(s,'CODA_04')}/{st(s,'CODA_05')}/{st(s,'CODA_06')} + {st(s,'CODA_01')}/{st(s,'CODA_02')}/{st(s,'CODA_03')}" for s in ("meixian", "tw-sixian"))),
    ]
    lines = []
    lines.append("# W4 Summary — 231-Lect 《廣韻》 EM Alignment & Historical Phonological Innovation Matrix\n")
    lines.append("## Deliverables\n")
    lines.append("| File | Content |")
    lines.append("|---|---|")
    lines.append("| `align_mc_231.py` | Deterministic pipeline + CLI |")
    lines.append("| `mc_aligned_231.tsv.gz` | 21-column aligned character table, 231 lects |")
    lines.append("| `mc_feature_catalog.json` | 105-feature multistate catalog |")
    lines.append("| `mc_innovations_231.tsv` | 231 × 105 innovation matrix (10 columns) |")
    lines.append("| `test_align_mc.py` | Pytest suite |")
    lines.append("| `mc_alignment_diagnostics.md` | Coverage, completeness, core validation |")
    lines.append("")
    lines.append("## Headline numbers\n")
    lines.append(f"- **Lects**: {summary['lect_count']} = 229 base + {len(slices)} Meixian diachronic slices")
    lines.append(f"- **Guangyun 小韻 positions**: {summary['mc_positions']:,} ({summary['mc_distinct_pos']:,} distinct 音韻地位); indexed characters: {summary['mc_characters']:,}")
    total_input = sum(profiles[s].input_rows for s in lects)
    lines.append(f"- **Input readings across 231 lects**: {total_input:,}; **EM-aligned**: {summary['aligned_rows']:,} "
                 f"({_pct(summary['aligned_rows'], total_input)})")
    lines.append(f"- **Features**: {catalog['feature_count']} = tone {catalog['domain_counts']['tone']} + "
                 f"initial {catalog['domain_counts']['initial']} + final {catalog['domain_counts']['final']} + "
                 f"coda {catalog['domain_counts']['coda']} + isogloss {catalog['domain_counts']['isogloss']}")
    total_cells = sum(len(results_by[s]) for s in lects)
    missing_cells = sum(1 for s in lects for r in results_by[s].values() if r["state_code"] == MISSING)
    variable = 0
    for f in catalog["features"]:
        states = {results_by[s][f["id"]]["state_code"] for s in lects} - {MISSING}
        if len(states) >= 2:
            variable += 1
    lines.append(f"- **Matrix cells**: {total_cells:,}; **missing `?`**: {missing_cells:,} ({_pct(missing_cells, total_cells)})")
    lines.append(f"- **Variable features**: {variable}/{catalog['feature_count']} have ≥2 observed states")
    lines.append(f"- **Runtime**: {summary['runtime_seconds']:.1f}s")
    lines.append(f"- **Determinism**: catalog `{summary['catalog_sha256'][:16]}…`, matrix `{summary['innovations_sha256'][:16]}…`")
    lines.append("")
    lines.append("## Per-tier coverage & feature completeness\n")
    lines.append("| Tier | Lects | Input | Aligned | Coverage | Mean posterior |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for tier in TIER_ORDER:
        slugs = [x for x in lects if _tier_of(x, tiers) == tier]
        if not slugs:
            continue
        inp = sum(profiles[x].input_rows for x in slugs)
        ali = sum(profiles[x].aligned_rows for x in slugs)
        post = (sum(profiles[x].mean_posterior * profiles[x].aligned_rows for x in slugs) / ali) if ali else 0.0
        lines.append(f"| {tier} | {len(slugs)} | {inp:,} | {ali:,} | {_pct(ali, inp)} | {post:.3f} |")
    lines.append("")
    lines.append("| Domain group | Features | Missing `?` cells |")
    lines.append("|---|---:|---:|")
    for g in DOMAIN_GROUPS:
        fids = [f["id"] for f in catalog["features"] if f["domain_group"] == g]
        miss = sum(1 for x in lects for fid in fids if results_by[x][fid]["state_code"] == MISSING)
        lines.append(f"| {g} | {len(fids)} | {miss} |")
    lines.append("")
    lines.append("## Ground-truth cross-check\n")
    lines.append("| Check | Result | Evidence |")
    lines.append("|---|---|---|")
    for name, ok, ev in checks:
        lines.append(f"| {name} | {'PASS' if ok else 'FAIL'} | {ev} |")
    lines.append("")
    lines.append("## Core-dialect validation table\n")
    lines.append("Core 10 (`sound_laws.md`) + standard Huiyang + the two Meixian diachronic slices. "
                 "Columns: 全濁仄送氣 (INIT_02), 濁去 (TONE_11), 泥來 (INIT_18), 入聲尾 (CODA_06), "
                 "調類數 (TONE_17), 韻尾保守 (ISO_07), 客家束 (ISO_01), 汀州束 (ISO_02).\n")
    lines.extend(_core_table(core, results_by))
    lines.append("")
    lines.append("## Meixian diachronic slices\n")
    lines.append("| Slice | Input | Aligned | Coverage | Non-missing features |")
    lines.append("|---|---:|---:|---:|---:|")
    for s in slices:
        p = profiles[s]
        miss = sum(1 for r in results_by[s].values() if r["state_code"] == MISSING)
        lines.append(f"| `{s}` | {p.input_rows:,} | {p.aligned_rows:,} | {p.aligned_rows/p.input_rows:.1%} | {catalog['feature_count']-miss}/{catalog['feature_count']} |")
    lines.append("")
    lines.append("## Notable slices\n")
    fix = json.loads(SUBGROUP_MAP.read_text(encoding="utf-8"))
    she = [s for s in fix["flags"]["she_slugs"] if s in lects]
    island = [s for s in fix["flags"]["strict_island_slugs"] if s in lects]
    dispersed = [s for s in fix["flags"]["dispersed_slugs"] if s in lects]
    hist = [s for s in fix["flags"]["historical_slugs"] if s in lects]
    lines.append(f"- **She 畲話 lects ({len(she)})**: " + ", ".join(f"`{s}`" for s in she[:12]) + (" …" if len(she) > 12 else ""))
    lines.append(f"- **Strict island 嚴格方言島 lects ({len(island)})**: " + ", ".join(f"`{s}`" for s in island[:12]) + (" …" if len(island) > 12 else ""))
    lines.append(f"- **Dispersed 散居方言島 lects ({len(dispersed)})**: " + ", ".join(f"`{s}`" for s in dispersed[:12]) + (" …" if len(dispersed) > 12 else ""))
    lines.append(f"- **Historical 歷史文獻 lects ({len(hist)})**: " + ", ".join(f"`{s}`" for s in hist))
    if she:
        top_she = sorted(she, key=lambda x: (-results_by[x]["CODA_09"]["dominant_ratio"], x))[:5]
        lines.append("- **Top She ʔ-coda lects**: " + "、".join(
            f"`{x}` ({results_by[x]['CODA_09']['dominant_ratio']:.1%})" for x in top_she))
    if island:
        top_isl = sorted(island, key=lambda x: (-results_by[x]["FIN_21"]["dominant_ratio"], x))[:5]
        lines.append("- **Top island y-vowel lects**: " + "、".join(
            f"`{x}` ({results_by[x]['FIN_21']['dominant_ratio']:.1%})" for x in top_isl))
    lines.append("")
    lines.append("## Reproduce\n")
    lines.append("```bash")
    lines.append("cd work/w4_mc")
    lines.append(".venv/bin/python scripts/align_mc_231.py --out-dir data/mc --diagnostics")
    lines.append(".venv/bin/python -m pytest -q")
    lines.append("```")
    lines.append("")
    (out_dir / "SUMMARY.md").write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--out-dir", type=Path, default=WORK, help="Output directory (default: work/w4_mc)")
    ap.add_argument("--lects", default=None, help="Comma-separated lect subset (testing only)")
    ap.add_argument("--skip-diagnostics", action="store_true", help="Skip Markdown diagnostics")
    ap.add_argument("--diagnostics", action="store_true", help="Write Markdown diagnostics (default unless --skip-diagnostics)")
    args = ap.parse_args(argv)

    keep = None
    if args.lects:
        keep = {s.strip() for s in args.lects.split(",") if s.strip()}
    t0 = time.time()
    summary = run(args.out_dir, keep_slugs=keep, skip_diagnostics=args.skip_diagnostics)
    if not args.skip_diagnostics:
        write_summary(args.out_dir, summary)
    print(json.dumps({
        "out_dir": str(args.out_dir),
        "lect_count": summary["lect_count"],
        "aligned_rows": summary["aligned_rows"],
        "feature_count": summary["catalog"]["feature_count"],
        "runtime_seconds": round(summary["runtime_seconds"], 3),
        "catalog_sha256": summary["catalog_sha256"],
        "innovations_sha256": summary["innovations_sha256"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
