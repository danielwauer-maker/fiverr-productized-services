import json
import asyncio
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'engine'), str(ROOT / 'scripts')]
from analyzer_v1 import RULES
from evidence_v2 import make_record
from recommendation_v2 import build_recommendation, validate_recommendation, REGISTRY
from process_order import process
from build_demo_fixture import build
from app import main as app


class RecommendationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = build(self.root / 'project')
        self.order = json.loads((ROOT / 'ops/test_order_standard.json').read_text())
        self.order.update(order_id='REC-001', project_path=str(self.project))

    def assessed(self):
        return process(self.order)['assessment']

    def test_registry_complete_and_rule_specific(self):
        rules = REGISTRY['rules']
        self.assertEqual(len(rules), 58)
        self.assertEqual({r['rule_id'] for r in rules}, set(RULES))
        self.assertEqual(len({r['rule_id'] for r in rules}), 58)
        for entry in rules:
            for field in ('verify','technical_rationale','recommended_action','prerequisites','relevant_exceptions',
                          'implementation_risks','validation_steps','required_additional_context'):
                self.assertTrue(entry[field], (entry['rule_id'], field))
        self.assertEqual(len({r['recommended_action'] for r in rules}), 58)

    def test_reference_score_linkage_and_determinism(self):
        assessment = self.assessed()
        self.assertEqual((assessment['score'], assessment['band']), (78, 'Good'))
        findings = assessment['findings']
        self.assertEqual(len(findings), 10)
        self.assertEqual([sum(x['priority'] == p for x in findings) for p in ('P1', 'P2', 'P3', 'P4')], [5, 0, 3, 2])
        self.assertEqual(sum(f['score_deduction'] for f in findings), 22)
        recommendations = assessment['recommendations_v2']
        self.assertEqual(len(recommendations), 10)
        self.assertEqual([x['rule_id'] for x in recommendations], sorted(x['rule_id'] for x in recommendations))
        self.assertEqual(recommendations, self.assessed()['recommendations_v2'])
        for rec in recommendations:
            self.assertTrue(validate_recommendation(rec))
            finding = next(f for f in findings if f['rule_id'] == rec['rule_id'])
            self.assertEqual(set(rec['evidence_ids']), {e['evidence_id'] for e in finding['structured_evidence_v2']})
            self.assertEqual(rec['validation_status'], 'proposed_not_executed')
            self.assertTrue(rec['operator_review_required'])
            self.assertNotIn(str(self.root), json.dumps(rec))

    def test_reference_examples_are_specific_and_cautious(self):
        rec = {r['rule_id']: r for r in self.assessed()['recommendations_v2']}
        div = rec['DAX-003']['code_examples'][0]
        self.assertEqual(div['before_code'], 'Margin = [Profit] / [Revenue]')
        self.assertEqual(div['proposed_code'], 'Margin = DIVIDE([Profit], [Revenue])')
        self.assertEqual(div['code_applicability'], 'conditional_not_executed')
        self.assertIn('zero', rec['DAX-003']['validation_steps'][0])
        self.assertEqual(rec['DAX-004']['code_examples'], [])
        self.assertIn('alternate', rec['DAX-004']['validation_steps'][0])
        self.assertIn('nonblank', rec['DAX-005']['recommended_action'])
        self.assertIn('runtime', rec['DAX-007']['validation_steps'][0].lower())
        self.assertIn('16 total visuals', rec['PERF-001']['observation_summary'])
        self.assertIn('unavailable', rec['PERF-001']['observation_summary'])
        self.assertIn('before correcting', rec['GOV-003']['recommended_action'])
        self.assertIn('needs', rec['DMA-003']['recommended_action'])
        self.assertIn('grain', rec['REL-002']['recommended_action'])
        self.assertIn('slicers', rec['REL-001']['validation_steps'][0])
        rel = next(x for x in rec['REL-002']['affected_objects'] if x['relationship_from'] == 'Budget.ProductKey')
        self.assertEqual((rel['relationship_to'], rel['from_cardinality'], rel['to_cardinality'], rel['cross_filter_direction']), ('FactSales.ProductKey', 'many', 'many', 'bothDirections'))
        self.assertIn('granularity', rec['DMA-004']['validation_steps'][0])
        self.assertTrue(all('estimate' not in k for r in rec.values() for k in r))

    def test_multiple_objects_preserved_and_score_not_multiplied(self):
        path = self.project / 'Demo.SemanticModel' / 'definition' / 'Measures.tmdl'
        path.write_text(path.read_text() + '\tmeasure More = [Profit] / [Revenue]\n')
        assessment = self.assessed()
        rec = next(x for x in assessment['recommendations_v2'] if x['rule_id'] == 'DAX-003')
        self.assertEqual({x['measure_name'] for x in rec['affected_objects']}, {'Margin','More'})
        self.assertEqual(len(rec['code_examples']), 2)
        self.assertEqual(assessment['score'], 78)

    def test_truncated_redacted_and_multiline_never_propose_code(self):
        for text in ('[redacted] / [X]', '[A] / [B]…', '[A] / [B] + 1'):
            item = make_record('DAX-003', 'automatic', 'dax_expression', rationale='static', limitation='limited',
                               measure_name='Margin', expression_excerpt=text, expression_complete=True)
            result = build_recommendation({'rule_id':'DAX-003','status':'confirmed','structured_evidence_v2':[item]})
            self.assertEqual(result['code_examples'], [])
        path = self.project / 'Demo.SemanticModel' / 'definition' / 'Measures.tmdl'
        path.write_text(path.read_text().replace('measure Margin = [Profit] / [Revenue]\n', 'measure Margin = [Profit] / [Revenue]\n    + [Other]\n'))
        rec = next(x for x in self.assessed()['recommendations_v2'] if x['rule_id'] == 'DAX-003')
        self.assertEqual(rec['code_examples'], [])

    def test_manual_unsupported_rule_is_conditional_without_objects(self):
        self.order['confirmed_findings'].append({'rule_id':'BIZ-001','status':'confirmed'})
        rec = next(x for x in self.assessed()['recommendations_v2'] if x['rule_id'] == 'BIZ-001')
        self.assertEqual(rec['recommendation_status'], 'insufficient_evidence')
        self.assertEqual(rec['affected_objects'], [])
        self.assertEqual(rec['evidence_ids'], [])
        self.assertTrue(rec['required_additional_context'])
        altered = dict(rec, recommended_action='tampered')
        with self.assertRaises(ValueError):
            validate_recommendation(altered)

    def test_rule_mismatched_evidence_is_rejected(self):
        evidence = make_record('DAX-005', 'hybrid', 'test', rationale='static', limitation='limited')
        with self.assertRaises(ValueError):
            build_recommendation({'rule_id':'DAX-003', 'status':'confirmed', 'structured_evidence_v2':[evidence]})

    def test_changed_recommendation_invalidates_and_export_excludes_records(self):
        original_runtime = app.RUNTIME_DIR
        self.addCleanup(setattr, app, 'RUNTIME_DIR', original_runtime)
        app.RUNTIME_DIR = self.root / 'orders'
        base, order_path, delivery = app.order_paths('REC-001')
        base.mkdir(parents=True)
        order_path.write_text(json.dumps(self.order))
        self.assertIn('finalized=1', app.finalize('REC-001').headers['location'])
        archive = app.build_delivery_zip('REC-001')
        with zipfile.ZipFile(archive) as z:
            self.assertEqual(z.namelist(), ['Power_BI_Health_Assessment_REC-001.pdf'])
            self.assertNotIn(b'rec2_', z.read(z.namelist()[0]))
        result_path = app.current_generation(delivery) / 'internal' / 'processed_assessment.json'
        data = json.loads(result_path.read_text())
        data['assessment']['recommendations_v2'][0]['recommended_action'] = 'tampered'
        result_path.write_text(json.dumps(data))
        self.assertNotEqual(app.delivery_state(order_path, delivery), 'delivery_approved')
        self.assertEqual(app.download_all('REC-001').status_code, 303)
        with patch('recommendation_v2.build_recommendation', side_effect=ValueError('bad recommendation')):
            self.assertNotIn('finalized=1', app.finalize('REC-001').headers['location'])
        self.assertFalse((base / 'delivery_approval.json').exists())

    def test_registry_guidance_change_invalidates_prior_approval(self):
        import recommendation_v2
        original_runtime = app.RUNTIME_DIR
        self.addCleanup(setattr, app, 'RUNTIME_DIR', original_runtime)
        app.RUNTIME_DIR = self.root / 'orders'
        base, order_path, delivery = app.order_paths('REC-001')
        base.mkdir(parents=True)
        order_path.write_text(json.dumps(self.order))
        self.assertIn('finalized=1', app.finalize('REC-001').headers['location'])
        rule = recommendation_v2.RULES['DAX-003']
        with patch.dict(rule, {'recommended_action': 'Changed recommendation guidance'}):
            self.assertNotEqual(app.delivery_state(order_path, delivery), 'delivery_approved')
            self.assertEqual(app.download_all('REC-001').status_code, 303)

    def test_operator_page_renders_internal_recommendation_and_conditional_example(self):
        original_runtime = app.RUNTIME_DIR
        self.addCleanup(setattr, app, 'RUNTIME_DIR', original_runtime)
        app.RUNTIME_DIR = self.root / 'orders'
        base, order_path, delivery = app.order_paths('REC-001')
        base.mkdir(parents=True)
        order_path.write_text(json.dumps(self.order))
        app.run(order_path, delivery)
        async def request():
            messages = []
            async def receive():
                return {'type':'http.request','body':b'','more_body':False}
            async def send(message):
                messages.append(message)
            path = '/order/REC-001'
            scope = {'type':'http','asgi':{'version':'3.0'},'http_version':'1.1','method':'GET',
                     'scheme':'http','path':path,'raw_path':path.encode(),'query_string':b'',
                     'headers':[],'server':('test',80),'client':('test',1234),'root_path':''}
            await app.app(scope, receive, send)
            self.assertEqual(messages[0]['status'], 200)
            return b''.join(m.get('body',b'') for m in messages if m['type']=='http.response.body').decode()
        html = asyncio.run(request())
        self.assertIn('Internal recommendation — operator review required', html)
        self.assertIn('Margin = DIVIDE([Profit], [Revenue])', html)
        self.assertIn('Proposed validation (not yet executed)', html)
        self.assertIn('Iterator pattern — cardinality and runtime are unverified', html)
        self.assertNotIn('Complex iterator over a high-cardinality table', html)


if __name__ == '__main__':
    unittest.main()
