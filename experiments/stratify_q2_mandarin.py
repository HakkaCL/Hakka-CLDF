#!/usr/bin/env python3
"""Stratify E4 Q2 pan-Hakka irregular readings by Modern Mandarin (Putonghua)
alignment and 1860-1926 pre-Putonghua historical Hakka attestation.

Why this stratification is essential
------------------------------------
In the 2-D `(MC Surprisal x Peer Surprisal)` plane, any nationwide phonological
shift that moves many Hakka dialects simultaneously away from Middle Chinese
(*Guangyun*) produces **High MC Surprisal + Low Peer Surprisal** -- the exact
same Q2 quadrant as genuine archaic or substratum retentions.  Modern Putonghua
promotion and earlier Guanhua vernacular diffusion therefore account for a large
share of raw Q2 candidates (e.g. 拖 tʰo1 ~ Putonghua tuō, 摸 mo1 ~ mō,
跳 tʰiau5 ~ tiào, 礦 kʰɔŋ5 ~ kuàng, 拼 pʰin1 ~ pīn).

Crossing **Standard Mandarin phonological alignment** with **1860-1926
pre-Putonghua historical Hakka texts** (1860 Xin'an, 1900 Meihui, 1919 Tingzhou,
1926 Zonghe) cleanly separates Q2 into three objective, auditable strata:

1. ``native`` -- Pan-Hakka native irregularity / archaic or substratum hypothesis
   (departed feature contradicts *both* Middle Chinese and Modern Mandarin, e.g.
   蚊 mun1 vs. wén, 母 mu1 vs. mǔ, 貓 miau5 vs. māo, 褲 fu5 vs. kù,
   梯 tʰoi1 vs. tī, 膝 tsʰit7 vs. xī, 杉 tsʰam5 vs. shān).
2. ``mandarin_modern`` -- Post-1926 Modern Putonghua diffusion hypothesis (all departed
   slots match Standard Mandarin, the character IS attested in 1860-1926 historical
   texts, and those texts do NOT attest the irregular reflex, e.g. 拼 pʰin1, 估 ku1,
   礦 kʰɔŋ5, 闖 tsʰɔŋ3, 蝦 ha1, 杉 sa1).
3. ``mandarin_historical`` -- Guanhua / Putonghua-aligned vernacular shift hypothesis
   (all departed slots match Standard Mandarin, and the shift already emerged in
   1860-1926 pre-Putonghua texts and was subsequently reinforced by Putonghua,
   e.g. 拖 tʰo1, 摸 mo1, 跳 tʰiau5, 搭 tap7, 慌 fɔŋ1, 缸 kɔŋ1, 套 tʰau5).
4. ``mandarin_unattested_hist`` -- Mandarin-aligned, historically unattested (departed
   slots match Standard Mandarin, but the character has ZERO attestation in any of the
   four 1860-1926 historical inventories, so pre- vs. post-1926 dating is indeterminate).
"""

from __future__ import annotations

import csv
import json
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from pypinyin import Style, pinyin

REPO_ROOT = Path(__file__).resolve().parent.parent
E4_DIR = REPO_ROOT / "data" / "wp4" / "e4"
CANDIDATES_PATH = E4_DIR / "substratum_candidates.tsv"
RESULTS_PATH = E4_DIR / "results_e4.json"
DEFAULT_DB = REPO_ROOT.parent / "hakka" / "python" / "src" / "pyhakka" / "data" / "hakka.sqlite3"
WORDLIST_DIR = (
    REPO_ROOT / "cldf" / "wordlist"
    if (REPO_ROOT / "cldf" / "wordlist" / "forms.csv").exists()
    else REPO_ROOT.parent / "hakka-cldf" / "cldf" / "wordlist"
)

MAND_TONE_TO_HAKKA: dict[str, set[str]] = {
    "1": {"1"},
    "2": {"2"},
    "3": {"3", "4"},
    "4": {"5", "6"},
}

