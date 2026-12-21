import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'engine'), str(ROOT / 'scripts')]
from build_demo_fixture import build
from process_order import process
from commercial_v2 import build_work_plan


class CommercialWorkPlanTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        order = json.loads((ROOT / 'ops/test_order_standard.json').read_text())
        order['project_path'] = str(build(Path(tmp.name) / 'Demo'))
        self.assessment = process(order)['assessment']

    def test_quick_wins_and_traceability(self):
        a = self.assessment
        quick = a['optimization_potential_v2']['scenarios'][1]
        plan = build_work_plan(a, quick['selected_rule_ids'])
        self.assertEqual(plan['selected_rule_ids'], ['DMA-003', 'GOV-003', 'REL-001'])
        self.assertEqual(plan['conditional_target_score'], 86)
        self.assertEqual(len(plan['work_packages']), 3)
        recs = {r['rule_id']: r for r in a['recommendations_v2']}
        for item in plan['work_packages']:
            rec = recs[item['rule_ids'][0]]
            self.assertEqual(item['recommendation_ids'], [rec['recommendation_id']])
            self.assertEqual(item['evidence_ids'], rec['evidence_ids'])
            self.assertEqual(item['dependencies']['status'], 'unknown')
            self.assertIsNone(item['estimate']['minimum_hours'])
            self.assertIsNone(item['estimate']['maximum_hours'])
        self.assertEqual(plan['pricing_status'], 'unavailable')
        self.assertEqual(plan['coverage_snapshot']['counts']['not_assessed'], 45)

    def test_determinism_and_no_mutation(self):
        original = copy.deepcopy(self.assessment)
        first = build_work_plan(self.assessment, ['REL-001', 'DMA-003', 'REL-001'])
        second = build_work_plan(self.assessment, ['DMA-003', 'REL-001'])
        self.assertEqual(first, second)
        first['work_packages'][0]['evidence_ids'].clear()
        self.assertEqual(self.assessment, original)
        self.assertEqual(len(second['work_packages']), 2)

    def test_invalid_and_unresolved_scope(self):
        with self.assertRaises(ValueError):
            build_work_plan(self.assessment, ['BIZ-001'])
        self.assessment['optimization_review']['unresolved_rule_ids'] = ['REL-001']
        with self.assertRaises(ValueError):
            build_work_plan(self.assessment, ['REL-001'])

    def test_empty_scope(self):
        plan = build_work_plan(self.assessment, [])
        self.assertEqual(plan['work_packages'], [])
        self.assertEqual(plan['conditional_target_score'], 78)
        self.assertEqual(plan['disclosure_status'], 'internal_only')
        self.assertEqual(plan['revalidation']['status'], 'optional_not_purchased')
