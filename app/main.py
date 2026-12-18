from __future__ import annotations

import json
import hashlib
import io
import os
import re
import shutil
import tempfile
import uuid
import zipfile
from functools import wraps
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import Response, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.datastructures import UploadFile

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "app"
RUNTIME_DIR = ROOT / "local_runtime" / "orders"
RUNTIME_DIR.mkdir(parents=True, exist_ok=True)

import sys
sys.path.insert(0, str(ROOT / "engine"))
from run_delivery import run as run_pipeline  # noqa: E402
from process_order import process, _build_review  # noqa: E402
from optimization_v2 import simulate  # noqa: E402
from commercial_v2 import build_work_plan  # noqa: E402
from commercial_offer_v2 import build_offer, review_offer, review_state  # noqa: E402
from evaluate import RULES as ASSESSMENT_RULES  # noqa: E402
from order_lock import order_lock  # noqa: E402
from PIL import Image  # noqa: E402

app = FastAPI(title="Power BI Audit Center", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))

PACKAGE_LABELS = {
    "basic": "Power BI Quick Audit — $80",
    "standard": "Power BI Health Audit — $150",
    "premium": "Complete Power BI Assessment — $250",
}

# These V1 catalog titles are stronger than the observations available from
# static analysis. The rule ID and underlying assessment remain unchanged.
DISPLAY_TITLES = {
    'REL-001': 'Bidirectional relationship — review intended filtering',
    'REL-002': 'Many-to-many relationship — review model semantics',
    'DAX-005': 'COUNT pattern — review counting semantics',
    'DAX-007': 'Iterator pattern — cardinality and runtime are unverified',
    'DMA-003': 'Date column indicator — business need requires review',
    'DMA-004': 'Dimension relationship — review model structure',
    'PERF-001': 'Visual count indicator — runtime is unmeasured',
    'GOV-003': 'Measure documentation — verify actual gaps',
}


def sanitize_order_id(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "-", (value or "").strip()).strip("-")
    if len(cleaned) < 3:
        raise ValueError("Order ID must contain at least 3 letters/numbers.")
    return cleaned[:80]


def safe_extract_zip(zip_path: Path, destination: Path) -> None:
    destination = destination.resolve()
    with zipfile.ZipFile(zip_path) as archive:
        for member in archive.infolist():
            target = (destination / member.filename).resolve()
            if destination != target and destination not in target.parents:
                raise ValueError("ZIP contains an unsafe path and was rejected.")
        archive.extractall(destination)


def find_pbip_project(path: Path) -> Path:
    path = path.expanduser().resolve()
    if path.is_file() and path.suffix.lower() == ".pbip":
        return path
    if not path.exists():
        raise ValueError(f"Project path does not exist: {path}")
    pbips = sorted(path.rglob("*.pbip")) if path.is_dir() else []
    if len(pbips) == 1:
        return pbips[0]
    if len(pbips) > 1:
        raise ValueError("More than one .pbip file found. Please provide a ZIP/folder with one Power BI project.")
    if path.is_dir() and (list(path.rglob("*.tmdl")) or list(path.rglob("*.pbir"))):
        return path
    raise ValueError("No PBIP/PBIR/TMDL project was found.")


def order_paths(order_id: str) -> tuple[Path, Path, Path]:
    base = RUNTIME_DIR / sanitize_order_id(order_id)
    return base, base / "order.json", base / "delivery"


def guarded(function):
    @wraps(function)
    def wrapper(order_id, *args, **kwargs):
        with order_lock(order_paths(order_id)[0]):
            return function(order_id, *args, **kwargs)
    return wrapper


def guarded_http(function):
    @wraps(function)
    def wrapper(order_id, *args, **kwargs):
        try:
            with order_lock(order_paths(order_id)[0]):
                return function(order_id, *args, **kwargs)
        except BlockingIOError:
            return Response("Another order operation is in progress", status_code=409)
    return wrapper


def guarded_async(function):
    @wraps(function)
    async def wrapper(request, order_id=None):
        if order_id is None:
            form = await request.form()
            try:
                order_id = sanitize_order_id(str(form.get("order_id", "")))
            except ValueError:
                return await function(request)
            args = (request,)
        else:
            args = (request, order_id)
        try:
            with order_lock(order_paths(order_id)[0]):
                return await function(*args)
        except BlockingIOError:
            return Response("Another order operation is in progress", status_code=409)
    return wrapper


