# FIV-GL-01C.1 — Evidence Intelligence V2

## Scope

Introduce deterministic internal evidence for existing static detectors without changing the V1 scoring algorithm, package prices, customer report design or export allowlist. The Gig remains paused. Start: `e0e01366921015c19309269cec48149de5472ab0` on the existing `feature/fiv-gl-01c-assessment-intelligence-v2` branch. Baseline QA: 55 passed, 0 failed, 0 skipped.

## Implementation

`engine/evidence_v2.py` builds versioned, minimized records and stable canonical-content hashes. The analyzer attaches records to existing candidates; processing combines and deduplicates all distinct records per rule while preserving legacy evidence and the existing once-per-rule scoring contract. Rule-level expert decisions with no detected object have an empty V2 evidence list, not invented facts. The local operator interface shows internal V2 evidence and limitations. The processed assessment includes the evidence schema version so changed evidence participates in the existing result and approval checks. Legacy results that do not match the current assessment fail closed and need regeneration.

`engine/evidence_capabilities_v2.json` lists all 58 rules: 0 fully supported, 13 partial static, 15 expert-context required, 9 runtime-evidence required, 21 unsupported. These are detector/evidence capabilities, not actual assessment coverage. See `docs/EVIDENCE_SCHEMA_V2.md` for the full registry, source support, IDs, field semantics, redaction limits and static-versus-runtime boundaries.

## Synthetic reference evidence examples

For the supplied synthetic fixture, the V2 layer records: REL-001 relationships `r1` and `r2` with observed bidirectional filtering; REL-002 `r2` from `Budget.ProductKey` to `FactSales.ProductKey`, many-to-many; DAX-003 `Measures[Margin]` division; DAX-004 `Measures[Selected Region]` single-selection pattern; DAX-005 `Measures[Orders]` COUNT; DAX-007 `Measures[Iterated Revenue]` iterator; DMA-003 the date-like `FactSales[OrderDate]` column and no date-named table; DMA-004 dimension relationship `r3`; PERF-001 sixteen static visual records on Executive; GOV-003 observed measure metadata without claims that descriptions were actually checked. These are indicators, not proof of defects, cardinality, business requirements or runtime latency. Visual IDs are unknown where source JSON does not contain them.

## Validation and remaining work

The 78/100 Good reference, ten confirmed findings, P1/P2/P3 distribution 6/2/2, 22-point deduction, 3 automatic and 7 expert confirmations are tested using synthetic data. Local release QA: 68 discovered, 68 passed, 0 failed, 0 skipped. The new draft PR CI is reported separately in the handover. The optimized 98/100 scenario was not independently reproduced in this package. The rule catalog is not an assessment coverage score. Automated redaction cannot guarantee removal of all sensitive information, and legacy V1 internal evidence can still contain raw expressions. No manual Windows acceptance has been performed for C.1. Basic/Premium manual Windows and real customer acceptance remain outstanding; customer report quality remains insufficient for commercial launch. Next: **FIV-GL-01C.2 — Recommendation Intelligence**; report redesign and recovered design references remain for FIV-GL-01D.
