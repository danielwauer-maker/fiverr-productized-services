import asyncio
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'engine'), str(ROOT / 'scripts')]
from analyzer_v1 import analyze, RULES
from process_order import process, _build_review
from coverage_v2 import build_coverage, metrics, execution_records, STATES
from build_demo_fixture import build
from app import main as app


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = build(self.root / 'one' / 'Demo')
        self.order = json.loads((ROOT / 'ops/test_order_standard.json').read_text())
        self.order.update(order_id='COVERAGE-001', project_path=str(self.project))

    def coverage(self):
        result = process(self.order)
        return result, result['assessment']['coverage_v2']

    def derive(self, analysis):
        confirmed, review, rejected = _build_review(analysis, self.order)
        return build_coverage(analysis, self.order, confirmed, review, rejected)

    def test_reference_catalog_counts_and_score(self):
        result, coverage = self.coverage()
        self.assertEqual(len(coverage['records']), 58)
        self.assertEqual({x['rule_id'] for x in coverage['records']}, set(RULES))
        self.assertEqual(len({x['rule_id'] for x in coverage['records']}), 58)
        overall = coverage['overall']
        self.assertEqual((overall['denominator'], overall['strict_percent'], overall['partial_percent']), (58, 0.0, 22.41))
        self.assertEqual((overall['counts']['fully_assessed'], overall['counts']['partially_assessed'], overall['counts']['not_assessed']), (0, 13, 45))
        self.assertEqual(sum(overall['counts'].values()), 58)
        self.assertEqual(sum(x['catalog_count'] for x in coverage['categories']), 58)
        self.assertEqual(sum(x['counts']['partially_assessed'] for x in coverage['categories']), 13)
        for state in STATES:
            self.assertEqual(sum(x['counts'][state] for x in coverage['categories']), overall['counts'][state])
        self.assertEqual(result['assessment']['score'], 78)
        self.assertEqual(result['assessment']['band'], 'Good')
        findings = result['assessment']['findings']
        self.assertEqual(len(findings), 10)
        self.assertEqual([sum(f['priority']==p for f in findings) for p in ('P1', 'P2', 'P3', 'P4')], [5, 0, 3, 2])
        self.assertEqual(sum(f['score_deduction'] for f in findings), 22)
        reference = {'REL-001','REL-002','DAX-003','DAX-004','DAX-005','DAX-007','DMA-003','DMA-004','PERF-001','GOV-003'}
        self.assertEqual({r['rule_id'] for r in coverage['records'] if r['rule_id'] in reference and r['coverage_status']=='partially_assessed'}, reference)

    def test_positive_negative_and_unimplemented_are_distinct(self):
        result, coverage = self.coverage()
        executions = {e['rule_id']: e for e in result['analysis']['detector_executions']}
        self.assertEqual(executions['DAX-003']['execution_result'], 'candidate_detected')
        self.assertEqual(executions['DAX-006']['execution_result'], 'no_candidate')
        self.assertGreater(executions['DAX-006']['evaluated_object_count'], 0)
        records = {r['rule_id']: r for r in coverage['records']}
        self.assertEqual(records['DAX-006']['coverage_status'], 'partially_assessed')
        self.assertEqual(records['BIZ-001']['detector_execution_status'], 'not_implemented')
        self.assertEqual(records['BIZ-001']['coverage_status'], 'not_assessed')
        self.assertEqual(records['DAX-007']['runtime_evidence_status'], 'unavailable')

    def test_zero_objects_and_missing_or_unsupported_source_not_negative(self):
        empty = self.root / 'empty'
        empty.mkdir()
        (empty / 'ignored.pbix').write_bytes(b'not parsed')
        self.order['project_path'] = str(empty)
        result, coverage = self.coverage()
        executions = result['analysis']['detector_executions']
        self.assertTrue(all(x['execution_result']=='input_unavailable' for x in executions))
        self.assertTrue(all(x['evaluated_object_count']==0 for x in executions))
        self.assertEqual(coverage['overall']['counts']['applicability_unknown'], 13)
        self.assertEqual(coverage['overall']['strict_percent'], 0)
        self.assertEqual(coverage['overall']['denominator'], 58)

    def test_reference_automatic_and_manual_review_counts_are_separate(self):
        automatic = {rule for rule in RULES if RULES[rule]['detection_mode'] == 'automatic'}
        self.order['confirmed_findings'] = [item for item in self.order['confirmed_findings'] if item['rule_id'] not in automatic]
        self.order['auto_confirm_automatic'] = True
        result, coverage = self.coverage()
        findings = result['assessment']['findings']
        self.assertEqual(sum(f.get('confirmation_source') == 'automatic_rule' for f in findings), 3)
        self.assertEqual(coverage['expert_review']['manual_workload'], 7)
        self.assertEqual(coverage['expert_review']['completed'], 7)
        self.assertEqual(coverage['expert_review']['completion_percent'], 100.0)
        self.assertEqual(coverage['overall']['strict_percent'], 0.0)
        self.assertEqual(coverage['overall']['denominator'], 58)

    def test_failed_or_inconclusive_detector_does_not_count_partial(self):
        analysis = analyze(self.project)
        for execution in analysis['detector_executions']:
            if execution['rule_id'] == 'DAX-003':
                execution['execution_result'] = 'failed'
        record = next(r for r in self.derive(analysis)['records'] if r['rule_id']=='DAX-003')
        self.assertEqual(record['coverage_status'], 'not_assessed')
        self.assertEqual(record['detector_execution_status'], 'failed')
        report = self.project / 'invalid.json'
        report.write_text('{')
        for path in (self.project / 'Demo.Report' / 'definition' / 'pages' / 'Executive' / 'visuals').glob('v*.json'):
            if int(path.stem[1:]) > 1:
                path.unlink()
        perf = next(e for e in analyze(self.project)['detector_executions'] if e['rule_id']=='PERF-001')
        self.assertEqual(perf['execution_result'], 'inconclusive')

    def test_explicit_scope_and_nonapplicability_require_rationale(self):
        self.order['coverage_scope_decisions'] = {
            'BIZ-001': {'status':'out_of_scope','rationale':'Explicitly excluded in agreed scope'},
            'BIZ-002': {'status':'not_applicable','rationale':'Operator confirmed no applicable KPI'},
        }
        _, coverage = self.coverage()
        self.assertEqual(coverage['overall']['in_scope_count'], 57)
        self.assertEqual(coverage['overall']['denominator'], 56)
        self.assertEqual(coverage['overall']['counts']['out_of_scope'], 1)
        self.assertEqual(coverage['overall']['counts']['not_applicable'], 1)
        self.order['coverage_scope_decisions']['BIZ-001']['rationale'] = 'no'
        with self.assertRaises(ValueError):
            self.coverage()

    def test_metrics_rounding_empty_and_no_fractional_credit(self):
        records = [{'coverage_status':'fully_assessed'}, {'coverage_status':'partially_assessed'}, {'coverage_status':'applicability_unknown'}]
        result = metrics(records)
        self.assertEqual((result['denominator'], result['strict_percent'], result['partial_percent']), (3, 33.33, 33.33))
        self.assertIsNone(metrics([{'coverage_status':'not_applicable'}])['strict_percent'])
        self.assertEqual(metrics(records)['counts']['fully_assessed'], 1)
        self.assertLessEqual(result['strict_percent'] + result['partial_percent'], 100)
        self.assertEqual(metrics([{'coverage_status':'fully_assessed'}] + [{'coverage_status':'not_assessed'}] * 5)['strict_percent'], 16.67)

    def test_all_explicitly_out_of_scope_yields_unavailable_coverage(self):
        self.order['coverage_scope_decisions'] = {rule: {'status':'out_of_scope', 'rationale':'Excluded by agreed test scope'} for rule in RULES}
        _, coverage = self.coverage()
        self.assertEqual(coverage['overall']['counts']['out_of_scope'], 58)
        self.assertEqual(coverage['overall']['denominator'], 0)
        self.assertIsNone(coverage['overall']['strict_percent'])
        self.assertIsNone(coverage['overall']['partial_percent'])

    def test_operator_cannot_assert_full_coverage_without_supported_evidence(self):
        self.order['coverage_scope_decisions'] = {'REL-001': {'status':'fully_assessed', 'rationale':'An unsupported blanket assertion'}}
        with self.assertRaises(ValueError):
            self.coverage()

    def test_rejection_and_manual_confirmation_do_not_prove_coverage(self):
        self.order['confirmed_findings'][0]['status'] = 'rejected'
        self.order['confirmed_findings'].append({'rule_id':'BIZ-001','status':'confirmed'})
        _, coverage = self.coverage()
        records = {r['rule_id']:r for r in coverage['records']}
        self.assertEqual(records['REL-001']['finding_status'], 'rejected_candidate')
        self.assertNotEqual(records['REL-001']['coverage_status'], 'fully_assessed')
        self.assertEqual(records['BIZ-001']['finding_status'], 'manual_confirmation')
        self.assertEqual(records['BIZ-001']['evidence_ids'], [])
        self.assertEqual(records['BIZ-001']['coverage_status'], 'not_assessed')
        self.assertEqual(coverage['overall']['strict_percent'], 0)

    def test_deterministic_records_across_project_locations(self):
        _, first = self.coverage()
        second = build(self.root / 'two' / 'Demo')
        self.order['project_path'] = str(second)
        _, again = self.coverage()
        self.assertEqual(first, again)
        self.assertEqual(first, self.coverage()[1])
        self.assertNotIn(str(self.root), json.dumps(first))

    def test_ui_and_approval_fail_closed_on_changed_coverage(self):
        previous = app.RUNTIME_DIR
        self.addCleanup(setattr, app, 'RUNTIME_DIR', previous)
        app.RUNTIME_DIR = self.root / 'orders'
        base, order_path, delivery = app.order_paths('COVERAGE-001')
        base.mkdir(parents=True)
        order_path.write_text(json.dumps(self.order))
        self.assertIn('finalized=1', app.finalize('COVERAGE-001').headers['location'])
        async def html():
            messages=[]
            async def receive(): return {'type':'http.request','body':b'','more_body':False}
            async def send(m): messages.append(m)
            path='/order/COVERAGE-001'
            await app.app({'type':'http','asgi':{'version':'3.0'},'http_version':'1.1','method':'GET','scheme':'http','path':path,'raw_path':path.encode(),'query_string':b'','headers':[],'server':('test',80),'client':('test',1234),'root_path':''}, receive, send)
            return b''.join(m.get('body',b'') for m in messages if m['type']=='http.response.body').decode()
        page=asyncio.run(html())
        self.assertIn('Assessment coverage — internal', page)
        self.assertIn('22.41%', page)
        self.assertIn('78<small>/100</small>', page)
        self.assertIn('No detected finding does not establish', page)
        current = app.current_generation(delivery) / 'internal' / 'processed_assessment.json'
        result = json.loads(current.read_text())
        result['assessment']['coverage_v2']['records'][0]['coverage_status'] = 'fully_assessed'
        current.write_text(json.dumps(result))
        self.assertEqual(app.download_all('COVERAGE-001').status_code, 303)
        self.assertNotIn('Assessment coverage — internal', asyncio.run(html()))
        with patch('process_order.build_coverage', side_effect=ValueError('coverage failed')):
            self.assertNotIn('finalized=1', app.finalize('COVERAGE-001').headers['location'])
        self.assertFalse((base / 'delivery_approval.json').exists())


if __name__ == '__main__':
    unittest.main()