def load_json(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def invalidate_approval(base: Path) -> None:
    (base / "delivery_approval.json").unlink(missing_ok=True)
    (base / f"{base.name}.zip").unlink(missing_ok=True)


def input_fingerprint(order: dict) -> str:
    project = Path(order["project_path"]).expanduser()
    root = project.parent if project.is_file() else project
    if not root.is_dir():
        raise ValueError("Project is unavailable")
    evidence = {}
    for path in sorted(root.rglob("*")):
        if is_link_or_reparse(path):
            raise ValueError("Project symlinks cannot be verified")
        if path.is_file() and path.suffix.lower() in {".pbip", ".pbir", ".tmdl", ".json"}:
            evidence[str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
    if order.get("dashboard_preview_path"):
        preview = Path(order["dashboard_preview_path"])
        if preview.is_symlink() or not preview.is_file():
            raise ValueError("Dashboard preview is unavailable")
        evidence["dashboard_preview"] = hashlib.sha256(preview.read_bytes()).hexdigest()
    payload = {"order": order, "evidence": evidence}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def customer_artifact_names(order: dict) -> list[str]:
    order_id = order.get("order_id", "")
    if sanitize_order_id(order_id) != order_id:
        raise ValueError("Invalid order ID")
    package = order.get("package")
    if package not in PACKAGE_LABELS:
        raise ValueError("Unknown package")
    names = [f"Power_BI_Health_Assessment_{order_id}.pdf"]
    if package == "basic":
        names += ["01_basic_cover.png", "02_basic_executive_summary.png",
                  "03_basic_detailed_findings.png", "04_basic_dashboard_model_assessment.png",
                  "05_basic_prioritized_action_plan.png"]
    return names


def internal_directory(delivery: Path) -> Path:
    """Keep old orders readable; approval always requires the new layout."""
    delivery = current_generation(delivery)
    internal = delivery / "internal"
    return internal if (internal / "processed_assessment.json").is_file() else delivery


def current_generation(delivery: Path) -> Path:
    pointer = delivery / "current_generation.json"
    if not pointer.exists():
        return delivery  # Legacy orders remain readable, but require regeneration.
    if is_link_or_reparse(pointer):
        raise ValueError("Unsafe generation pointer")
    generation = load_json(pointer, {}).get("generation")
    if not isinstance(generation, str) or not re.fullmatch(r"[0-9a-f]{32}", generation):
        raise ValueError("Invalid generation pointer")
    generations = delivery / "generations"
    path = generations / generation
    if is_link_or_reparse(delivery) or is_link_or_reparse(generations) or not path.is_dir() or is_link_or_reparse(path):
        raise ValueError("Unsafe or missing generation")
    marker = path / "generation.json"
    if not marker.is_file() or is_link_or_reparse(marker) or load_json(marker, {}) != {"generation": generation}:
        raise ValueError("Invalid generation marker")
    return path


def is_link_or_reparse(path: Path) -> bool:
    info = path.lstat()
    return path.is_symlink() or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def tree_has_links(root: Path) -> bool:
    def fail(error):
        raise error
    for parent, directories, files in os.walk(root, followlinks=False, onerror=fail):
        for name in directories + files:
            if is_link_or_reparse(Path(parent) / name):
                return True
    return False


def remove_owned_generation(path: Path) -> None:
    """Delete only a marked, link-free directory created by this application."""
    if not path.exists() or is_link_or_reparse(path) or not path.is_dir():
        return
    if not re.fullmatch(r"[0-9a-f]{32}", path.name):
        return
    marker = path / "generation.json"
    if not marker.is_file() or is_link_or_reparse(marker) or load_json(marker, {}) != {"generation": path.name}:
        return
    if tree_has_links(path):
        return
    shutil.rmtree(path)


def run(order_path: Path, delivery: Path, require_final: bool = False):
    """Build a complete fresh generation before atomically switching the pointer."""
    with order_lock(order_path.parent):
        invalidate_approval(order_path.parent)
        order = load_json(order_path)
        project_path = Path(order["project_path"]).expanduser()
        if project_path.exists() and is_link_or_reparse(project_path):
            raise ValueError("Customer project path is a link or reparse point")
        project = project_path.resolve()
        project_root = project.parent if project.is_file() else project
        output_root = delivery.resolve()
        if project_root == output_root or project_root in output_root.parents or output_root in project_root.parents:
            raise ValueError("The customer project and delivery directories must not overlap")
        if delivery.exists() and is_link_or_reparse(delivery):
            raise ValueError("Unsafe delivery directory")
        delivery.mkdir(parents=True, exist_ok=True)
        generations = delivery / "generations"
        if generations.exists() and is_link_or_reparse(generations):
            raise ValueError("Unsafe generations directory")
        generations.mkdir(exist_ok=True)
        pending = delivery / "generation_pending.json"
        if pending.is_symlink() or (pending.exists() and is_link_or_reparse(pending)):
            raise ValueError("Unsafe generation state")
        fd, pending_temp = tempfile.mkstemp(prefix=".pending-", dir=delivery)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as output:
                output.write('{"state":"generation_incomplete"}\n')
            os.replace(pending_temp, pending)
        finally:
            if os.path.exists(pending_temp):
                os.unlink(pending_temp)
        generation = uuid.uuid4().hex
        stage = generations / generation
        stage.mkdir()
        (stage / "generation.json").write_text(json.dumps({"generation": generation}), encoding="utf-8")
        internal = stage / "internal"
        customer = stage / "customer"
        internal.mkdir()
        customer.mkdir()
        try:
            before = input_fingerprint(order)
            method_before = report_method_fingerprint()
            manifest = run_pipeline(order_path, internal, require_final=require_final)
            if method_before != report_method_fingerprint():
                raise ValueError('Report methodology changed during generation; retry')
            if before != input_fingerprint(load_json(order_path)):
                raise ValueError("Assessment inputs changed during generation; retry the operation")
            result = load_json(internal / "processed_assessment.json")
            review = result.get("review", {})
            if result != process(order) or manifest != load_json(internal / "delivery_manifest.json"):
                raise ValueError("Generated assessment or manifest is inconsistent")
            if manifest.get("order_id") != order["order_id"] or manifest.get("package") != order["package"] or manifest.get("review_required") != review.get("review_required_count") or manifest.get("final_ready") != (review.get("review_required_count") == 0):
                raise ValueError("Generated manifest does not match the assessment")
            if bool(review.get("review_required")) != (internal / "review_required.json").is_file():
                raise ValueError("Generated review queue is incomplete")
            if review.get("review_required") and load_json(internal / "review_required.json", {}).get("items") != review["review_required"]:
                raise ValueError("Generated review queue does not match the assessment")
            for name in ("fiverr_delivery_message.txt", "optimization_offer.md"):
                path = internal / name
                if not path.is_file() or path.is_symlink() or not path.stat().st_size:
                    raise ValueError("Required operator file is missing: " + name)
            names = customer_artifact_names(order)
            report_name = names[0] if manifest["final_ready"] else "DRAFT_" + names[0]
            if manifest.get("customer_report") != report_name:
                raise ValueError("Generated report name is inconsistent")
            report = internal / report_name
            data = report.read_bytes()
            if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-1024:]:
                raise ValueError("Generated PDF is invalid")
            if order["package"] == "basic":
                if manifest.get("basic_report_images") != names[1:]:
                    raise ValueError("Generated Basic pages are incomplete")
                for name in names[1:]:
                    with Image.open(internal / name) as image:
                        if image.format != "PNG":
                            raise ValueError("Invalid Basic PNG")
                        image.verify()
            if manifest["final_ready"]:
                for name in names:
                    os.replace(internal / name, customer / name)
                read_customer_artifacts(order, stage)
            if before != input_fingerprint(load_json(order_path)):
                raise ValueError("Assessment inputs changed during generation; retry the operation")
            (internal / "assessment_input.json").write_text(json.dumps({"fingerprint": before}), encoding="utf-8")
            (internal / 'report_method.json').write_text(json.dumps({'fingerprint': method_before}), encoding='utf-8')
            pointer = delivery / "current_generation.json"
            fd, temporary = tempfile.mkstemp(prefix=".current-", dir=delivery)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as output:
                    json.dump({"generation": generation}, output)
                os.replace(temporary, pointer)
                pending.unlink()
            finally:
                if os.path.exists(temporary):
                    os.unlink(temporary)
        except BaseException:
            try:
                published = load_json(delivery / "current_generation.json", {}).get("generation") == generation
            except Exception:
                published = True  # Preserve uncertain state for manual recovery.
            if not published:
                remove_owned_generation(stage)
            raise
        for old in generations.iterdir():
            if old != stage:
                remove_owned_generation(old)
        return manifest


def read_customer_artifacts(order: dict, delivery: Path) -> dict[str, bytes]:
    if not delivery.is_dir() or is_link_or_reparse(delivery) or ((delivery / "customer").exists() and is_link_or_reparse(delivery / "customer")):
        raise ValueError("Unsafe delivery directory")
    delivery = delivery / "customer"
    if not delivery.is_dir():
        raise ValueError("Customer delivery directory is missing")
    artifacts = {}
    for name in customer_artifact_names(order):
        path = delivery / name
        if not path.is_file() or is_link_or_reparse(path) or path.resolve().parent != delivery.resolve():
            raise ValueError("Required deliverable is missing or unsafe")
        # Reject a symlink introduced between the path check and open where supported.
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
        with os.fdopen(os.open(path, flags), "rb") as source:
            data = source.read()
        if not data:
            raise ValueError("Empty deliverable")
        if name.endswith(".pdf") and (not data.startswith(b"%PDF-") or b"%%EOF" not in data[-1024:]):
            raise ValueError("Invalid PDF report")
        if name.endswith(".png"):
            with Image.open(io.BytesIO(data)) as image:
                if image.format != "PNG":
                    raise ValueError("Invalid PNG report")
                image.verify()
        artifacts[name] = data
    return artifacts


def report_method_fingerprint() -> str:
    """Bind a generation to its customer-facing rendering and wording code."""
    root = Path(__file__).resolve().parents[1] / 'engine'
    names = ('report_generator.py', 'customer_findings_v2.py', 'basic_image_report.py',
             'basic_image_report_v2.py', 'basic_customer_report_v3.py', 'package_profiles.json', 'assessment-engine-v1.json')
    hashes = {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in names}
    hashes['requirements.txt'] = hashlib.sha256((root.parent / 'requirements.txt').read_bytes()).hexdigest()
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode('utf-8')).hexdigest()