MAND_INIT_TO_HAKKA: dict[str, set[str]] = {
    "b": {"p"},
    "p": {"pʰ"},
    "m": {"m"},
    "f": {"f"},
    "d": {"t"},
    "t": {"tʰ"},
    "n": {"n", "ȵ", "ɲ"},
    "l": {"l"},
    "g": {"k"},
    "k": {"kʰ"},
    "h": {"h", "x", "f"},
    "j": {"ts", "tɕ", "k"},
    "q": {"tsʰ", "tɕʰ", "kʰ"},
    "x": {"s", "ɕ", "h"},
    "zh": {"ts", "tʃ", "tʂ"},
    "ch": {"tsʰ", "tʃʰ", "tʂʰ"},
    "sh": {"s", "ʃ", "ʂ"},
    "r": {"ɲ", "ȵ", "ŋ", "z", "ʐ", "j", "∅"},
    "z": {"ts"},
    "c": {"tsʰ"},
    "s": {"s"},
    "y": {"∅", "j", "ŋ", "ȵ", "ɲ"},
    "w": {"∅", "v", "ʋ", "w"},
    "": {"∅", "ŋ", "ʔ"},
}

_PINYIN_INITS = (
    "zh", "ch", "sh",
    "b", "p", "m", "f", "d", "t", "n", "l",
    "g", "k", "h", "j", "q", "x", "r", "z", "c", "s", "y", "w",
)

_IPA_ONSETS = (
    "tʃʰ", "tʂʰ", "tɕʰ", "tsʰ",
    "tʃ", "tʂ", "tɕ", "ts",
    "pʰ", "tʰ", "kʰ",
    "p", "t", "k", "b", "d", "g", "ɡ",
    "m", "n", "ȵ", "ɲ", "ŋ",
    "f", "v", "ʋ", "w", "s", "ʃ", "ʂ", "ɕ", "h", "x", "l", "j", "ʔ",
)

_ONSET_NORM = {
    "x": "h",
    "ʋ": "v",
    "w": "v",
    "tʃ": "ts",
    "tʂ": "ts",
    "tɕ": "ts",
    "tʃʰ": "tsʰ",
    "tʂʰ": "tsʰ",
    "tɕʰ": "tsʰ",
    "ʃ": "s",
    "ʂ": "s",
    "ɕ": "s",
}

STRATUM_COLUMNS = (
    "mandarin_pinyin",
    "mandarin_pinyin_num",
    "diff_dims",
    "mandarin_match_dims",
    "hist_1860_1926_ipa",
    "hist_char_attested",
    "hist_attested_irregular",
    "stratum",
)


def split_pinyin(py: str) -> tuple[str, str, str]:
    tone = py[-1] if py and py[-1] in "12345" else ""
    base = py[:-1] if tone else py
    for ini in _PINYIN_INITS:
        if base.startswith(ini):
            return ini, base[len(ini):], tone
    return "", base, tone


def mandarin_rhyme_compatible(
    mand_fin: str,
    irr_med: str,
    irr_nuc: str,
    irr_cod: str,
) -> bool:
    """Check whether a non-MC Hakka rhyme/coda matches Modern Mandarin broadly."""
    f = mand_fin.replace("ü", "v")
    mand_coda = "ŋ" if f.endswith("ng") else ("n" if f.endswith("n") else "∅")
    if mand_coda == "ŋ" and irr_cod == "ŋ":
        if (
            ("ang" in f and irr_nuc in {"a", "ɔ", "o"})
            or ("ong" in f and irr_nuc in {"u", "o", "ɔ"})
            or ("eng" in f or "ing" in f)
        ):
            return True
    if mand_coda == "n" and irr_cod == "n":
        return True
    if mand_coda == "∅":
        if irr_cod == "∅":
            if f in {"o", "uo"} and irr_nuc in {"o", "ɔ"}:
                return True
            if f in {"a", "ia", "ua"} and irr_nuc in {"a", "ɑ"}:
                return True
            if f in {"e", "ie", "ue", "ve"} and irr_nuc in {"e", "ɛ", "ə", "ɤ", "o", "ɔ"}:
                return True
            if f in {"i", "yi"} and irr_nuc in {"i", "ɿ", "ʅ"}:
                return True
            if f in {"u", "wu"} and irr_nuc in {"u"}:
                return True
        if irr_cod in {"∅", "u"}:
            if f in {"ao", "iao"} and irr_nuc in {"a", "ɑ", "ɔ", "o"}:
                return True
            if f in {"ou", "iou", "iu"} and irr_nuc in {"e", "o", "ə", "u", "i"}:
                return True
        if irr_cod in {"∅", "i"}:
            if f in {"ai", "uai"} and irr_nuc in {"a", "ɑ"}:
                return True
            if f in {"ei", "uei", "ui"} and irr_nuc in {"e", "i", "u", "o", "ɔ"}:
                return True
    return False


