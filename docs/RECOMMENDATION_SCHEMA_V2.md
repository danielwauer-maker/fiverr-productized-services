# Recommendation Intelligence V2

## Scope and trust boundary

`engine/recommendation_v2.py` derives internal, deterministic guidance only for confirmed rule-level findings. It uses the checked-in rule-specific registry and validated Evidence V2 records; it does not call external services, modify source files, automatically confirm findings, or prove that each listed object was inspected. Existing generic customer reports and package export allowlists are unchanged. These records are internal and are not an approved customer-safe projection. C.7 will address disclosure and customer-safe projection; FIV-GL-01D covers report redesign.

## Schema and identity

The `2.0` record includes rule and recommendation IDs; evidence IDs; title, observation, affected objects, rationale and potential impact; proposed actions, steps, prerequisites, exceptions and risks; proposed validation and acceptance criteria; context and evidence limitations; runtime and operator review flags; and code applicability. `before_code`, `proposed_code` and `code_language` at the record level are null where not applicable. Multiple object-specific examples are represented separately in `code_examples`, each linked to its evidence ID. Null denotes unavailable or inapplicable data, not a negative finding. `validation_status` is always `proposed_not_executed`.

IDs are SHA-256 of canonical sorted-key UTF-8 JSON excluding the ID, prefixed `rec2_`; they contain no raw source data. Evidence IDs are validated against their V2 records and sorted. Output is sorted by rule ID, and object order follows evidence IDs. An assessment includes the recommendation schema version and full records, so changes to generated recommendations or evidence invalidate a prior approval when the assessment is re-evaluated. Legacy assessments require regeneration. Rule confirmation does not imply object-level verification.

Statuses are `conditional_recommendation` when structured evidence exists and `insufficient_evidence` when it does not. Both require operator review; neither asserts that a proposed change is correct, applicable or executed. Missing evidence yields verification guidance and no invented objects. The checked-in `engine/recommendation_registry_v2.json` contains exactly one entry for each of the 58 catalog rules, with rule-specific action, evidence needs, exceptions and validation. A template is not proof of detection or assessment coverage.

## Conservative code examples

Only DAX-003 can produce a proposed code example: a complete, unredacted, untruncated single-line expression consisting solely of two simple measure references separated by `/`, with a simple safe measure name. The parser must identify the line boundary as complete. For the synthetic fixture this produces `Margin = DIVIDE([Profit], [Revenue])`. No alternate result is invented. Zero, blank, negative and positive denominators, totals and filter contexts must be validated; the proposal is not guaranteed equivalent and has not run in Power BI.

The parser is intentionally conservative and does not support arbitrary DAX or multiline expressions; truncated, redacted, ambiguous, complex and unsupported expressions yield no proposed code. DAX-004 never automatically generates SELECTEDVALUE code; preserve and validate alternate results, selection states, blanks and totals manually. COUNT and COUNTROWS are not universally equivalent; no automatic conversion is made. Iterators and high visual counts do not prove high cardinality, runtime latency or measured improvement.

## Safety and limitations

Potential business impacts are conditional guidance, not verified customer losses or quantified savings. No score increase, time savings, resource savings, implementation duration or cost is calculated. Validation plans are instructions for later work, not claims that tests occurred. A rule-specific exception or dependency can make an apparent change inappropriate. GOV-003 is a request to check documentation and ownership, not a claim that descriptions are missing or measures are business-critical. Date dimensions require business context; relationship and snowflake changes require semantic and security checks.

Recommendations use minimized V2 evidence and no raw V1 expressions. Pattern-based minimization cannot guarantee removal of every secret or personal datum; operators must review internal material. Raw legacy internal fields may still contain sensitive metadata. Never place internal records in customer exports without a future reviewed projection. Existing localhost-only operation, fingerprint validation, locking and generation isolation remain in force.

## Roadmap

C.1 Evidence Intelligence; C.2 Recommendation Intelligence; C.3 Assessment Coverage; C.4 Optimization Potential; C.5 Commercial Intelligence; C.6 Parser & Detector Hardening (multiline DAX, native PBIR, description inspection, justified detectors and format validation); C.7 Customer-Safe Evidence & Integration QA (explicit projections, disclosure controls, operator verification, realistic synthetic scenarios and commercial readiness). C.3–C.7 are not implemented here.