def approval_fingerprint(order_path: Path, delivery: Path, artifacts: dict[str, bytes] | None = None) -> str:
    """Re-evaluate current evidence and bind approval to outputs and their bytes.

    An absent, inconsistent or unreadable input makes approval unverifiable.
    """
    order = load_json(order_path)
    root = delivery
    if (root / "generation_pending.json").exists():
        raise ValueError("A generation failed or was interrupted; rerun the assessment")
    delivery = current_generation(root)
    if delivery == root:
        raise ValueError("Legacy delivery must be regenerated")
    generation = load_json(delivery / "generation.json")
    internal = delivery / "internal"
    if internal.is_symlink() or not internal.is_dir():
        raise ValueError("Internal delivery directory is missing or unsafe")
    method_file = internal / 'report_method.json'
    if method_file.is_symlink() or load_json(method_file, {}) != {'fingerprint': report_method_fingerprint()}:
        raise ValueError('Report methodology changed or is unavailable; regenerate delivery')
    result = load_json(internal / "processed_assessment.json")
    manifest = load_json(internal / "delivery_manifest.json")
    if not isinstance(order, dict) or not isinstance(result, dict) or not isinstance(manifest, dict):
        raise ValueError("Missing assessment or delivery metadata")
    before = input_fingerprint(order)
    current = process(order)
    if before != input_fingerprint(load_json(order_path)):
        raise ValueError("Assessment inputs changed during validation")
    review = current.get("review", {})
    if current != result or review.get("review_required_count") != 0 or review.get("review_required"):
        raise ValueError("Assessment is incomplete or has changed")
    if (manifest.get("order_id") != order.get("order_id") or
            manifest.get("package") != order.get("package") or
            manifest.get("review_required") != 0 or manifest.get("final_ready") is not True):
        raise ValueError("Delivery manifest is inconsistent")
    names = customer_artifact_names(order)
    report = names[0]
    if manifest.get("customer_report") != report:
        raise ValueError("Invalid report name")
    if order.get("package") == "basic":
        if manifest.get("basic_report_images") != names[1:]:
            raise ValueError("Basic report pages are incomplete")
    artifacts = read_customer_artifacts(order, delivery) if artifacts is None else artifacts
    if list(artifacts) != names:
        raise ValueError("Customer artifact set does not match package")
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in artifacts.items()}
    message = internal / "fiverr_delivery_message.txt"
    if message.is_symlink() or not message.is_file() or not message.stat().st_size:
        raise ValueError("Operator delivery message is missing or unsafe")
    payload = {"generation": generation, "input_fingerprint": before, "assessment": current, "manifest": manifest,
               "deliverables": hashes, "operator_message": hashlib.sha256(message.read_bytes()).hexdigest()}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def delivery_state(order_path: Path, delivery: Path) -> str:
    try:
        result = load_json(internal_directory(delivery) / "processed_assessment.json", {})
        review = result.get("review", {})
        if review.get("review_required_count") != 0 or review.get("review_required"):
            invalidate_approval(order_path.parent)
            return "review_required"
        fingerprint = approval_fingerprint(order_path, delivery)
        approval = load_json(order_path.parent / "delivery_approval.json", {})
        if approval == {"version": 3, "fingerprint": fingerprint}:
            return "delivery_approved"
    except (Exception, SystemExit):
        pass  # Legacy, corrupt and changed orders fail closed.
    invalidate_approval(order_path.parent)
    return "review_complete_not_approved"


