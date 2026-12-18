# Customer report V2 — work in progress

This is a draft implementation for review, not a production or customer-acceptance release.
The operator must not deliver the generated reports to actual customers yet.

The synthetic reference rules use a separately curated, conservative customer-facing
projection. Unknown rules use a generic review message. The Basic image generator
replaces unsupported sub-scores and fixed schedules with assessment limitations.
The existing PDF layout is not yet a full implementation of the Basic design reference.
The Basic images display up to four findings and do not claim they cover all findings.
Long project names and card text are limited to available image space, with an
ellipsis when truncated. The image pages therefore do not preserve full input text;
the operator must verify the PDF and its own business-context inputs separately.

Managed Audit Center generations record a fingerprint of selected report-generation
source files and package profiles. A missing or changed fingerprint prevents download
of an old generation; finalization generates a new one. This is not a signature and
does not fingerprint interpreter, installed libraries, fonts or the standalone CLI.
Existing generations require regeneration. Windows acceptance and customer validation
are pending. No real optimization, measured performance gain or new score is asserted.
