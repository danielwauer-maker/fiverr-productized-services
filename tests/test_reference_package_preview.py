import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from pypdf import PdfReader
from reportlab.pdfgen import canvas

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"engine"))
from test_basic_image_report import sample_result
import reference_package_preview as preview

class ReferencePackageTests(unittest.TestCase):
    def test_all_packages_and_languages_preserve_appendix(self):
        def details(result,path):
            pdf=canvas.Canvas(str(path))
            pdf.drawString(40,700,"Technical evidence "+result["package"]+" "+result["language"])
            pdf.save()
        def image(*args):
            return Image.new("RGB",(124,175),"white")
        with tempfile.TemporaryDirectory() as tmp:
            with patch.multiple(preview,cover=image,executive=image,findings_page=image,model_page=image,action_page=image), patch.object(preview.report_generator, 'generate_pdf', details):
                for package in ("basic","standard","premium"):
                    for language in ("de","en"):
                        with self.subTest(package=package,language=language):
                            result=sample_result()
                            result.update(package=package,language=language)
                            path=preview.export_package_candidate(result,Path(tmp)/f"{package}-{language}.pdf")
                            reader=PdfReader(str(path))
                            self.assertEqual(len(reader.pages),6)
                            self.assertIn("Technical evidence "+package+" "+language,reader.pages[-1].extract_text())
                            self.assertEqual(len(reader.outline),2)

    def test_unsupported_package(self):
        with self.assertRaises(ValueError):
            preview.export_package_candidate({"package":"unknown"},"unused.pdf")
