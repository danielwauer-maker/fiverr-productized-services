import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
import reference_design_v2 as design

class ReferenceCoverTests(unittest.TestCase):
    def test_cover_matrix(self):
        for language in ("de", "en"):
            for package in ("basic", "standard", "premium"):
                for score in (0, 95, 100, None):
                    with self.subTest(language=language, package=package, score=score):
                        result = {"language": language, "package": package,
                                  "project_name": "Demo " + "X"*100,
                                  "report_date": "2026-12-21",
                                  "assessment": {"score": score, "findings": [
                                      {"status": "confirmed", "priority": "P1"},
                                      {"status": "pending", "priority": "P1"}]}}
                        im = design.cover(result)
                        self.assertEqual(im.size, (1240, 1754))
                        self.assertEqual(im.mode, "RGB")

    def test_confirmed_count(self):
        result = {"language": "en", "package": "basic",
                  "assessment": {"score": 95, "findings": [
                      {"status": "confirmed", "priority": "P3"},
                      {"status": "pending", "priority": "P1"}]}}
        with patch.object(design.b, "_fit_title", wraps=design.b._fit_title) as draw:
            design.cover(result)
        labels = [call.args[1] for call in draw.call_args_list]
        self.assertIn("Confirmed findings", labels)
        self.assertEqual(labels[labels.index("Confirmed findings")+1], "1")
        self.assertEqual(labels[labels.index("Priority P1")+1], "0")

if __name__ == "__main__":
    unittest.main()
