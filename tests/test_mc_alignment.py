# -*- coding: utf-8 -*-
"""Regression tests for the Guangyun EM candidate model."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import align_mc_231 as align  # noqa: E402


def test_variant_tiers_give_own_readings_priority(monkeypatch, tmp_path):
    yitizi = tmp_path / "yitizi.txt"
    yitizi.write_text(
        "# header\n"
        "=甲丙  # 乙丁 are comment prose, not variants\n"
        "戊己  # 庚 is another comment\n",
        encoding="utf-8",
    )
    jih = tmp_path / "JihThex.csv"
    jih.write_text(
        "#字,全等,語義交疊,簡體,繁體\n"
        "甲,丙,乙,丁,\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(align, "YITIZI", yitizi)
    monkeypatch.setattr(align, "JIH", jih)
    monkeypatch.setattr(align, "THAJIH", tmp_path / "missing_tha.csv")
    monkeypatch.setattr(align, "STCHAR", tmp_path / "missing_st.txt")

    equivalent, overlap = align.load_variants()
    assert set(equivalent["甲"]) == {"丙", "丁"}
    assert "乙" not in equivalent["甲"]
    assert set(overlap["戊"]) == {"己"}
    assert "庚" not in overlap["戊"]
    # The simplified/traditional column is orthographic, not overlap.
    assert set(overlap["甲"]) == {"乙"}


def test_candidate_set_unions_full_variants_and_keeps_priors():
    char_pos = {
        "為": (0,),
        "爲": (0, 1),
        "樣": (),
        "㨾": (2,),
        "样": (3,),
    }
    get_cand = align.make_candidate_lookup(
        char_pos,
        {"為": ("爲",), "樣": ("样",)},
        {"樣": ("㨾",)},
    )
    wei = get_cand("為")
    assert wei.indices == (0, 1)
    assert wei.own_indices == (0,)
    assert wei.priors == (1.0, align.EQUIVALENT_PRIOR)
    sample = get_cand("樣")
    assert sample.indices == (2, 3)
    assert sample.priors == (align.OVERLAP_PRIOR, align.EQUIVALENT_PRIOR)


def test_em_can_choose_variant_position_for_the_variant_reading():
    positions = [
        align.MCPosition(
            idx=0, xy="1", pos="甲平", mu="甲", zu="", yin="", qz="",
            hu="", deng="", lei="", yun="", diao="平", she="",
            ini_ctx=0, fin_ctx=0, tone_ctx=0,
        ),
        align.MCPosition(
            idx=1, xy="2", pos="甲去", mu="甲", zu="", yin="", qz="",
            hu="", deng="", lei="", yun="", diao="去", she="",
            ini_ctx=0, fin_ctx=0, tone_ctx=1,
        ),
    ]
    char_pos = {"甲": (0,), "乙": (1,), "為": (0,), "爲": (0, 1)}
    get_cand = align.make_candidate_lookup(char_pos, {"為": ("爲",)}, {})

    def reading(ch: str, seq: int, tone: str) -> align.Reading:
        return align.Reading(
            ch, seq, "pa", "pa", "p", "", "a", "", tone, "", "", "core"
        )

    rows = (
        [reading("甲", i, "2") for i in range(10)]
        + [reading("乙", i, "5") for i in range(10)]
        + [reading("為", 0, "2"), reading("為", 1, "5")]
    )
    aligned = align.em_align_lect(rows, positions, get_cand)
    by_key = {(r.char, r.seq): p.pos for r, p, _post, _strict in aligned}
    assert by_key[("為", 0)] == "甲平"
    assert by_key[("為", 1)] == "甲去"
