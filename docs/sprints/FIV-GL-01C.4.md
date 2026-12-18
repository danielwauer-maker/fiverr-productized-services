# FIV-GL-01C.4 — Optimization Potential Intelligence

## Scope and baseline

Starting commit `dd99dd6b283be458c882b527f959fa688fbf0f8c`; baseline QA 90 passed, 0 failed, 0 skipped. The Gig remains paused. This package adds internal, conditional V1 score scenarios without changing scoring, priority, coverage weighting, pricing, customer reports or exports. Manual Windows acceptance for C.1–C.4 is outstanding. Local release QA: 101 discovered, 101 passed, 0 failed, 0 skipped; draft PR CI is reported in the handover.

## Method and reference

Scenarios remove only selected confirmed rule IDs from an independent collection and re-run the V1 evaluator. Unresolved review suppresses numeric scenarios. Coverage, evidence limitations, recommendation prerequisites and proposed validation qualify the result; they do not change score arithmetic. Scenario IDs are deterministic content hashes, and the internal custom preview is transient. Actual implementation, runtime and validated improvement are unavailable.

Actual synthetic Standard reference: **78/100 Good**, ten confirmed, P1/P2/P3 6/2/2, 22 deductions. No changes 78 (+0); quick wins DMA-003/GOV-003/REL-001 86 (+8); P1 95 (+17); P1/P2 98 (+20); all confirmed 100 (+22); custom DAX-003/DAX-005 80 (+2). See `docs/OPTIMIZATION_POTENTIAL_V2.md` for every selected ID, category changes, the floor/non-additivity example and limitations. The conditional 98 is not an independently validated optimized reference.

The C.3 snapshot remains 0% strict coverage, 22.41% partial and 45/58 not assessed. A hypothetical 100 does not establish complete technical quality. The existing approval, locking, atomic generation and customer-export controls apply; changed scenarios require a fresh compatible assessment and approval. The customer report does not include scenarios. No manual Windows or real-customer C.4 acceptance has occurred.

## Roadmap and remaining limits

No implementation hours, costs, financial ROI, measured performance, actual optimization or validated score change are generated. Redaction is not infallible. The current coverage method has no trusted fully-assessed path: C.6/C.7 must require sufficient actual evidence, documented evaluation and independently traceable expert/business/runtime validation, without arbitrary full flags. Next: **FIV-GL-01C.5 — Commercial Intelligence**. C.6 parser/detector hardening and C.7 customer-safe evidence and integration QA remain later work.
