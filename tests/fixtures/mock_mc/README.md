# Mock Middle Chinese fixture (contract-compliant)

This directory is a miniature, deterministic stand-in for W4's real output. It
exists so `build_cldf.py --modules structure --mc-dir fixtures/mock_mc`
can exercise the full StructureDataset path before/without the real matrix.

It follows the exact contract in `specs/mc_innovation_schema.yaml`:

* `mc_feature_catalog.json` — a top-level object with a `features` list. Each
  feature has `id`, `name`, `domain` (`tone` | `initial` | `final` | `coda` |
  `isogloss`), `description`, `mc_condition`, `target_slot`,
  `min_sample_size`, and `codes` (`code_id`, `label`, `description`).
* `mc_innovations_231.tsv` — exactly the 10 contract columns:
  `dialect_slug`, `feature_id`, `state_code`, `dominant_reflex`,
  `support_count`, `total_count`, `dominant_ratio`, `secondary_reflex`,
  `secondary_ratio`, `entropy_bits`.
* `mc_aligned_231.tsv.gz` — a small excerpt of the 21-column W4 aligned table,
  used to unit-test MC parameter enrichment.

The fixture contains 12 features (37 codes), 6 lects, and 72 innovation cells.
One cell (`wuhua` / `FIN_01`) has `state_code="?"` with `total_count=2` to
exercise the CLDF missing-value path (empty `Value` and `Code_ID`). The
`Domain` values deliberately cover all five schema values, including both
`final` and `coda`.
