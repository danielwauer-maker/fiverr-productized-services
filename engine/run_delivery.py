#!/usr/bin/env python3
"""One-command local delivery pipeline for Fiverr Power BI assessment orders.

Usage:
  python engine/run_delivery.py orders/ORDER-001.json --out deliveries/ORDER-001

Outputs:
- processed_assessment.json
- review_required.json (only when expert review remains)
- package-specific PDF report (DRAFT_ prefix until review is cleared)
- five PNG Basic report pages for Basic orders
- Fiverr delivery message
- optimization offer draft
- delivery manifest
"""
from pathlib import Path
import os
import hashlib
import shutil
import tempfile
import uuid
import argparse, json, sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from process_order import process
from report_generator import generate_deliverables
from basic_image_report_v2 import generate_basic_report_images
from order_lock import order_lock, holds_order_lock


def run(order_path: Path, out_dir: Path, require_final: bool = False):
    order_path = order_path.resolve()
    out_dir = Path(os.path.abspath(out_dir))
    base = order_path.parent
    managed = base / "delivery" / "generations"
    if managed in out_dir.parents and not holds_order_lock(base):
        raise ValueError("Managed generations can only be written by the Audit Center")
    if managed in out_dir.parents:
        return _run(order_path, out_dir, require_final)
    is_order_delivery = (out_dir == base / "delivery" or out_dir == base / "delivery" / "internal")
    if is_order_delivery:
        with order_lock(base):
            (base / "delivery_approval.json").unlink(missing_ok=True)
            (base / f"{base.name}.zip").unlink(missing_ok=True)
            return _standalone_run(order_path, out_dir, require_final)
    with order_lock(base):
        return _standalone_run(order_path, out_dir, require_final)


