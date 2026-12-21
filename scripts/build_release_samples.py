"""Generate synthetic review artifacts, never customer-approved deliveries."""
from pathlib import Path
import sys
import argparse
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "engine"))
from test_basic_image_report import sample_result
from report_generator import generate_pdf
from basic_customer_report_v3 import render as generate_basic_report_images

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for language in ("en", "de"):
        for package in ("basic", "standard", "premium"):
            result = sample_result()
            result.update(language=language, package=package,
                          project_name="Synthetic Contoso Sales",
                          customer_name="Synthetic example — not customer delivery",
                          business_goal="Demonstration only" if language == "en" else "Nur Demonstration",
                          primary_concern="Static assessment example" if language == "en" else "Beispiel einer statischen Prüfung")
            folder = args.output / language / package
            folder.mkdir(parents=True, exist_ok=True)
            generate_pdf(result, folder / "SYNTHETIC_REVIEW.pdf")
            if package == "basic":
                generate_basic_report_images(result, folder)
    (args.output / "README.txt").write_text(
        "Synthetic rendering fixtures, not a validated customer assessment or approved delivery. Visual review required.\n",
        encoding="utf-8")
if __name__ == "__main__":
    main()