@guarded
def build_delivery_zip(order_id: str) -> Path:
    """Atomically publish a ZIP built exclusively from a verified snapshot."""
    clean_id = sanitize_order_id(order_id)
    if clean_id != order_id:
        raise ValueError("Invalid order ID")
    base, _, _ = order_paths(clean_id)
    data = customer_zip_bytes(order_id)
    zip_path = base / f"{clean_id}.zip"
    fd, temporary = tempfile.mkstemp(prefix=".customer-zip-", dir=base)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(data)
        # Verify again before publication; an intervening invalidation fails closed.
        if approved_snapshot(order_id) != read_zip_artifacts(data):
            raise ValueError("Delivery changed during ZIP generation")
        os.replace(temporary, zip_path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return zip_path


@guarded
def approved_snapshot(order_id: str) -> dict[str, bytes]:
    if sanitize_order_id(order_id) != order_id:
        raise ValueError("Invalid order ID")
    base, order_path, delivery = order_paths(order_id)
    approval_path = base / "delivery_approval.json"
    if delivery_state(order_path, delivery) != "delivery_approved":
        raise ValueError("Delivery is not approved")
    approval = load_json(approval_path, {})
    order = load_json(order_path)
    if not isinstance(order, dict) or order.get("order_id") != order_id:
        raise ValueError("Invalid order")
    artifacts = read_customer_artifacts(order, current_generation(delivery))
    fingerprint = approval_fingerprint(order_path, delivery, artifacts)
    if approval != {"version": 3, "fingerprint": fingerprint} or load_json(approval_path, {}) != approval:
        raise ValueError("Delivery is not approved")
    # Check that the files still match the exact bytes that will be sent.
    if read_customer_artifacts(load_json(order_path), current_generation(delivery)) != artifacts:
        raise ValueError("Delivery changed during export")
    if approval_fingerprint(order_path, delivery, artifacts) != fingerprint or load_json(approval_path, {}) != approval:
        raise ValueError("Approval changed during export")
    return artifacts


@guarded
def customer_zip_bytes(order_id: str) -> bytes:
    artifacts = approved_snapshot(order_id)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in artifacts.items():
            archive.writestr(name, data)
    if approved_snapshot(order_id) != artifacts:
        raise ValueError("Delivery changed during export")
    return output.getvalue()


def read_zip_artifacts(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def assessment_view_state(order_path: Path, delivery: Path):
    """Only expose an assessment after checking its inputs and generation."""
    if (delivery / "generation_pending.json").exists():
        return "generation_failed", {}, [], {}
    try:
        generation = current_generation(delivery)
        if generation == delivery:
            return "regeneration_required", {}, [], {}
        internal = generation / "internal"
        order = load_json(order_path)
        result = load_json(internal / "processed_assessment.json")
        manifest = load_json(internal / "delivery_manifest.json")
        original = load_json(internal / "assessment_input.json", {})
        before = input_fingerprint(order)
        if original != {"fingerprint": before} or process(order) != result or input_fingerprint(load_json(order_path)) != before:
            raise ValueError("Stale assessment")
        confirmed, unresolved, rejected = _build_review(result["analysis"], order)
        review = result["review"]
        if (review["review_required"] != unresolved or review["review_required_count"] != len(unresolved)
                or review["confirmed_count"] != len(confirmed) or review["rejected_count"] != len(rejected)
                or review["rejected"] != rejected or manifest["order_id"] != order["order_id"]
                or manifest["package"] != order["package"] or manifest["review_required"] != len(unresolved)
                or manifest["final_ready"] != (not unresolved)):
            raise ValueError("Inconsistent review")
        for name in ("fiverr_delivery_message.txt", "optimization_offer.md"):
            path = internal / name
            if not path.is_file() or is_link_or_reparse(path) or not path.stat().st_size:
                raise ValueError("Missing operator artifact")
        if unresolved:
            review_payload = load_json(internal / "review_required.json", {})
            if review_payload.get("items") != unresolved:
                raise ValueError("Missing review queue")
            draft = internal / ("DRAFT_" + customer_artifact_names(order)[0])
            data = draft.read_bytes()
            if manifest.get("customer_report") != draft.name or is_link_or_reparse(draft) or not data.startswith(b"%PDF-") or b"%%EOF" not in data[-1024:]:
                raise ValueError("Missing draft report")
            if order["package"] == "basic":
                images = customer_artifact_names(order)[1:]
                if manifest.get("basic_report_images") != images:
                    raise ValueError("Missing report pages")
                for name in images:
                    path = internal / name
                    if not path.is_file() or is_link_or_reparse(path):
                        raise ValueError("Missing report page")
                    with Image.open(path) as image:
                        if image.format != "PNG":
                            raise ValueError("Invalid report page")
                        image.verify()
            state = "review_required"
        else:
            approval_fingerprint(order_path, delivery)
            state = "review_complete"
        automatic = sum(item.get("confirmation_source") == "automatic_rule" for item in confirmed)
        counts = {"automatic": automatic, "expert": len(confirmed) - automatic,
                  "rejected": len(rejected), "unresolved": len(unresolved)}
        return state, result, unresolved, counts
    except (Exception, SystemExit):
        return "regeneration_required", {}, [], {}


def finding_sort_key(finding):
    """Priority number, then case-folded title and stable rule ID."""
    match = re.fullmatch(r"P(\d+)", str(finding.get("priority", "")), re.I)
    number = int(match.group(1)) if match else 999
    return (0 if number in (1, 2, 3) else 1, number, str(finding.get("title", "")).casefold(), str(finding.get("rule_id", "")))


def commercial_context(base, order, result):
    path = base / "commercial_plan_v2.json"
    try:
        try:
            unsafe = is_link_or_reparse(path)
        except FileNotFoundError:
            return {}
        if unsafe:
            return {"commercial_status": "stale"}
        if not path.is_file() or path.stat().st_size > 2000000:
            raise ValueError("Invalid commercial state")
        saved = load_json(path)
        if saved["input_fingerprint"] != input_fingerprint(order):
            raise ValueError("Stale source")
        draft = build_offer(result["assessment"], **saved["inputs"])
        if draft["order_id"] != order["order_id"]:
            raise ValueError("Wrong order")
        return {"commercial_draft": draft, "commercial_status": review_state(draft, saved.get("review")),
                "commercial_inputs": saved["inputs"]}
    except (OSError, ValueError, KeyError, TypeError):
        return {"commercial_status": "stale"}


def save_commercial_state(base, payload):
    target = base / "commercial_plan_v2.json"
    try:
        unsafe = is_link_or_reparse(target)
    except FileNotFoundError:
        unsafe = False
    if unsafe:
        raise ValueError("Unsafe commercial state")
    fd, name = tempfile.mkstemp(prefix=".commercial-", dir=base)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, target)
    finally:
        Path(name).unlink(missing_ok=True)


@guarded
def order_view_context(order_id: str, message: str | None = None) -> dict:
    base, order_path, delivery = order_paths(order_id)
    order = load_json(order_path, {})
    assessment_state, result, review_items, counts = assessment_view_state(order_path, delivery)
    if assessment_state != "review_complete":
        invalidate_approval(base)
    state = delivery_state(order_path, delivery) if assessment_state == "review_complete" else "unapproved"
    approved = state == "delivery_approved"
    internal = internal_directory(delivery) if result else None
    offer_path = internal / "optimization_offer.md" if internal else None
    offer = offer_path.read_text(encoding="utf-8") if offer_path and offer_path.is_file() and not offer_path.is_symlink() else ""
    # Existing draft offers use catalog titles that can overstate what the
    # static detector established. Keep the saved artifact intact but show
    # appropriately qualified labels in the operator preview.
    for rule_id, label in DISPLAY_TITLES.items():
        offer = offer.replace(ASSESSMENT_RULES[rule_id]['title'], label)
    files = customer_artifact_names(order) if approved else []
    message_path = internal / "fiverr_delivery_message.txt" if internal else None
    delivery_message = message_path.read_text(encoding="utf-8") if approved and message_path and message_path.is_file() and not message_path.is_symlink() else ""
    findings = sorted(result.get("assessment", {}).get("findings", []), key=finding_sort_key)
    return {
        "order": order,
        "result": result,
        "review_items": review_items,
        "findings": findings,
        "counts": counts,
        "assessment_state": assessment_state,
        "approved": approved,
        "offer": offer,
        "files": files,
        "delivery_message": delivery_message,
        "generation_pending": (delivery / "generation_pending.json").exists(),
        "message": message if approved else None,
        "package_labels": PACKAGE_LABELS,
        "display_titles": DISPLAY_TITLES,
        "delivery_state": state,
        **(commercial_context(base, order, result) if assessment_state == "review_complete" else {}),
    }


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    recent = []
    for folder in sorted(RUNTIME_DIR.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)[:10]:
        order = load_json(folder / "order.json", {})
        if order:
            recent.append(order)
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"package_labels": PACKAGE_LABELS, "recent": recent},
    )


