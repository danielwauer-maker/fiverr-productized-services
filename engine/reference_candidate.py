"""Internal candidate only; preserves the complete searchable technical report."""
from pathlib import Path
from tempfile import TemporaryDirectory
from pypdf import PdfReader, PdfWriter
from reference_preview import export_preview
from report_generator import generate_pdf

def export_candidate(result, output):
    if result.get("package") != "basic":
        raise ValueError("Basic candidate only")
    output=Path(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        overview=export_preview(result,tmp/"overview.pdf")
        details=tmp/"details.pdf"
        generate_pdf(result,details)
        writer=PdfWriter()
        de=result.get("language")=="de"
        writer.append(str(overview),outline_item="Grafische Übersicht" if de else "Graphical overview")
        writer.append(str(details),outline_item="Technischer Anhang" if de else "Technical appendix")
        writer.add_metadata({"/Title":"Power BI Basic - internal review candidate"})
        with output.open("wb") as stream:
            writer.write(stream)
        reader=PdfReader(str(output))
        assert len(reader.pages)==5+len(PdfReader(str(details)).pages)
        assert any((page.extract_text() or "").strip() for page in reader.pages[5:])
    return output