def parse_simple_ipa(ipa: str) -> tuple[str, str, str]:
    m = re.search(r"([0-9]+[a-c]?)$", ipa)
    tone = m.group(1) if m else ""
    seg = ipa[: m.start()] if m else ipa
    for on in _IPA_ONSETS:
        if seg.startswith(on) and len(seg) > len(on):
            return on, seg[len(on):], tone
    return "∅", seg, tone


def hist_matches_irregular(
    hist_list: list[tuple[str, str]],
    diff_dims: list[str],
    i_on: str,
    i_nuc: str,
    i_cod: str,
    i_ton: str,
) -> bool:
    """Return True if any 1860-1926 historical Hakka form exhibits the irregular reflex."""
    for _slug, ipa in hist_list:
        hon, hrh, hton = parse_simple_ipa(ipa)
        ok = True
        if "tone" in diff_dims and hton != i_ton:
            ok = False
        if "onset" in diff_dims:
            if _ONSET_NORM.get(hon, hon) != _ONSET_NORM.get(i_on, i_on):
                ok = False
        if "rhyme" in diff_dims:
            if i_cod != "∅":
                if not hrh.endswith(i_cod):
                    ok = False
            elif hrh and hrh[-1] in {"m", "n", "ŋ", "p", "t", "k", "ʔ"}:
                ok = False
            if i_nuc in {"o", "ɔ"} and not any(v in hrh for v in "oɔ"):
                ok = False
            elif i_nuc == "u" and "u" not in hrh:
                ok = False
            elif i_nuc == "a" and not any(v in hrh for v in "aɑɐ"):
                ok = False
            elif i_nuc == "i" and not any(v in hrh for v in "iɪɿʅ"):
                ok = False
            elif i_nuc in {"e", "ɛ"} and not any(v in hrh for v in "eɛə"):
                ok = False
        if ok:
            return True
    return False


