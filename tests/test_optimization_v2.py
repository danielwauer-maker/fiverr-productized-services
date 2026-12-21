import asyncio
import copy
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'engine'), str(ROOT / 'scripts')]
from build_demo_fixture import build
from process_order import process
from optimization_v2 import simulate, validate_scenario, _hash
from app import main as app


class OptimizationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = build(self.root / 'one' / 'Demo')
        self.order = json.loads((ROOT / 'ops/test_order_standard.json').read_text())
        self.order.update(order_id='OPT-001', project_path=str(self.project))

    def assessment(self):
        return process(self.order)['assessment']

    def test_reference_standard_scenarios_and_categories(self):
        a = self.assessment()
        self.assertEqual((a['score'], a['band'], len(a['findings'])), (78, 'Good', 10))
        self.assertEqual([sum(f['priority']==p for f in a['findings']) for p in ('P1', 'P2', 'P3', 'P4')], [5, 0, 3, 2])
        self.assertEqual(sum(f['score_deduction'] for f in a['findings']), 22)
        scenarios = a['optimization_potential_v2']['scenarios']
        self.assertEqual([s['scenario_type'] for s in scenarios], ['no_changes','quick_wins','p1','p1_p2','all_confirmed'])
        self.assertEqual([s['conditional_target_score'] for s in scenarios], [78,86,93,93,100])
        self.assertEqual([s['conditional_recoverable_points'] for s in scenarios], [0,8,15,15,22])
        self.assertEqual(scenarios[1]['selected_rule_ids'], ['DMA-003','GOV-003','REL-001'])
        self.assertEqual(scenarios[2]['selected_rule_ids'], sorted(f['rule_id'] for f in a['findings'] if f['priority'] == 'P1'))
        self.assertEqual(scenarios[3]['selected_rule_ids'], scenarios[2]['selected_rule_ids'])
        self.assertEqual(scenarios[3]['conditional_target_classification'], 'Excellent')
        self.assertEqual(len(scenarios[4]['selected_rule_ids']), 10)
        changes = {x['category']:x['change'] for x in scenarios[4]['category_score_changes']}
        self.assertEqual({k:v for k,v in changes.items() if v}, {'data_model_architecture':5,'relationships':6,'dax_quality':6,'performance':3,'maintainability_governance':2})
        for s in scenarios:
            self.assertTrue(validate_scenario(s))
            self.assertEqual(s['scenario_status'], 'conditional_not_a_prediction')
            self.assertEqual(s['validation_status'], 'not_validated')
            self.assertIsNone(s['validated_score'])
            self.assertIsNone(s['validated_score_change'])
            self.assertEqual(s['runtime_improvement_status'], 'unavailable')
            self.assertEqual(s['assessment_coverage_snapshot']['strict_percent'], 0)
            self.assertEqual(s['assessment_coverage_snapshot']['partial_percent'], 22.41)
            self.assertEqual(s['assessment_coverage_snapshot']['counts']['not_assessed'], 45)

    def test_custom_selection_dedup_and_immutability(self):
        a = self.assessment()
        original = copy.deepcopy(a)
        custom = simulate(a, ['DAX-005','DAX-003','DAX-003'])
        self.assertEqual(custom['selected_rule_ids'], ['DAX-003','DAX-005'])
        self.assertEqual((custom['conditional_target_score'], custom['conditional_recoverable_points']), (80,2))
        self.assertEqual(a, original)
        self.assertEqual(custom, simulate(a, ['DAX-003','DAX-005']))
        self.assertEqual(a['score'], 78)
        self.assertNotIn(str(self.root), json.dumps(custom))
        with self.assertRaises(ValueError):
            simulate(a, ['NOT-A-RULE'])
        altered = dict(custom, conditional_target_score=99)
        with self.assertRaises(ValueError):
            validate_scenario(altered)
        forged = copy.deepcopy(simulate(a, []))
        category = 'data_model_architecture'
        forged['conditional_category_scores'][category] += 1
        forged['conditional_target_score'] += 1
        forged['conditional_recoverable_points'] += 1
        for change in forged['category_score_changes']:
            if change['category'] == category:
                change['conditional'] += 1
                change['change'] += 1
        forged['scenario_id'] = 'scenario2_' + _hash({key:value for key,value in forged.items() if key != 'scenario_id'})
        with self.assertRaises(ValueError):
            validate_scenario(forged, a)

    def test_floor_and_nonadditive_individual_gains(self):
        self.order['confirmed_findings'] += [{'rule_id': r, 'status':'confirmed'} for r in ('BIZ-001','BIZ-002','BIZ-004','BIZ-006')]
        a = self.assessment()
        self.assertEqual(a['category_scores']['business_kpi_alignment'], 0)
        first = simulate(a, ['BIZ-001'])
        second = simulate(a, ['BIZ-002'])
        combined = simulate(a, ['BIZ-001','BIZ-002'])
        self.assertEqual((first['nominal_selected_deductions'], first['conditional_recoverable_points']), (3,1))
        self.assertEqual((second['nominal_selected_deductions'], second['conditional_recoverable_points']), (2,0))
        self.assertEqual((combined['nominal_selected_deductions'], combined['conditional_recoverable_points']), (5,3))
        self.assertNotEqual(first['conditional_recoverable_points']+second['conditional_recoverable_points'], combined['conditional_recoverable_points'])
        self.assertEqual(combined['conditional_category_scores']['business_kpi_alignment'], 3)

    def test_unresolved_and_unconfirmed_never_enter_simulation(self):
        self.order['confirmed_findings'] = []
        result = process(self.order)
        self.assertGreater(result['review']['review_required_count'], 0)
        potential = result['assessment']['optimization_potential_v2']
        self.assertEqual(potential['status'], 'review_required')
        self.assertEqual(potential['scenarios'], [])
        with self.assertRaises(ValueError):
            simulate(result['assessment'], [])
        self.order['confirmed_findings'] = [{'rule_id':'REL-001','status':'rejected'}]
        result = process(self.order)
        with self.assertRaises(ValueError):
            simulate(result['assessment'], ['REL-001'])

    def test_rejected_rule_cannot_be_selected_after_review_completes(self):
        self.order['confirmed_findings'][0]['status'] = 'rejected'
        result = process(self.order)
        self.assertEqual(result['review']['review_required_count'], 0)
        with self.assertRaises(ValueError):
            simulate(result['assessment'], ['REL-001'])

    def test_manual_evidence_and_prerequisite_links(self):
        self.order['confirmed_findings'].append({'rule_id':'BIZ-001','status':'confirmed'})
        a = self.assessment()
        item = next(x for x in a['optimization_potential_v2']['finding_potential'] if x['rule_id']=='BIZ-001')
        self.assertEqual(item['evidence_ids'], [])
        self.assertEqual(item['affected_objects'], [])
        self.assertIn('No static object evidence is available.', item['evidence_limitations'])
        self.assertTrue(item['prerequisites'])
        self.assertTrue(item['validation_steps'])
        scenario = simulate(a, ['BIZ-001'])
        self.assertEqual(scenario['implementation_dependencies']['status'], 'unknown')
        self.assertTrue(scenario['selected_recommendation_ids'])
        self.assertEqual(scenario['selected_evidence_ids'], [])

    def test_equivalent_projects_have_stable_scenarios(self):
        first = self.assessment()['optimization_potential_v2']
        self.order['project_path'] = str(build(self.root / 'two' / 'Demo'))
        self.assertEqual(first, self.assessment()['optimization_potential_v2'])

    def test_invalid_inputs_and_coverage_fail_closed(self):
        a = self.assessment()
        a['score'] = 99
        with self.assertRaises(ValueError): simulate(a, [])
        a = self.assessment()
        a['coverage_v2']['records'][0]['coverage_status'] = 'fully_assessed'
        with self.assertRaises(ValueError): simulate(a, [])
        a = self.assessment()
        a['findings'].append(copy.deepcopy(a['findings'][0]))
        with self.assertRaises(ValueError): simulate(a, [])

    def test_ui_preview_is_transient_and_approval_preserved(self):
        previous = app.RUNTIME_DIR
        self.addCleanup(setattr, app, 'RUNTIME_DIR', previous)
        app.RUNTIME_DIR = self.root / 'orders'
        base, order_path, delivery = app.order_paths('OPT-001')
        base.mkdir(parents=True)
        order_path.write_text(json.dumps(self.order))
        self.assertIn('finalized=1', app.finalize('OPT-001').headers['location'])
        approval = (base / 'delivery_approval.json').read_bytes()
        before = (app.current_generation(delivery) / 'internal' / 'processed_assessment.json').read_bytes()
        async def request(values):
            path='/order/OPT-001/scenario-preview'; payload=urlencode(values, doseq=True).encode(); messages=[]; sent=False
            async def receive():
                nonlocal sent
                if not sent:
                    sent=True
                    return {'type':'http.request','body':payload,'more_body':False}
                return {'type':'http.disconnect'}
            async def send(m): messages.append(m)
            scope={'type':'http','asgi':{'version':'3.0'},'http_version':'1.1','method':'POST','scheme':'http','path':path,'raw_path':path.encode(),'query_string':b'','headers':[(b'content-type',b'application/x-www-form-urlencoded')],'server':('test',80),'client':('test',1234),'root_path':''}
            await app.app(scope, receive, send)
            return messages[0]['status'], b''.join(m.get('body',b'') for m in messages if m['type']=='http.response.body').decode()
        status, html = asyncio.run(request({'rule_id':['DAX-003','DAX-005']}))
        self.assertEqual(status, 200)
        self.assertIn('Custom conditional target:', html)
        self.assertIn('80/100', html)
        self.assertEqual((base / 'delivery_approval.json').read_bytes(), approval)
        self.assertEqual((app.current_generation(delivery) / 'internal' / 'processed_assessment.json').read_bytes(), before)
        self.assertEqual(app.download_all('OPT-001').status_code, 200)
        self.assertEqual(asyncio.run(request({'rule_id':['UNKNOWN-1']}))[0], 400)
        archive = app.build_delivery_zip('OPT-001')
        with zipfile.ZipFile(archive) as z:
            self.assertEqual(z.namelist(), ['Power_BI_Health_Assessment_OPT-001.pdf'])
            self.assertNotIn(b'scenario2_', z.read(z.namelist()[0]))
        result_path = app.current_generation(delivery) / 'internal' / 'processed_assessment.json'
        data = json.loads(result_path.read_text())
        data['assessment']['optimization_potential_v2']['scenarios'][0]['conditional_target_score'] = 99
        result_path.write_text(json.dumps(data))
        self.assertEqual(app.download_all('OPT-001').status_code, 303)
        with patch('process_order.build_potential', side_effect=ValueError('bad scenario')):
            self.assertNotIn('finalized=1', app.finalize('OPT-001').headers['location'])
        self.assertFalse((base / 'delivery_approval.json').exists())

    def test_methodology_change_invalidates_prior_approval(self):
        previous = app.RUNTIME_DIR
        self.addCleanup(setattr, app, 'RUNTIME_DIR', previous)
        app.RUNTIME_DIR = self.root / 'orders'
        base, order_path, delivery = app.order_paths('OPT-001')
        base.mkdir(parents=True)
        order_path.write_text(json.dumps(self.order))
        self.assertIn('finalized=1', app.finalize('OPT-001').headers['location'])
        with patch('optimization_v2.METHODOLOGY_VERSION', '2.0-test-changed'):
            self.assertNotEqual(app.delivery_state(order_path, delivery), 'delivery_approved')
            self.assertEqual(app.download_all('OPT-001').status_code, 303)

    def test_unresolved_ui_hides_scenarios_and_rejects_preview(self):
        previous = app.RUNTIME_DIR
        self.addCleanup(setattr, app, 'RUNTIME_DIR', previous)
        app.RUNTIME_DIR = self.root / 'orders'
        base, order_path, delivery = app.order_paths('OPT-001')
        base.mkdir(parents=True)
        self.order['confirmed_findings'] = []
        order_path.write_text(json.dumps(self.order))
        app.run(order_path, delivery)
        async def request(method, suffix):
            path = '/order/OPT-001' + suffix
            messages = []
            async def receive(): return {'type':'http.request','body':b'','more_body':False}
            async def send(message): messages.append(message)
            scope = {'type':'http','asgi':{'version':'3.0'},'http_version':'1.1','method':method,
                     'scheme':'http','path':path,'raw_path':path.encode(),'query_string':b'',
                     'headers':[(b'content-type', b'application/x-www-form-urlencoded')],
                     'server':('test',80),'client':('test',1234),'root_path':''}
            await app.app(scope, receive, send)
            return messages[0]['status'], b''.join(m.get('body',b'') for m in messages if m['type']=='http.response.body').decode()
        status, html = asyncio.run(request('GET', ''))
        self.assertEqual(status, 200)
        self.assertNotIn('Optimization potential — internal', html)
        self.assertNotIn('95<small>/100', html)
        self.assertEqual(asyncio.run(request('POST', '/scenario-preview'))[0], 409)


if __name__ == '__main__':
    unittest.main()
