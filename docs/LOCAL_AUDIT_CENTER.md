# Power BI Audit Center — Local Operator App

## Goal
Provide a simple local UI for Fiverr Power BI Health Assessment delivery. Customer files stay on the operator's computer. The app wraps the existing analyzer, expert-review guardrails and package-specific report generator.

## Windows start
Double-click `start_audit_center.bat`.

On first use the launcher creates `.venv`, installs `requirements.txt`, starts the app and opens:

`http://127.0.0.1:8000`

The server binds only to localhost (`127.0.0.1`). It is not exposed to the network.

## Customer project input
Preferred: save/export the customer PBIX as PBIP in Power BI Desktop, ZIP the complete PBIP project folder, then upload the ZIP in the app.

Alternative: enter a local path to a `.pbip` file or PBIP/PBIR/TMDL project folder.

PBIX is intentionally not parsed directly in V1. Convert it locally to PBIP first.

## Operator workflow
1. Create a new assessment and enter Fiverr Order ID, package, customer/project information, business goal, primary concern and known problems.
2. Upload one PBIP ZIP or provide one local PBIP project path.
3. Click **Analyze project**.
4. Review the Health Score, project metrics and confirmed automatic findings.
5. For each item under **Expert review**, choose Confirm or Reject. Adjust severity, business impact and effort only when customer context justifies it.
6. Click **Save decisions & rerun audit**.
7. When no review items remain, click **Generate final delivery**.
8. Download the approved customer PDF or ZIP and copy the approved Fiverr delivery message from the internal operator section.
9. Review `optimization_offer.md` before sending any custom Fiverr implementation offer.
10. When retention ends, preserve or move customer source files outside the order directory before deleting the local order.

## Local storage
Runtime data is stored under:

`local_runtime/orders/<ORDER-ID>/`

This directory is ignored by Git and must never be committed. It can contain customer project files and generated delivery artifacts.

## Customer exports and operator information
Only an explicitly approved current assessment can be downloaded. Basic exports contain the final PDF and five Basic PNG pages; Standard and Premium exports contain the final PDF. The Fiverr delivery message and optimization offer are shown separately as internal operator information and are not customer ZIP contents. Orders approved by an earlier application version need fresh generation and explicit finalization. Each run builds a fresh directory under `delivery/generations/<generation-id>/`, validates its metadata and reports, and atomically switches `delivery/current_generation.json`. Its `internal` and `customer` subdirectories contain only that generation. A completed review does not itself approve a delivery.

If generation or publication fails, the previous generation remains available for operator inspection but is not approved for export. The page shows an error; check the inputs and retry the assessment or finalization. An interrupted or failed run leaves `delivery/generation_pending.json`, which blocks approval until a successful rerun. Do not copy old reports into a new generation. The app removes obsolete marked, link-free generations after successful publication; unknown or unsafe directories and legacy files are left untouched. If abandoned directories remain, first ensure no operation is active, then inspect them and remove only confirmed application-generated data. Customer source projects are never used as cleanup targets. An existing order ID is not overwritten by a new analysis.

Review, finalization and export operations for the same order are mutually exclusive. If the application or a pipeline process is interrupted, an empty lock directory may remain under `local_runtime/orders/.order-locks/<ORDER-ID>`. After verifying that no operation for that order is running, the operator can remove that empty directory and retry. Never remove a lock while an operation is active.

## Reading the workflow status
The workflow shows project analysis, expert review, delivery approval and customer export as separate steps. While expert review remains, the page says **Assessment in progress** and hides the provisional score and band. Once all review items are resolved and the current generation, inputs and required reports validate, the operator can see the validated score; approval is still pending until **Generate final delivery** succeeds. Customer downloads and the copyable Fiverr message appear only for a currently approved delivery.

Review counts distinguish automatic confirmations from expert confirmations, rejections and unresolved review items. Automatic findings do not count as manually reviewed items; no completion percentage is inferred. Findings are sorted by priority P1, P2, P3, then other priorities, with case-insensitive title and rule ID as tie-breakers. The original findings and scoring remain unchanged.

If the page reports a failed or interrupted generation, missing or invalid artifacts, changed inputs or a legacy generation, check the project and order details and use **Regenerate assessment**. Earlier generations without a saved input fingerprint also require regeneration. Resolve any review items, then explicitly finalize again. A concurrent-operation notice means another operation holds the order lock; wait and retry. The optimization offer is an internal estimate requiring manual scope and price review. The supplied Windows Standard operator acceptance passed; Basic and Premium manual Windows acceptance remain outstanding. See `docs/sprints/FIV-GL-01B.md` for evidence and the two local symlink test skips.

## Safety guardrails
- ZIP extraction blocks path traversal.
- Only one PBIP project per uploaded ZIP is accepted.
- Automatic rules can be auto-confirmed according to the assessment engine policy.
- Hybrid/manual candidate findings remain in the operator review queue.
- Final delivery mode remains blocked while unresolved review findings exist.
- Customer data is never uploaded by the app; there are no cloud/API calls in the UI workflow.

## Package behavior
- Basic: Power BI Quick Audit — $80
- Standard: Power BI Health Audit — $150
- Premium: Complete Power BI Assessment — $250

Implementation is not included in the audit. The generated optimization offer is an internal draft and requires scope/price review before it is sent to the customer.

## Acceptance and commercial boundary

The supplied synthetic Standard Windows acceptance verified the 78/100 reference, approval gating, a one-PDF ZIP, invalidation and recovery; see `docs/sprints/FIV-GL-01B.md`. Basic and Premium manual Windows acceptance and real customer acceptance remain open. The Gig is paused and current customer report quality is insufficient for commercial launch. Static analysis cannot establish runtime performance or complete business review. The delivery message omits the P3 count; review it manually. Optimization estimates require manual validation.

## Internal structured evidence

The operator can inspect V2 evidence and its limitations for review and confirmed findings. Direct metadata and static heuristics do not prove runtime performance or business requirements. Confirmation applies at rule level and does not establish that every listed object was inspected. V2 minimization cannot guarantee removal of all secrets; legacy internal evidence may contain raw expressions. Never treat these internal records as automatically customer-safe. See `docs/EVIDENCE_SCHEMA_V2.md`. C.1 manual Windows acceptance is outstanding.

## Internal assessment coverage

The operator view separates strict and partial coverage from Health Score, expert review completion and detector capability. The rule table explains missing evidence and limitations. A missing finding does not prove complete assessment. Coverage stays internal; existing customer reports do not yet communicate complete coverage. In this conservative version no rule is marked fully assessed because full source, expert, business and runtime attestation is not available. Stale or invalid generations do not show current coverage. See `docs/ASSESSMENT_COVERAGE_V2.md`. C.3 manual Windows acceptance remains outstanding.

## Internal optimization scenarios

After current expert review is complete, the operator can inspect conditional score scenarios and use a transient custom selection. The server re-runs the V1 evaluator; the preview does not modify the assessment or approve delivery. These are arithmetic assumptions, not implemented changes or validated results. Coverage remains separate; even a hypothetical 100/100 does not establish full coverage. See `docs/OPTIMIZATION_POTENTIAL_V2.md`. C.4 manual Windows acceptance has not occurred.
