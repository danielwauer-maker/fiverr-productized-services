# C.5.4.2 — Legacy estimate label compatibility

Local C.5.4.1 QA: 127 discovered, 124 passed, 1 failed, 2 skipped. All five new HTTP integration tests passed. Existing operator regression expected the text Internal estimate, which the C.5.4 label change removed. Restore that label while retaining the explicit legacy heuristic and unverified warning. Preserve the existing regression unchanged and strengthen the commercial UI test to require both labels. QA pending. No changes to scoring, prices, approvals, or exports.
