"""Build internal visual proofs from the existing synthetic audit fixture."""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "engine"), str(ROOT / "tests")]
from test_basic_image_report import sample_result
from reference_preview import export_preview
from reference_candidate import export_candidate
from reference_package_preview import export_package_candidate
from basic_customer_report_v3 import render

def main():
    out = ROOT / "reference-preview"
    for language in ("en", "de"):
        result = sample_result()
        result.update(package="basic", language=language,
                      project_name="Synthetic Contoso Sales",
                      customer_name="Synthetic example",
                      report_date="2026-12-21")
        folder = out / language
        pages = render(result, folder)
        assert len(pages) == 5 and all(p.is_file() for p in pages)
        pdf = export_preview(result, folder / "SYNTHETIC_VISUAL_PROOF.pdf")
        assert pdf.stat().st_size > 1000
        export_candidate(result, folder / 'SYNTHETIC_CUSTOMER_CANDIDATE.pdf')
        for package in ('standard', 'premium'):
            export_package_candidate(dict(result, package=package), folder / package / 'SYNTHETIC_CUSTOMER_CANDIDATE.pdf')
    (out / "README.txt").write_text("Synthetic internal visual proof only. Not an approved customer delivery.\n", encoding="utf-8")

if __name__ == "__main__":
    main()
