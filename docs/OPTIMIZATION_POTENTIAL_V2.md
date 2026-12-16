# Optimization Potential V2

## Purpose and boundary

The internal model compares the current assessed V1 Health Score with conditional arithmetic scenarios. It does not implement a recommendation, execute DAX or Power BI, measure runtime, establish financial return or validate a post-implementation score. A hypothetical 100/100 is a theoretical known-finding ceiling, not a prediction, a guarantee, a defect-free result or proof of full coverage. Customer-safe projection belongs to C.7; customer report design belongs to FIV-GL-01D. The Gig remains paused.

## Schema, identity and methodology

`assessment.optimization_potential_v2` uses schema `2.0` and methodology `2.0-v1-reevaluation-1`. With unresolved expert review it contains `review_required` and no numeric scenarios or finding potentials; the UI continues to suppress provisional scores. Otherwise, each scenario includes an assessment identifier, baseline score/band/categories, selected and remaining confirmed rule IDs, linked recommendation and evidence IDs, nominal deductions, conditional target/band/category changes, prerequisites, exceptions, implementation risks, proposed validation and evidence limits. `implementation_dependencies` is `unknown` with no invented rule dependencies. Coverage is copied separately and never used as a scoring multiplier. Runtime and business impact are `unavailable`; validated score and change are null. Operator review is required.

The baseline identifier hashes canonical non-secret assessment values, rule/priority metadata, evidence/recommendation IDs, coverage and methodology. Each `scenario2_` ID hashes canonical sorted-key JSON of the scenario excluding its ID. There are no timestamps, temporary directories or random IDs in the identity. Selected IDs and linked references are sorted; repeated selections are deduplicated. Unknown, rejected, candidate and unresolved rule selections fail. Integrity validation checks the hash, schema, score and category arithmetic, selected rules, bands and unavailable outcome states. These hashes are consistency identifiers, not authentication signatures.

For each simulation, the existing V1 evaluator is rerun over the confirmed findings remaining after selection. The original assessment and decisions are not modified. Re-evaluation respects each category's zero floor: nominal deductions may exceed recoverable score. Individual marginal gains cannot safely be added, because findings can overlap behind a category floor. Every combined scenario is evaluated independently. Manual confirmed findings without V2 object evidence remain possible arithmetic inputs, but their missing evidence is shown.

## Standard and custom selections

The fixed order is no changes; quick wins; P1; P1 and P2; and all confirmed findings, labelled **Theoretical known-finding resolution ceiling**. Quick wins use the existing configured definition exactly: medium/high business impact, low effort and severity other than low; they do not imply an implementation duration. A custom scenario accepts an explicit subset of confirmed rule IDs, sorts and deduplicates it, and uses the same server-side evaluator. The UI preview is transient and does not change the stored assessment or approval.

For the actual synthetic Standard reference, baseline is **78/100 Good**, with 10 confirmed findings, P1/P2/P3 6/2/2 and 22 nominal deductions:

| Scenario | Selected rule IDs | Nominal | Conditional gain | Conditional target |
|---|---|---:|---:|---:|
| No changes | none | 0 | 0 | 78 |
| Quick wins | DMA-003, GOV-003, REL-001 | 8 | 8 | 86 |
| P1 | DAX-007, DMA-003, GOV-003, PERF-001, REL-001, REL-002 | 17 | 17 | 95 |
| P1/P2 | DAX-003, DAX-007, DMA-003, DMA-004, GOV-003, PERF-001, REL-001, REL-002 | 20 | 20 | 98 |
| All confirmed | DAX-003, DAX-004, DAX-005, DAX-007, DMA-003, DMA-004, GOV-003, PERF-001, REL-001, REL-002 | 22 | 22 | 100 |
| Example custom | DAX-003, DAX-005 | 2 | 2 | 80 |

These are recomputed by the evaluator, not hardcoded. Conditional 98 is not the independently assessed optimized reference fixture; that 98/100 reference has not been independently reproduced in this development phase. All-confirmed category changes are model +5, relationships +6, DAX +6, performance +3 and governance +2; other categories +0. The associated actual coverage remains 0% strict, 22.41% partial, with 45/58 rules not assessed. Coverage qualifies interpretation but does not change the arithmetic.

A saturation regression uses four confirmed business rules with 12 nominal deductions against a 10-point category. Removing BIZ-001 (nominal 3) restores 1 point, BIZ-002 (nominal 2) restores 0, and removing both restores 3—not the sum of their individual gains. This is hypothetical test data, not a measured improvement.

## Security, privacy and limitations

Persisted scenarios are part of the processed assessment and existing fingerprint consistency checks. Changes in source, evidence, recommendations, coverage or scenario methodology invalidate incompatible approval; failed processing or stale generation fails closed. Scenarios cannot authorize delivery and are excluded from customer artifacts. Per-order locking and source protection remain unchanged. Internal scenarios reuse minimized evidence and recommendations; pattern redaction is not infallible and legacy internal records may contain sensitive metadata. No external analysis service is used.

The current coverage implementation cannot establish `fully_assessed`. A mandatory later C.6/C.7 requirement is a trusted path requiring actual sufficient evidence, documented rule evaluation and independently traceable expert, business and/or runtime validation. Arbitrary full-coverage flags and rule-level finding decisions alone must not establish full coverage. No C.4 manual Windows acceptance has occurred. No actual optimization or post-implementation result is claimed.
