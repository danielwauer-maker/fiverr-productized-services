import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"engine"))
from reference_design_v2 import observed_edges

class ReferenceRelationshipTests(unittest.TestCase):
    def test_explicit_and_qualified_endpoints(self):
        metadata={"tables":["Fact Sales",{"name":"Dim Date"}],"relationships":[{"fromColumn":"'Fact Sales'.DateID","toColumn":"'Dim Date'.ID"},{"fromTable":"Dim Date","toTable":"Fact Sales"},{"fromTable":"Unknown","toTable":"Fact Sales"}]}
        self.assertEqual(observed_edges(metadata),[("Dim Date","Fact Sales")])
    def test_missing_metadata(self):
        self.assertEqual(observed_edges({}),[])

    def test_actual_preview_fixture_without_explicit_table_fallback(self):
        from test_basic_image_report import sample_result
        from reference_design_v2 import model_page
        from unittest.mock import patch
        result=sample_result()
        metadata=result["analysis"]["metadata"]
        self.assertEqual(observed_edges(metadata),[("Dim Customer","Fact Sales")])
        import basic_image_report as b
        with patch.object(b,"_fit_title",wraps=b._fit_title) as draw_title:
            model_page(result)
        labels=[call.args[1] for call in draw_title.call_args_list]
        self.assertIn("Dim Customer",labels)
        self.assertIn("Fact Sales",labels)
