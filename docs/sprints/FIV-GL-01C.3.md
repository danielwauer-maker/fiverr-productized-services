# FIV-GL-01C.3 — Assessment Coverage Intelligence

## Scope and baseline

Starting commit `87a7272db48833e003fc3ee28ee23a7d57c6878e`; baseline release QA: 78 passed, 0 failed, 0 skipped. The Gig remains paused. This package adds internal coverage and detector execution records without changing Health Score deductions, weights, priorities, package prices, customer reports or exports. Manual Windows acceptance has not occurred for C.1, C.2 or C.3.

## Method and reference result

The 58 rules receive independent, deterministic coverage records. Capability is separate from actual execution and finding confirmation. In this conservative first method no rule is emitted as fully assessed: complete source, business and runtime attestation is not available. Positive and negative scans on parsed objects are partial; missing inputs are applicability unknown and absent/failed detectors are not assessed. Explicit documented operator decisions alone can mark an item out of scope or not applicable. Unknown applicability stays in the denominator. See `docs/ASSESSMENT_COVERAGE_V2.md` for the full schema, formulas and limits.

Actual synthetic Standard reference: **0 fully assessed, 13 partially assessed, 45 not assessed, 0 unknown, 0 not applicable, 0 out of scope**; denominator 58; strict **0.00%**, partial **22.41%**. The ten reference rules REL-001/002, DAX-003/004/005/007, DMA-003/004, PERF-001 and GOV-003 are all partial. Relationships need semantic/security checks, DAX needs context and potentially runtime evidence, date/snowflake needs business/model context, visual count is not timing, and GOV-003 does not verify descriptions or criticality.

| Category | Rules | Partial | Not assessed | Strict | Partial % |
|---|---:|---:|---:|---:|---:|
| Data model | 8 | 2 | 6 | 0% | 25% |
| Relationships | 6 | 2 | 4 | 0% | 33.33% |
| DAX | 10 | 6 | 4 | 0% | 60% |
| Power Query | 6 | 0 | 6 | 0% | 0% |
| Performance | 8 | 1 | 7 | 0% | 12.50% |
| Dashboard UX | 6 | 0 | 6 | 0% | 0% |
| Business/KPI | 6 | 0 | 6 | 0% | 0% |
| Governance | 8 | 2 | 6 | 0% | 25% |

## Security, validation and next work

Coverage is part of the processed assessment and existing approval consistency checks; changed inputs, methodology or scope decisions invalidate incompatible approvals. Processing failures block delivery; no customer artifact is added. The V1 reference remains 78/100 Good, ten confirmed findings, P1/P2/P3 6/2/2 and 22 points deducted. Local release QA: 90 discovered, 90 passed, 0 failed, 0 skipped; the draft PR CI is reported in the handover. The optimized 98/100 scenario was not independently reproduced. Redaction is not infallible, parser support remains limited, runtime/business validation is not automated, and the customer report does not yet show complete coverage. Next: **FIV-GL-01C.4 — Optimization Potential**; C.5 commercial intelligence, C.6 parser/detector hardening and C.7 customer-safe evidence and integration QA remain later work.
