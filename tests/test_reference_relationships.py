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
