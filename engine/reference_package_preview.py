"""Internal package-aware review candidates; not customer delivery."""
from pathlib import Path
from tempfile import TemporaryDirectory
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from pypdf import PdfReader, PdfWriter
import report_generator
from report_generator import basic_category_points, _sorted_findings, PROFILES
from reference_design_v2 import cover, executive, findings_page, model_page, action_page

def export_package_candidate(result, output, *, release=False):
    package=result["package"]
    if package not in ("basic","standard","premium"):
        raise ValueError("Unsupported package")
    de=result.get("language")=="de"
    translations={"Data model + relationships":"Datenmodell und Beziehungen","DAX quality":"DAX-Qualität","Power Query":"Power Query","Performance":"Leistung","Dashboard UX":"Dashboard-UX","Business / KPI + governance":"Geschäft / KPI und Governance"}
    points=[(translations.get(label,label) if de else label,value,maximum) for label,value,maximum in basic_category_points(result,include_maximum=True)]
    findings=_sorted_findings(result)[:PROFILES[package]["max_priority_findings"]]
    output=Path(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        overview=tmp/"overview.pdf"
        pdf=canvas.Canvas(str(overview),pagesize=A4)
        for i,image in enumerate((cover(result),executive(result,points),findings_page(result,findings),model_page(result),action_page(result,findings))):
            path=tmp/f"{i}.png"
            image.save(path)
            pdf.drawImage(str(path),0,0,width=A4[0],height=A4[1])
            pdf.showPage()
        pdf.save()
        details=tmp/"details.pdf"
        report_generator.generate_pdf(result,details)
        writer=PdfWriter()
        writer.append(str(overview),outline_item="Grafische Übersicht" if de else "Graphical overview")
        writer.append(str(details),outline_item="Technischer Anhang" if de else "Technical appendix")
        writer.add_metadata({"/Title":f"Power BI {package.title()} - "+(("Prüfbericht" if de else "Audit report") if release else "internal review candidate")})
        with output.open("wb") as stream:
            writer.write(stream)
        reader=PdfReader(str(output))
        if len(reader.pages)!=5+len(PdfReader(str(details)).pages):
            raise RuntimeError("Unexpected page count")
        if not any((page.extract_text() or "").strip() for page in reader.pages[5:]):
            raise RuntimeError("Missing searchable appendix")
    return output
