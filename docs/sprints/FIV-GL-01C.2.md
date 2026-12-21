# FIV-GL-01C.2 — Recommendation Intelligence V2

## Scope and baseline

Starting commit `d65b29ec8083b057d77c3aef978ce7a8478d229c`; baseline QA 68 passed, 0 failed, 0 skipped. The Gig remains paused. This package creates internal recommendation records; scoring, customer reports, pricing and export policy are unchanged.

## Implementation

`engine/recommendation_registry_v2.json` represents all 58 rules with rule-specific actions, prerequisites, exceptions, risks, validation and context. `engine/recommendation_v2.py` binds deterministic `rec2_` records to validated V2 evidence IDs for confirmed findings. Missing static evidence results in `insufficient_evidence` and no invented objects. Suggestions remain conditional; validation is proposed, not executed. The operator page provides an internal preview. Recommendations are part of the processed assessment and therefore of the existing approval consistency checks; changed guidance, evidence or legacy assessment output requires regeneration and fresh approval.

Only a complete, unredacted, unambiguous single-line `[measure] / [measure]` pattern can yield a conditional DIVIDE example; it is not executed and zero/blank behavior requires validation. SELECTEDVALUE, COUNTROWS and iterator rewrites are not generated automatically. No customer data is sent to external APIs. See `docs/RECOMMENDATION_SCHEMA_V2.md` for schema and privacy limitations.

## Ten synthetic reference examples

- REL-001: assess `r1`/`r2` bidirectional filtering; compare slicers, totals and security before considering direction changes.
- REL-002: review `r2` many-to-many endpoints, grain and uniqueness; validate totals, duplicates and filtering before any bridge or redesign.
- DAX-003: `Margin = [Profit] / [Revenue]` has the conditional example `Margin = DIVIDE([Profit], [Revenue])`; test positive, negative, zero and blank denominators and contexts.
- DAX-004: review `Selected Region` selection and alternate result; test no, single and multiple selections, blanks and totals; no automatic code is proposed.
- DAX-005: review `Orders` counting intent; COUNT and COUNTROWS can differ for blanks, types and row semantics.
- DAX-007: inspect `Iterated Revenue`; no high-cardinality or performance claim is made without representative measurement.
- DMA-003: assess the observed date-like column and actual time-intelligence requirements before proposing a date dimension.
- DMA-004: review the observed dimension relationship and validate hierarchy, grain and totals; a snowflake is not inherently wrong.
- PERF-001: Executive has 16 observed visuals; query-generating count and latency are unknown. Use comparable Performance Analyzer measurements.
- GOV-003: observed measures are review candidates; actual missing descriptions and business criticality are unverified.

## Validation and limitations

The synthetic reference remains 78/100 Good, ten confirmed findings, P1/P2/P3 6/2/2 and 22 points deducted. Local release QA: 78 discovered, 78 passed, 0 failed, 0 skipped. The draft PR CI is reported in the handover. The optimized 98/100 scenario has not been independently reproduced. Redaction is not infallible; legacy internal evidence may contain sensitive expressions. Manual Windows acceptance of C.2 has not occurred. Current report quality is insufficient for commercial launch. Next: **FIV-GL-01C.3 — Assessment Coverage**; C.6 and C.7 are documented in the schema roadmap.