def _standalone_run(order_path: Path, out_dir: Path, require_final: bool):
    """Publish standalone CLI output from a fresh directory, preserving old output on failure."""
    order = json.loads(order_path.read_text(encoding="utf-8"))
    source = Path(order["project_path"]).expanduser().resolve()
    source = source.parent if source.is_file() else source
    def fingerprint():
        evidence = {}
        for item in sorted(source.rglob('*')):
            if item.is_symlink() or getattr(item.lstat(), 'st_file_attributes', 0) & 0x400:
                raise ValueError('Project contains a link or reparse point')
            if item.is_file() and item.suffix.lower() in {'.pbip', '.pbir', '.tmdl', '.json'}:
                evidence[str(item.relative_to(source))] = hashlib.sha256(item.read_bytes()).hexdigest()
        preview = order.get('dashboard_preview_path')
        if preview:
            evidence['dashboard_preview'] = hashlib.sha256(Path(preview).read_bytes()).hexdigest()
        return hashlib.sha256(json.dumps({'order': json.loads(order_path.read_text(encoding='utf-8')), 'evidence': evidence}, sort_keys=True).encode()).hexdigest()
    before = fingerprint()
    output = out_dir.resolve()
    if source == output or source in output.parents or output in source.parents:
        raise ValueError("The customer project and output directories must not overlap")
    for path in (out_dir, *out_dir.parents):
        if path.is_symlink() or (path.exists() and getattr(path.lstat(), "st_file_attributes", 0) & 0x400):
            raise ValueError("Output path contains a link or reparse point")
    marker = ".audit-pipeline-owned"
    if out_dir.exists() and (not out_dir.is_dir() or (any(out_dir.iterdir()) and not (out_dir / marker).is_file())):
        raise ValueError("Existing output is not managed by the pipeline; choose a new output directory")
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".audit-stage-", dir=out_dir.parent))
    backup = out_dir.parent / (".audit-backup-" + uuid.uuid4().hex)
    moved = False
    try:
        manifest = _run(order_path, stage, require_final)
        if before != fingerprint() or json.loads((stage / 'processed_assessment.json').read_text(encoding='utf-8')) != process(order):
            raise ValueError('Assessment inputs changed during generation; retry')
        for name in ('delivery_manifest.json', 'fiverr_delivery_message.txt', 'optimization_offer.md'):
            if not (stage / name).is_file() or not (stage / name).stat().st_size:
                raise ValueError('Required generated file is missing: ' + name)
        report = stage / manifest['customer_report']
        pdf = report.read_bytes()
        if not pdf.startswith(b'%PDF-') or b'%%EOF' not in pdf[-1024:]:
            raise ValueError("Generated PDF is invalid")
        if order['package'] == 'basic':
            from PIL import Image
            names = manifest.get('basic_report_images', [])
            if names != ['01_basic_cover.png', '02_basic_executive_summary.png', '03_basic_detailed_findings.png', '04_basic_dashboard_model_assessment.png', '05_basic_prioritized_action_plan.png']:
                raise ValueError("Generated Basic pages are incomplete")
            for name in names:
                if Path(name).name != name:
                    raise ValueError("Invalid image path")
                with Image.open(stage / name) as image:
                    if image.format != 'PNG':
                        raise ValueError("Invalid Basic PNG")
                    image.verify()
        (stage / marker).write_text('1\n', encoding='utf-8')
        if before != fingerprint():
            raise ValueError('Assessment inputs changed during generation; retry')
        if out_dir.exists():
            if any(p.is_symlink() or getattr(p.lstat(), 'st_file_attributes', 0) & 0x400 for p in out_dir.rglob('*')):
                raise ValueError("Existing output contains links or reparse points")
            os.replace(out_dir, backup)
            moved = True
        try:
            os.replace(stage, out_dir)
        except BaseException:
            if moved:
                os.replace(backup, out_dir)
                moved = False
            raise
        if moved:
            shutil.rmtree(backup)
        return manifest
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def _run(order_path: Path, out_dir: Path, require_final: bool = False):
    order = json.loads(order_path.read_text(encoding="utf-8"))
    source = Path(order["project_path"]).expanduser().resolve()
    source_root = source.parent if source.is_file() else source
    for path in (out_dir, *out_dir.parents):
        if path.exists():
            info = path.lstat()
            if path.is_symlink() or getattr(info, "st_file_attributes", 0) & 0x400:
                raise ValueError("Output path contains a link or reparse point")
    output = out_dir.resolve()
    if source_root == output or source_root in output.parents or output in source_root.parents:
        raise ValueError("The customer project and output directories must not overlap")
    result = process(order)
    out_dir.mkdir(parents=True, exist_ok=True)

    processed = out_dir / "processed_assessment.json"
    processed.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    review_items = result.get("review", {}).get("review_required", [])
    review_path = out_dir / "review_required.json"
    if review_items:
        review_payload = {
            "order_id": result["order_id"],
            "instructions": "Review each item. Add a matching entry to confirmed_findings in the order JSON with status confirmed or rejected, then rerun the pipeline.",
            "items": review_items,
        }
        review_path.write_text(json.dumps(review_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    elif review_path.exists():
        review_path.unlink()

    manifest = generate_deliverables(result, out_dir)

    # Keep PNG pages directly in the delivery directory so the local Audit Center
    # exposes them automatically in its existing Delivery files section.
    image_pages = generate_basic_report_images(result, out_dir)
    if image_pages:
        manifest["basic_report_images"] = [p.name for p in image_pages]
        (out_dir / "delivery_manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    if require_final and not manifest["final_ready"]:
        raise SystemExit(f"Final delivery blocked: {manifest['review_required']} finding(s) still require expert review. See {review_path}")

    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    return manifest


def main():
    ap = argparse.ArgumentParser(description="Run complete Fiverr Power BI assessment delivery pipeline")
    ap.add_argument("order_json", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--require-final", action="store_true", help="Fail instead of producing a draft when review items remain")
    args = ap.parse_args()
    run(args.order_json, args.out, args.require_final)


if __name__ == "__main__":
    main()
