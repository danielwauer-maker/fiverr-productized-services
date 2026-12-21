import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from pypdf import PdfReader
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"engine"))
from test_basic_image_report import sample_result
from report_generator import generate_deliverables
from basic_image_report_v2 import generate_basic_report_images

class ReleaseDeliveryTests(unittest.TestCase):
    def test_release_packages_and_draft_gate(self):
        with tempfile.TemporaryDirectory() as td:
            for package in ("basic","standard","premium"):
                for language in ("de","en"):
                    result=sample_result()
                    result.update(package=package,language=language,review={"review_required_count":1})
                    folder=Path(td)/package/language
                    manifest=generate_deliverables(result,folder)
                    self.assertFalse(manifest["final_ready"])
                    self.assertTrue(manifest["customer_report"].startswith("DRAFT_"))
                    pdf=PdfReader(str(folder/manifest["customer_report"]))
                    self.assertGreater(len(pdf.pages),5)
                    self.assertTrue(any((p.extract_text() or "").strip() for p in pdf.pages[5:]))
                    self.assertEqual(len(pdf.outline),2)
                    pages=generate_basic_report_images(result,folder)
                    self.assertEqual(len(pages),5 if package=="basic" else 0)
                    for path in pages:
                        with Image.open(path) as image:
                            self.assertEqual(image.size,(1240,1754))
    def test_missing_inventory_is_explicit(self):
        import basic_image_report as b
        from reference_design_v2 import model_page
        result=sample_result()
        result["language"]="de"
        with patch.object(b,"_fit_title",wraps=b._fit_title) as draw:
            model_page(result)
        self.assertIn("Nicht verfügbar",[c.args[1] for c in draw.call_args_list])