@app.post("/analyze")
@guarded_async
async def analyze_order(request: Request):
    form = await request.form()
    try:
        order_id = sanitize_order_id(str(form.get("order_id", "")))
        package = str(form.get("package", "standard"))
        if package not in PACKAGE_LABELS:
            raise ValueError("Unknown package.")

        base, order_path, delivery = order_paths(order_id)
        if base.exists():
            raise ValueError("An order with this ID already exists. Open it or use a new order ID; its source files were preserved.")
        base.mkdir(parents=True, exist_ok=True)
        source_dir = base / "source"
        source_dir.mkdir()

        uploaded = form.get("project_zip")
        local_path = str(form.get("local_project_path", "")).strip()
        project_path: Path
        if isinstance(uploaded, UploadFile) and uploaded.filename:
            if not uploaded.filename.lower().endswith(".zip"):
                raise ValueError("Browser upload currently accepts a ZIP containing one PBIP project.")
            zip_path = base / "customer_project.zip"
            with zip_path.open("wb") as target:
                while chunk := await uploaded.read(1024 * 1024):
                    target.write(chunk)
            safe_extract_zip(zip_path, source_dir)
            zip_path.unlink(missing_ok=True)
            project_path = find_pbip_project(source_dir)
        elif local_path:
            project_path = find_pbip_project(Path(local_path))
        else:
            raise ValueError("Upload a PBIP ZIP or provide a local PBIP project path.")

        order = {
            "order_id": order_id,
            "package": package,
            "language": str(form.get("language", "en")),
            "customer_name": str(form.get("customer_name", "Client")).strip() or "Client",
            "project_name": str(form.get("project_name", "Power BI Project")).strip() or "Power BI Project",
            "project_path": str(project_path),
            "business_goal": str(form.get("business_goal", "")).strip(),
            "primary_concern": str(form.get("primary_concern", "")).strip(),
            "known_problems": str(form.get("known_problems", "")).strip(),
            "scope_confirmed": True,
            "sensitive_data_confirmed": True,
            "auto_confirm_automatic": True,
            "confirmed_findings": [],
        }
        if len(order["business_goal"]) < 10:
            raise ValueError("Business goal is too short. Add one clear sentence about the report's purpose.")
        if len(order["primary_concern"]) < 3:
            raise ValueError("Add the customer's primary concern.")

        order_path.write_text(json.dumps(order, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        run(order_path, delivery, require_final=False)
        return RedirectResponse(f"/order/{order_id}", status_code=303)
    except Exception:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={"package_labels": PACKAGE_LABELS, "recent": [], "error": "Unable to analyze the project. Check the order details and project selection, then try again. Existing orders are not overwritten."},
            status_code=400,
        )


@app.get("/order/{order_id}", response_class=HTMLResponse)
def view_order(request: Request, order_id: str, finalized: int = 0, error: str = ""):
    try:
        context = order_view_context(order_id)
        context["error"] = bool(error)
    except BlockingIOError:
        return Response("Another order operation is in progress. Wait for it to finish, then reload this page.", status_code=409)
    return templates.TemplateResponse(request=request, name="order.html", context=context)


@app.post("/order/{order_id}/regenerate")
@guarded_http
def regenerate(order_id: str):
    base, order_path, delivery = order_paths(order_id)
    try:
        run(order_path, delivery, require_final=False)
        return RedirectResponse(f"/order/{order_id}", status_code=303)
    except (Exception, SystemExit):
        invalidate_approval(base)
        return RedirectResponse(f"/order/{order_id}?error=1", status_code=303)


@app.post("/order/{order_id}/scenario-preview", response_class=HTMLResponse)
@guarded_async
async def scenario_preview(request: Request, order_id: str):
    form = await request.form()
    context = order_view_context(order_id)
    if context['assessment_state'] != 'review_complete':
        return Response('A current assessment with completed expert review is required.', status_code=409)
    try:
        context['custom_scenario'] = simulate(context['result']['assessment'], form.getlist('rule_id'))
    except (ValueError, KeyError, TypeError):
        return Response('Select only current confirmed findings and retry.', status_code=400)
    return templates.TemplateResponse(request=request, name='order.html', context=context)


@app.post("/order/{order_id}/commercial", response_class=HTMLResponse)
@guarded_async
async def commercial_preview(request: Request, order_id: str):
    form = await request.form()
    context = order_view_context(order_id)
    if context["assessment_state"] != "review_complete":
        return Response("Current completed assessment required.", status_code=409)
    base, order_path, _ = order_paths(order_id)
    order = context["order"]
    try:
        fingerprint = input_fingerprint(order)
        action = form.get("action")
        assessment = context["result"]["assessment"]
        if action == "select":
            context["commercial_selection"] = build_work_plan(assessment, form.getlist("rule_id"))
        elif action == "save":
            ids = form.getlist("rule_id")
            plan = build_work_plan(assessment, ids)
            estimates = {}
            for work in plan["work_packages"]:
                key = work["work_package_id"]
                lo, hi = str(form.get("lo_" + key, "")), str(form.get("hi_" + key, ""))
                rationale = str(form.get("why_" + key, ""))
                if lo or hi or rationale:
                    estimates[key] = {"minimum_hours": lo, "maximum_hours": hi, "rationale": rationale,
                                      "status": "operator_verified_estimate" if form.get("verified_" + key) == "yes" else "provisional_operator_estimate"}
            config = {k: str(form.get(k, "")) or None for k in ("currency", "hourly_target", "fee_percent", "contingency_percent", "fixed_charges", "rounding_increment", "minimum_offer")}
            days = str(form.get("delivery_days", ""))
            inputs = dict(selected_rule_ids=ids, estimates=estimates, config=config, order_id=order["order_id"],
                          scope_note=str(form.get("scope_note", "")), delivery_days=int(days) if days else None,
                          exclusions=[x.strip() for x in str(form.get("exclusions", "")).splitlines() if x.strip()])
            build_offer(assessment, **inputs)
            if input_fingerprint(load_json(order_path)) != fingerprint:
                return Response("Source changed; regenerate assessment.", status_code=409)
            save_commercial_state(base, {"inputs": inputs, "input_fingerprint": fingerprint, "review": None})
            return RedirectResponse(f"/order/{order_id}", status_code=303)
        elif action == "review":
            if context.get("commercial_status") != "ready_for_operator_review":
                return Response("Current complete draft required.", status_code=409)
            inputs = context["commercial_inputs"]
            review = review_offer(assessment, **inputs, expected_draft_id=str(form.get("draft_id", "")),
                                  reviewer=str(form.get("reviewer", "")), review_rationale=str(form.get("review_rationale", "")))
            if input_fingerprint(load_json(order_path)) != fingerprint:
                return Response("Source changed; regenerate assessment.", status_code=409)
            save_commercial_state(base, {"inputs": inputs, "input_fingerprint": fingerprint, "review": review})
            return RedirectResponse(f"/order/{order_id}", status_code=303)
        else:
            raise ValueError("Invalid action")
    except (ValueError, KeyError, TypeError, OSError):
        return Response("Invalid or stale commercial inputs. Review the scope and estimates.", status_code=400)
    return templates.TemplateResponse(request=request, name="order.html", context=context)


@app.post("/order/{order_id}/review")
@guarded_async
async def save_review(request: Request, order_id: str):
    form = await request.form()
    base, order_path, delivery = order_paths(order_id)
    invalidate_approval(base)
    order = load_json(order_path)
    if not order:
        return RedirectResponse("/", status_code=303)
    review_payload = load_json(internal_directory(delivery) / "review_required.json", {"items": []})
    decisions = {x["rule_id"]: x for x in order.get("confirmed_findings", [])}
    for item in review_payload.get("items", []):
        rid = item["rule_id"]
        decision = str(form.get(f"decision__{rid}", "")).strip()
        if decision not in {"confirmed", "rejected"}:
            continue
        decisions[rid] = {
            "rule_id": rid,
            "status": decision,
            "severity": str(form.get(f"severity__{rid}", item.get("default_severity", "medium"))),
            "impact": str(form.get(f"impact__{rid}", item.get("default_business_impact", "medium"))),
            "effort": str(form.get(f"effort__{rid}", item.get("default_effort", "medium"))),
            "notes": str(form.get(f"notes__{rid}", "")).strip(),
        }
    order["confirmed_findings"] = list(decisions.values())
    order_path.write_text(json.dumps(order, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        run(order_path, delivery, require_final=False)
    except (Exception, SystemExit):
        return RedirectResponse(f"/order/{order_id}?error=1", status_code=303)
    return RedirectResponse(f"/order/{order_id}", status_code=303)


@app.post("/order/{order_id}/finalize")
@guarded_http
def finalize(order_id: str):
    base, order_path, delivery = order_paths(order_id)
    invalidate_approval(base)
    try:
        before = input_fingerprint(load_json(order_path))
        run(order_path, delivery, require_final=True)
        if before != input_fingerprint(load_json(order_path)):
            raise ValueError("Assessment inputs changed during generation")
        fingerprint = approval_fingerprint(order_path, delivery)
        approval_path = base / "delivery_approval.json"
        temporary = base / "delivery_approval.tmp"
        temporary.write_text(json.dumps({"version": 3, "fingerprint": fingerprint}) + "\n", encoding="utf-8")
        temporary.replace(approval_path)
        return RedirectResponse(f"/order/{order_id}?finalized=1", status_code=303)
    except (Exception, SystemExit):
        invalidate_approval(base)
        return RedirectResponse(f"/order/{order_id}?error=1", status_code=303)


@app.get("/order/{order_id}/download/{filename}")
@guarded_http
def download(order_id: str, filename: str):
    try:
        artifacts = approved_snapshot(order_id)
        if filename not in artifacts:
            raise ValueError("Not a customer deliverable")
        data = artifacts[filename]
    except (Exception, SystemExit):
        return RedirectResponse(f"/order/{order_id}", status_code=303)
    return Response(
        data, media_type="application/pdf" if filename.endswith(".pdf") else "image/png",
        headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0", "Pragma": "no-cache"},
    )


@app.get("/order/{order_id}/download-all")
@guarded_http
def download_all(order_id: str):
    try:
        data = customer_zip_bytes(order_id)
    except (Exception, SystemExit):
        return RedirectResponse(f"/order/{order_id}", status_code=303)
    return Response(
        data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{order_id}.zip"', "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0", "Pragma": "no-cache"},
    )


@app.post("/order/{order_id}/delete")
@guarded_http
def delete_order(order_id: str):
    base, order_path, _ = order_paths(order_id)
    if base.exists():
        order = load_json(order_path, {})
        if order.get("project_path"):
            project = Path(order["project_path"]).expanduser().resolve()
            if project == base.resolve() or base.resolve() in project.parents:
                return Response("Order contains customer source files. Move or preserve them outside the order directory before deleting it.", status_code=409)
        if is_link_or_reparse(base) or tree_has_links(base):
            return Response("Order contains links or reparse points; remove them safely before deleting it.", status_code=409)
        shutil.rmtree(base)
    return RedirectResponse("/", status_code=303)
