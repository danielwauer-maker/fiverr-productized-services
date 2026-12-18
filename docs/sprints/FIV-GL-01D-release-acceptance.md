# FIV-GL-01D / 01E release acceptance

Status: NOT RELEASED. Gig remains paused. Draft PR #6.
No unchecked gate is considered passed.

## Design freeze — 2026-12-18
Operator explicitly chose to finish the initial release with the current Unified Report Design (renderer baseline 68bc11faada68395812bb6a353bd58ece626442a). Exact V2 visual parity and the aspirational 9.8/10 design target are deferred to a post-launch update. This is not a waiver of readability, factual accuracy, localization, delivery security or Windows acceptance. No further cosmetic changes before launch unless needed to fix a release-blocking defect.

## Automated gates
- [ ] QA succeeds on exact release candidate SHA.
- [ ] Synthetic sample artifact contains six readable PDFs and ten PNGs.
- [ ] Inspect all pages in both languages against the frozen Unified Report Design; no clipping, misleading claims, or untranslated customer-facing boilerplate.
- [ ] Verify language propagation and rejection of unsupported codes.
- [ ] Verify language changes invalidate existing approval; no stale exports.
- [ ] Confirm package allowlists, ZIP contents, and absence of internal notes, raw evidence and offers.
- [ ] Confirm report score and category points agree with actual assessment; no inferred runtime improvements.

## Windows operator acceptance
Use a disposable local synthetic PBIP project and distinct order IDs.
For each of Basic, Standard, Premium in EN and DE:
1. Create order and select language; confirm stored order and processed assessment agree.
2. Complete required expert decisions; verify exports blocked before approval.
3. Finalize and download ZIP. Basic: one PDF plus five PNG; Standard/Premium: one PDF only.
4. Open every output; inspect page breaks, fonts, labels, findings, and score.
5. Modify order language locally with application stopped, restart; verify old export is blocked. Regenerate and explicitly approve again.
6. Confirm no source project changes and no internal files in customer ZIP.

## Commercial release gates
- [ ] Confirm current Fiverr listing matches package scope and $80/$150/$250 prices.
- [ ] Verify sample graphics and copy do not imply validated 98/100 improvement or runtime gains.
- [ ] Review customer-facing wording, scope limitations and privacy.
- [ ] Operator explicitly accepts the frozen design for initial release; separately record Windows results and functional output acceptance.
- [ ] Merge reviewed candidate only after all technical gates pass.
- [ ] Activate gig manually after operator approval.

Record SHA, CI run, artifact ID, OS, package/language, evidence and PASS/FAIL for each gate. Synthetic rendering is not real customer acceptance. No automatic Fiverr activation.
