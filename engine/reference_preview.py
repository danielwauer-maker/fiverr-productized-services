"""Internal visual proof; never used as the approved customer delivery PDF."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from basic_customer_report_v3 import render

def export_preview(result, output):
    if result.get("package", "basic") != "basic":
        raise ValueError("Basic visual proof only")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as tmp:
        pages = render(result, tmp)
        pdf = canvas.Canvas(str(output), pagesize=A4)
        pdf.setTitle("Power BI Basic - internal visual proof")
        for page in pages:
            pdf.drawImage(str(page), 0, 0, width=A4[0], height=A4[1])
            pdf.showPage()
        pdf.save()
    return output

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assessment_json", type=Path)
    parser.add_argument("output_pdf", type=Path)
    args = parser.parse_args()
    print(export_preview(json.loads(args.assessment_json.read_text(encoding="utf-8-sig")), args.output_pdf))
