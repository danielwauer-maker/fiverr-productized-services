# Assessment Coverage V2

## Purpose and boundary

Coverage is an internal account of evidence and evaluation, separate from the existing Health Score, expert finding review, catalog size and detector capability. A high category score or an empty finding/review list is not proof of quality or complete coverage. Coverage does not grant delivery approval and introduces no minimum release threshold. It is not included in customer exports or current customer reports; a customer-safe projection belongs to C.7 and report integration to FIV-GL-01D. Commercial launch remains blocked.

## Schema and methodology

Each processed assessment contains `assessment.coverage_v2`, schema `2.0`, methodology `2.0-conservative-1`, with one record per catalog rule (58). Each record records catalog category/mode, package scope and applicability, detector capability and actual execution outcome, source availability/completeness and object count, finding and operator-decision status, evidence IDs, runtime/business status, coverage classification, rationale, missing evidence and limitations. The `cov2_` ID is SHA-256 over canonical sorted-key JSON of the record excluding the ID. Records are sorted by rule ID; categories follow the eight Health Score category order; evidence IDs are sorted. No generation timestamp, random ID or absolute project path enters the coverage record.

Detector execution records describe the 13 V1 loops actually reached: input type and parsed object/page count, candidate count and evidence IDs, source completeness and outcome. Outcomes distinguish `candidate_detected`, `no_candidate`, `input_unavailable`, `inconclusive`, `failed` and `not_implemented`. A scan of zero objects is not a negative result. A JSON parse error makes an otherwise negative visual scan inconclusive. An analyzer failure that aborts processing produces no successful assessment and cannot approve delivery; `failed` also exists for an execution that can be explicitly recorded. The V1 parser only recognizes limited TMDL and JSON structures; it cannot establish complete model coverage or runtime execution.

Coverage states are mutually exclusive:

- `fully_assessed`: reserved for a future method able to establish all applicable source, evaluation, expert, business and runtime requirements with traceable evidence. **This version never emits it**, because it has no trustworthy full-completeness or runtime attestation mechanism. An expert finding confirmation does not supply that proof.
- `partially_assessed`: an implemented static loop ran on one or more parsed relevant objects, with or without a candidate, but source completeness, semantics, context or runtime evidence remain insufficient. It does not assert that every object or the full rule was checked.
- `not_assessed`: no implemented detector ran, or a recorded execution failed or was inconclusive. A manually confirmed or rejected finding alone does not establish a full rule evaluation.
- `applicability_unknown`: a detector had no parsed relevant inputs, so absence and relevance cannot be established.
- `not_applicable`: only an explicit operator decision with a documented rationale; missing evidence is never treated as non-applicability.
- `out_of_scope`: only an explicit documented scope exclusion. Existing package profiles define no rule-level exclusions, so the default for all packages is in scope.

Optional `order.coverage_scope_decisions` is a map keyed by rule ID, with `status` of `out_of_scope` or `not_applicable` and an operator rationale of at least ten characters. Invalid IDs, statuses or missing rationales fail processing. These decisions are separate from finding confirmation/rejection, participate in assessment consistency checks and invalidate incompatible approvals. They are not bulk actions and no operator must review all 58 rules to close an assessment. Operators are responsible for making truthful, agreed decisions; the application does not independently verify their rationale.

## Formulas and reconciliation

`N_total` is catalog count. `N_in_scope = N_total - out_of_scope`. `N_denominator = N_in_scope - not_applicable`. Unknown applicability remains in the denominator. Strict percentage is `fully_assessed / N_denominator * 100`; partial percentage separately uses `partially_assessed / N_denominator * 100`, with no fractional credit. Percentages use integer arithmetic rounded half up to two decimals. A zero denominator yields `null`/Unavailable, not 100%. The six state counts sum to the catalog count; category totals use the same formula and sum to the overall counts. Coverage does not use Health Score weights.

Expert-review completion uses completed explicit expert confirmations/rejections divided by those decisions plus unresolved review items; automatic confirmations are excluded. A zero manual workload returns unavailable. Review completion is neither a coverage score nor evidence of full assessment. The registry capability distribution is displayed separately from execution and coverage.

## Reference fixture and limits

The actual synthetic Standard reference yields 58 in scope, no exclusions, denominator 58: **0 fully assessed (0.00% strict), 13 partially assessed (22.41%), 45 not assessed, 0 applicability-unknown, 0 not applicable and 0 out of scope**. This follows the limited parsed loops and is not an arbitrary target. The ten reference findings are all partially assessed: REL-001/002 require semantic and security context; DAX-003/004/005 require complete expressions and behavior; DAX-007 also requires cardinality and runtime evidence; DMA-003 requires time-intelligence/business context; DMA-004 requires model/grain context; PERF-001 lacks runtime and query-generating visual evidence; GOV-003 does not establish missing descriptions or business criticality. V1 Health Score remains 78/100 Good.

Per category, strict is 0% throughout; partial counts/rates are model 2/8 (25%), relationships 2/6 (33.33%), DAX 6/10 (60%), Power Query 0/6 (0%), performance 1/8 (12.50%), dashboard UX 0/6 (0%), business/KPI 0/6 (0%), governance 2/8 (25%). Remaining rules in each category are not assessed. These results do not validate unparsed objects or a real customer project.

Coverage is included in the deterministic processed assessment and therefore existing current-generation and approval comparisons. Changes in inputs, methodology or decisions require regeneration and a fresh approval. Processing failures fail closed. Internal records contain minimized rationale and evidence hashes; existing pattern-based redaction is not comprehensive and internal data must not be assumed customer-safe. Source data stays local; original projects are not changed. No C.3 manual Windows acceptance has been performed. See `docs/sprints/FIV-GL-01C.3.md` for test evidence and roadmap.
