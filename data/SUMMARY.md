# W2 Summary — CLTS/BIPA Normalization & 5-Slot Decomposition

## Deliverables

- `normalize_clts.py`
- `test_normalize_clts.py`
- `normalized_chars.tsv.gz`
- `clts_coverage_report.md`
- `sample_200_for_human_qc.tsv`
- `SUMMARY.md`
- `dirty_rows.tsv`
- `tone_anomalies.tsv`

## Exact metrics

- Rows normalized: **706,724**
- Dialects: **229**
- Distinct raw IPA strings: **31,586**
- Dirty rows: **62** (0.0088%)
- Rows with zero unknown BIPA segments: **706,724** (100.0000%)
- Non-dirty row coverage: **100.0000%**
- Segmental tokens: **1,998,316**; distinct types: **147**
- Unknown segment types: **0**
- Runtime: **7.19s**

## Coverage by tier

| tier | rows | dirty | coverage |
|---|---:|---:|---:|
| core | 66,595 | 0 | 100.0000% |
| mcpdict | 605,097 | 59 | 100.0000% |
| standard | 12,528 | 0 | 100.0000% |
| taiwan | 22,504 | 3 | 100.0000% |

## Human-QC sample

`sample_200_for_human_qc.tsv` contains exactly **200** rows, sampled deterministically (`seed=42`) with proportional-within-stratum dialect allocation:

| bucket | rows |
|---|---:|
| core | 40 / 40 |
| taiwan | 20 / 20 |
| mcpdict_heartland | 60 / 60 |
| mcpdict_she | 30 / 30 |
| mcpdict_island | 30 / 30 |
| mcpdict_historical | 20 / 20 |

## Validation

- Every token is validated against the official pyclts BIPA catalog.
- Run `pytest -q test_normalize_clts.py` (target: 100% pass).

## Reuse by W3/W5

```python
from normalize_clts import normalize_ipa
r = normalize_ipa('phak5', {'5': '5'},
                  source_style='kejia-tongyong-2004')
r.clts_bipa    # 'pʰ a k'
r.slots()      # ('pʰ', '', 'a', 'k')
```

## Commands

```bash
python normalize_clts.py          # regenerate every deliverable
pytest -q test_normalize_clts.py  # 156 tests
```

## Acceptance checks

| criterion | target | observed | status |
|---|---|---|---|
| all-row BIPA coverage | ≥ 99.5% | 100.0000% | PASS |
| non-dirty BIPA coverage | 100.0% | 100.0000% | PASS |
| UnknownSound tokens | 0 | 0 | PASS |
| QC sample | 200 rows, exact buckets | 200 | PASS |

