# Automated Fiverr Delivery Pipeline V1

## Goal
Turn a manually downloaded customer PBIP/PBIR/TMDL project into a repeatable Power BI assessment delivery with minimal expert time.

## Operator workflow
1. Download the customer project from Fiverr and store it locally outside the repository.
2. Create an order JSON from `ops/order_intake.example.json`.
3. Run:
   `python engine/run_delivery.py orders/ORDER-001.json --out deliveries/ORDER-001`
4. If `review_required.json` exists, review only those candidate findings. Add each decision to `confirmed_findings` in the order JSON as `confirmed` or `rejected`.
5. Run again with:
   `python engine/run_delivery.py orders/ORDER-001.json --out deliveries/ORDER-001 --require-final`
6. For an Audit Center order, explicitly finalize, download only the approved package files and manually review the internal delivery message. For standalone CLI use, its final mode does not grant Audit Center approval. The Fiverr Gig remains paused; no publication is authorized by this sprint.
7. Review `optimization_offer.md`, adjust scope/price if needed, and send a Fiverr custom offer only when the customer wants implementation.

## Outputs
- `processed_assessment.json` – complete machine-readable result
- `review_required.json` – internal-only expert review queue
- `Power_BI_Health_Assessment_<ORDER>.pdf` – final customer report
- `DRAFT_Power_BI_Health_Assessment_<ORDER>.pdf` – draft when expert review remains
- `fiverr_delivery_message.txt` – ready-to-paste delivery message
- `optimization_offer.md` – internal custom-offer draft
- `delivery_manifest.json` – score, readiness and offer range

## Generation, publication and recovery
The Audit Center builds each assessment in a new `delivery/generations/<id>` directory, validates the complete generation and atomically publishes a pointer to it. Internal files and customer reports are separated inside the generation. Repeated generation invalidates approval; explicit finalization is required again. A failed or interrupted generation blocks exports until a successful retry. Existing legacy orders remain readable, but need fresh generation and finalization before export. Only application-marked, link-free obsolete generations are cleaned automatically; unrelated files and customer sources are preserved.

For standalone CLI use, each invocation stages a fresh output directory and publishes only after successful validation. Existing nonempty directories without the pipeline ownership marker are not replaced: use a new output directory. If interrupted during replacement, inspect any `.audit-backup-*` and `.audit-stage-*` directories beside the output; after confirming no process is active, restore a verified backup if necessary and remove only confirmed pipeline files. The standalone CLI does not grant Audit Center delivery approval.

Per-order operations use a shared lock. After confirming no process is active, remove a stale empty `local_runtime/orders/.order-locks/<ORDER-ID>` directory and retry. Never break an active lock. On Windows, filesystem rename semantics and permissions can prevent publication; the previous generation remains unapproved and a retry is required. Synthetic Standard Windows acceptance was supplied for the Audit Center; Basic and Premium manual Windows acceptance remain outstanding. See `docs/sprints/FIV-GL-01B.md`.

## Package behavior
### Basic – Power BI Quick Audit – $80
Focused diagnostic. Up to five prioritized confirmed findings. Short report. No implementation included.

### Standard – Power BI Health Audit – $150
Full Health Score, category overview, up to twelve prioritized confirmed findings, priority matrix/roadmap and 30-minute consultation.

### Premium – Complete Power BI Assessment – $250
Deep assessment with up to twenty prioritized confirmed findings, category overview, optimization blueprint, roadmap and 60-minute consultation.

## Safety / quality guardrail
Only findings from rules marked `automatic` may be auto-confirmed. Hybrid/manual candidates never affect the customer score unless Daniel explicitly confirms them. This rule must not be weakened to save delivery time.

## PBIX handling
Analyzer V1 works on PBIP/PBIR/TMDL static project files. For a PBIX order, create a local PBIP working copy in Power BI Desktop before running the pipeline. Do not upload customer files to GitHub.

## Commercial boundary
The assessment sells diagnosis, prioritization and next steps. Implementation is a separate custom Fiverr offer. The generated optimization offer is a draft and must be scope-checked before sending.

## Data handling
Customer files, extracted model metadata, order JSON files and generated reports are local delivery artifacts and must not be committed to this repository. Delete local customer data according to the agreed retention policy after delivery/revision windows are closed.

## FIV-GL-01B acceptance and limitations

The supplied synthetic Standard Windows acceptance verified a 78/100 report and a ZIP containing only the approved PDF. Basic and Premium manual Windows acceptance and real-customer acceptance remain open. The optimized 98/100 reference was not independently reproduced in this sprint. Current report quality is insufficient for commercial launch. Static analysis is not runtime performance measurement or complete business review; the Fiverr delivery message omits the P3 count and optimization estimates require manual validation. The reported recovered graphics and five-page Basic design are for FIV-GL-01D review; the next sprint is FIV-GL-01C.