def load_historical_readings(
    wordlist_dir: Path = WORDLIST_DIR,
    db_path: Path = DEFAULT_DB,
) -> dict[str, list[tuple[str, str]]]:
    """Load 1860-1926 historical Hakka forms from CLDF forms.csv or PyHakka SQLite."""
    hist_by_char: dict[str, list[tuple[str, str]]] = defaultdict(list)

    forms_csv = wordlist_dir / "forms.csv"
    langs_csv = wordlist_dir / "languages.csv"
    if forms_csv.is_file() and langs_csv.is_file():
        hist_id_to_label: dict[str, str] = {}
        with langs_csv.open("r", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                if row.get("Is_Historical") == "1":
                    hist_id_to_label[row["ID"]] = row["Original_Slug"].replace("mcp:", "")
        if hist_id_to_label:
            with forms_csv.open("r", encoding="utf-8", newline="") as fh:
                for row in csv.DictReader(fh):
                    lid = row.get("Language_ID", "")
                    if lid in hist_id_to_label:
                        ch = row.get("Wordform", "")
                        val = row.get("Value", "")
                        if ch and val:
                            hist_by_char[ch].append((hist_id_to_label[lid], val))
            for ch in hist_by_char:
                hist_by_char[ch].sort(key=lambda x: x[0])
            return hist_by_char

    if db_path.is_file():
        con = sqlite3.connect(str(db_path))
        try:
            rows = con.execute(
                """
                SELECT cr.char, d.slug, cr.ipa
                FROM char_readings cr
                JOIN dialects d ON d.id = cr.dialect_id
                WHERE d.is_historical = 1
                ORDER BY d.slug, cr.seq
                """
            ).fetchall()
            for ch, slug, ipa in rows:
                hist_by_char[str(ch)].append((str(slug).replace("mcp:", ""), str(ipa)))
        finally:
            con.close()
        return hist_by_char

    raise FileNotFoundError(
        f"Neither CLDF forms.csv ({forms_csv}) nor SQLite DB ({db_path}) found"
    )


def compute_top500_control(top500_path: Path) -> dict[str, dict[str, Any]]:
    """Apply the identical Mandarin-alignment check to top500_surprisal_audit.tsv."""
    if not top500_path.is_file():
        return {}
    by_quad: dict[str, dict[str, int]] = {}
    with top500_path.open("r", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            q = r["quadrant"]
            rec = by_quad.setdefault(q, {"total": 0, "mandarin_aligned": 0})
            rec["total"] += 1
            obs = r["observed_syllable"].split("|")
            exp = r["mc_expected_syllable"].split("|")
            if len(obs) != 5 or len(exp) != 5:
                continue
            i_on, i_med, i_nuc, i_cod, i_ton = obs
            e_on, e_med, e_nuc, e_cod, e_ton = exp
            diff_dims: list[str] = []
            if i_on != e_on:
                diff_dims.append("onset")
            if (i_med, i_nuc, i_cod) != (e_med, e_nuc, e_cod):
                diff_dims.append("rhyme")
            if i_ton != e_ton:
                diff_dims.append("tone")
            pys_num = pinyin(r["char"], style=Style.TONE3, heteronym=True)[0]
            best_match = 0
            for py in pys_num:
                m_ini, m_fin, m_ton = split_pinyin(py)
                m_cnt = 0
                if "tone" in diff_dims and i_ton in MAND_TONE_TO_HAKKA.get(m_ton, set()):
                    m_cnt += 1
                if "onset" in diff_dims and i_on in MAND_INIT_TO_HAKKA.get(m_ini, set()):
                    m_cnt += 1
                if "rhyme" in diff_dims and mandarin_rhyme_compatible(m_fin, i_med, i_nuc, i_cod):
                    m_cnt += 1
                if m_cnt > best_match:
                    best_match = m_cnt
            if diff_dims and best_match == len(diff_dims):
                rec["mandarin_aligned"] += 1
    out: dict[str, dict[str, Any]] = {}
    for q, rec in sorted(by_quad.items()):
        tot = rec["total"]
        ma = rec["mandarin_aligned"]
        out[q] = {
            "total": tot,
            "mandarin_aligned": ma,
            "mandarin_aligned_share": round(ma / tot, 4) if tot else 0.0,
        }
    return out


def stratify_candidates(
    candidates_path: Path = CANDIDATES_PATH,
    results_path: Path = RESULTS_PATH,
    wordlist_dir: Path = WORDLIST_DIR,
    db_path: Path = DEFAULT_DB,
) -> dict[str, Any]:
    """Enrich substratum_candidates.tsv and results_e4.json in place."""
    hist_by_char = load_historical_readings(wordlist_dir=wordlist_dir, db_path=db_path)

    with candidates_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        orig_fields = [f for f in (reader.fieldnames or []) if f not in STRATUM_COLUMNS]
        rows = list(reader)

    counts: Counter[str] = Counter()
    examples_by_stratum: dict[str, list[dict[str, Any]]] = defaultdict(list)

    enriched_rows: list[dict[str, str]] = []
    for row in rows:
        ch = row["char"]
        irr = row["shared_irregular_reflex"].split("|")
        exp = row["regular_mc_expected"].split("|")
        i_on, i_med, i_nuc, i_cod, i_ton = irr
        e_on, e_med, e_nuc, e_cod, e_ton = exp

        diff_dims: list[str] = []
        if i_on != e_on:
            diff_dims.append("onset")
        if (i_med, i_nuc, i_cod) != (e_med, e_nuc, e_cod):
            diff_dims.append("rhyme")
        if i_ton != e_ton:
            diff_dims.append("tone")

        pys_num = pinyin(ch, style=Style.TONE3, heteronym=True)[0]
        pys_tone = pinyin(ch, style=Style.TONE, heteronym=True)[0]
        best_idx = 0
        best_match_dims: list[str] = []
        for idx, py in enumerate(pys_num):
            m_ini, m_fin, m_ton = split_pinyin(py)
            m_dims: list[str] = []
            if "tone" in diff_dims and i_ton in MAND_TONE_TO_HAKKA.get(m_ton, set()):
                m_dims.append("tone")
            if "onset" in diff_dims and i_on in MAND_INIT_TO_HAKKA.get(m_ini, set()):
                m_dims.append("onset")
            if "rhyme" in diff_dims and mandarin_rhyme_compatible(m_fin, i_med, i_nuc, i_cod):
                m_dims.append("rhyme")
            if len(m_dims) > len(best_match_dims):
                best_match_dims = m_dims
                best_idx = idx

        mand_py_num = pys_num[best_idx] if pys_num else ""
        mand_py_mark = pys_tone[best_idx] if best_idx < len(pys_tone) else mand_py_num

        mand_full = bool(diff_dims) and len(best_match_dims) == len(diff_dims)
        hist_list = hist_by_char.get(ch, [])
        # Deduplicate while preserving chronological order
        seen_h: set[tuple[str, str]] = set()
        dedup_hist: list[tuple[str, str]] = []
        for pair in hist_list:
            if pair not in seen_h:
                seen_h.add(pair)
                dedup_hist.append(pair)

        has_hist_char = len(dedup_hist) > 0
        h_ok = hist_matches_irregular(dedup_hist, diff_dims, i_on, i_nuc, i_cod, i_ton) if has_hist_char else False
        if mand_full:
            if not has_hist_char:
                stratum = "mandarin_unattested_hist"
            elif h_ok:
                stratum = "mandarin_historical"
            else:
                stratum = "mandarin_modern"
        else:
            stratum = "native"

        counts[stratum] += 1
        hist_summary = " | ".join(f"{s}:{p}" for s, p in dedup_hist) if dedup_hist else ""

        out = {k: row[k] for k in orig_fields}
        out["mandarin_pinyin"] = mand_py_mark
        out["mandarin_pinyin_num"] = mand_py_num
        out["diff_dims"] = "+".join(diff_dims)
        out["mandarin_match_dims"] = "+".join(best_match_dims)
        out["hist_1860_1926_ipa"] = hist_summary
        out["hist_char_attested"] = "1" if has_hist_char else "0"
        out["hist_attested_irregular"] = "1" if h_ok else "0"
        out["stratum"] = stratum
        enriched_rows.append(out)

        if len(examples_by_stratum[stratum]) < 8:
            examples_by_stratum[stratum].append(
                {
                    "rank": int(row["rank"]),
                    "char": ch,
                    "example_ipa": row["example_raw_ipa"],
                    "mc_pos": row["mc_pos"],
                    "mandarin_pinyin": mand_py_mark,
                    "n_dialects": int(row["n_dialects_sharing_irregular"]),
                    "hist_1860_1926_ipa": hist_summary,
                }
            )

    out_fields = orig_fields + list(STRATUM_COLUMNS)
    with candidates_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=out_fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(enriched_rows)

    total = len(enriched_rows)
    mand_total = (
        counts["mandarin_modern"]
        + counts["mandarin_historical"]
        + counts["mandarin_unattested_hist"]
    )
    # Unique-character counts (each character counted once by its highest-ranked entry)
    seen_chars: set[str] = set()
    uniq_counts: Counter[str] = Counter()
    for er in enriched_rows:
        c = er["char"]
        if c not in seen_chars:
            seen_chars.add(c)
            uniq_counts[er["stratum"]] += 1
    n_uniq = len(seen_chars)
    top500_ctrl = compute_top500_control(candidates_path.parent / "top500_surprisal_audit.tsv")
    summary = {
        "classification_note": (
            "Automated source-stratum hypotheses across canonicalized (char, reflex) Q2 pairs; "
            "mandarin_unattested_hist separates Mandarin-aligned items with zero 1860-1926 "
            "attestation instead of defaulting them to mandarin_modern."
        ),
        "total_candidates": total,
        "unique_chars": n_uniq,
        "native": counts["native"],
        "mandarin_modern": counts["mandarin_modern"],
        "mandarin_historical": counts["mandarin_historical"],
        "mandarin_unattested_hist": counts["mandarin_unattested_hist"],
        "mandarin_aligned_total": mand_total,
        "native_share": round(counts["native"] / total, 4) if total else 0.0,
        "mandarin_modern_share": round(counts["mandarin_modern"] / total, 4) if total else 0.0,
        "mandarin_historical_share": round(counts["mandarin_historical"] / total, 4) if total else 0.0,
        "mandarin_unattested_hist_share": round(counts["mandarin_unattested_hist"] / total, 4) if total else 0.0,
        "mandarin_aligned_share": round(mand_total / total, 4) if total else 0.0,
        "unique_char_counts": {
            "total": n_uniq,
            "native": uniq_counts["native"],
            "mandarin_modern": uniq_counts["mandarin_modern"],
            "mandarin_historical": uniq_counts["mandarin_historical"],
            "mandarin_unattested_hist": uniq_counts["mandarin_unattested_hist"],
        },
        "top500_control": top500_ctrl,
        "examples_by_stratum": dict(examples_by_stratum),
    }

    if results_path.is_file():
        res = json.loads(results_path.read_text(encoding="utf-8"))
        res["q2_mandarin_stratification"] = summary
        results_path.write_text(
            json.dumps(res, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    return summary


if __name__ == "__main__":
    summary = stratify_candidates()
    print(json.dumps(summary, ensure_ascii=False, indent=2))
