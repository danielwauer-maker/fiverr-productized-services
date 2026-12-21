import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'engine'), str(ROOT / 'scripts')]
from analyzer_v1 import analyze, RULES
from evidence_v2 import make_record, validate_record, minimize
from process_order import process, _build_review, _dedupe_candidates
from build_demo_fixture import build
from app import main as app


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.project = build(self.root / 'one' / 'Demo')
        self.order = json.loads((ROOT / 'ops/test_order_standard.json').read_text())
        self.order['project_path'] = str(self.project)

    def test_registry_matches_catalog_and_capabilities_are_honest(self):
        data = json.loads((ROOT / 'engine/evidence_capabilities_v2.json').read_text())['rules']
        self.assertEqual(len(data), 58)
        self.assertEqual(len({x['rule_id'] for x in data}), 58)
        self.assertEqual({x['rule_id'] for x in data}, set(RULES))
        self.assertEqual(sum(x['detector_available'] for x in data), 13)
        for entry in data:
            self.assertEqual(entry['detection_mode'], RULES[entry['rule_id']]['detection_mode'])
            self.assertTrue(entry['required_evidence_types'])
            if not entry['detector_available']:
                self.assertNotEqual(entry['evidence_support_status'], 'supported_static')

    def test_reference_scores_priorities_and_confirmations(self):
        automatic = {r for r in RULES if RULES[r]['detection_mode'] == 'automatic'}
        self.order['confirmed_findings'] = [d for d in self.order['confirmed_findings'] if d['rule_id'] not in automatic]
        self.order['auto_confirm_automatic'] = True
        result = process(self.order)
        findings = result['assessment']['findings']
        self.assertEqual((result['assessment']['score'], result['assessment']['band']), (78, 'Good'))
        self.assertEqual(len(findings), 10)
        self.assertEqual([sum(f['priority'] == p for f in findings) for p in ('P1', 'P2', 'P3', 'P4')], [5, 0, 3, 2])
        self.assertEqual(sum(f['score_deduction'] for f in findings), 22)
        self.assertEqual(sum(f.get('confirmation_source') == 'automatic_rule' for f in findings), 3)
        self.assertEqual(sum(f.get('confirmation_source') != 'automatic_rule' for f in findings), 7)
        self.assertEqual(result['review']['review_required_count'], 0)
        for finding in findings:
            self.assertTrue(finding['structured_evidence_v2'], finding['rule_id'])

    def test_exact_dax_relationship_and_visual_evidence(self):
        result = process(self.order)
        rules = {x['rule_id']: x['structured_evidence_v2'] for x in result['assessment']['findings']}
        dax = rules['DAX-003'][0]
        self.assertEqual((dax['table_name'], dax['measure_name'], dax['qualified_object_name']), ('Measures', 'Margin', 'Measures[Margin]'))
        self.assertEqual(dax['expression_excerpt'], '[Profit] / [Revenue]')
        self.assertEqual(dax['observed_value'], '/')
        rel = next(x for x in rules['REL-002'] if x['object_name'] == 'r2')
        self.assertEqual((rel['relationship_from'], rel['relationship_to']), ('Budget.ProductKey', 'FactSales.ProductKey'))
        self.assertEqual((rel['from_table'], rel['from_column'], rel['to_table'], rel['to_column']), ('Budget', 'ProductKey', 'FactSales', 'ProductKey'))
        self.assertGreater(rel['source_location'], 0)
        self.assertEqual((rel['from_cardinality'], rel['to_cardinality'], rel['cross_filter_direction']), ('many', 'many', 'bothDirections'))
        visual = rules['PERF-001'][0]
        self.assertEqual((visual['report_page_id'], visual['report_page_name'], visual['visual_type']), ('Executive', 'Executive', 'card'))
        self.assertIsNone(visual['visual_id'])
        self.assertEqual(len(rules['PERF-001']), 16)
        self.assertTrue(all(validate_record(e) for entries in rules.values() for e in entries))

    def test_stable_ids_and_order_across_absolute_paths(self):
        other = build(self.root / 'elsewhere' / 'Demo')
        def evidence(path):
            return [(x['rule_id'], x['structured_evidence_v2']) for x in analyze(path)['candidate_findings']]
        self.assertEqual(evidence(self.project), evidence(other))
        self.assertEqual(evidence(self.project), evidence(self.project))
        self.assertNotIn(str(self.root), json.dumps(evidence(self.project)))

    def test_multiple_measures_and_duplicates_score_once(self):
        target = self.project / 'Demo.SemanticModel' / 'definition' / 'Measures.tmdl'
        target.write_text(target.read_text() + '\tmeasure More = [Profit] / [Revenue]\n')
        result = process(self.order)
        finding = next(f for f in result['assessment']['findings'] if f['rule_id'] == 'DAX-003')
        self.assertEqual({e['measure_name'] for e in finding['structured_evidence_v2']}, {'Margin', 'More'})
        self.assertEqual(result['assessment']['score'], 78)
        candidate = next(f for f in result['analysis']['candidate_findings'] if f['rule_id'] == 'DAX-003')
        merged = _dedupe_candidates([candidate, candidate])[0]
        self.assertEqual(len(merged['structured_evidence_v2']), len(candidate['structured_evidence_v2']))

    def test_privacy_and_missing_metadata_are_explicit(self):
        redacted = minimize('Authorization: Bearer abc123; password=secret; C:\\Users\\alice\\work; "private"')
        for secret in ('abc123', 'secret', 'alice', 'private'):
            self.assertNotIn(secret, redacted.lower().replace('password', ''))
        record = make_record('DAX-007', 'hybrid', 'test', rationale='static', limitation='runtime unavailable', object_name=None)
        self.assertEqual(record['availability']['object_name'], 'unknown')
        self.assertEqual(record['availability']['runtime_evidence'], 'unavailable')
        self.assertEqual(record['availability']['source_location'], 'not_applicable')
        with self.assertRaises(ValueError):
            validate_record({'schema_version': '2.0'})
        changed = dict(record, rule_id='DAX-005')
        with self.assertRaises(ValueError):
            validate_record(changed)

    def test_synthetic_expression_secrets_are_redacted_from_v2(self):
        target = self.project / 'Demo.SemanticModel' / 'definition' / 'Measures.tmdl'
        target.write_text(target.read_text() + '\tmeasure Sensitive = [A] / [B] + 1 /* password=secret123 */\n')
        result = analyze(self.project)
        records = [e for f in result['candidate_findings'] for e in f['structured_evidence_v2'] if e.get('measure_name') == 'Sensitive']
        self.assertTrue(records)
        self.assertNotIn('secret123', json.dumps(records))
        self.assertNotIn(str(self.root), json.dumps(records))

    def test_distinct_evidence_content_has_distinct_id(self):
        first = make_record('DAX-007', 'hybrid', 'test', rationale='static', limitation='runtime unavailable', object_name='Measure A')
        second = make_record('DAX-007', 'hybrid', 'test', rationale='static', limitation='runtime unavailable', object_name='Measure B')
        self.assertNotEqual(first['evidence_id'], second['evidence_id'])

    def test_technical_limitations_do_not_claim_runtime_or_business_facts(self):
        by_rule = {f['rule_id']: f['structured_evidence_v2'] for f in process(self.order)['assessment']['findings']}
        self.assertIn('high cardinality', by_rule['DAX-007'][0]['evidence_limitations'])
        self.assertIn('not measured', by_rule['PERF-001'][0]['evidence_limitations'])
        self.assertIn('business requirement', by_rule['DMA-003'][0]['evidence_limitations'])
        self.assertIn('observes preceding TMDL description comments', by_rule['GOV-003'][0]['evidence_limitations'])
        self.assertIn('business criticality require expert verification', by_rule['GOV-003'][0]['evidence_limitations'])
        self.assertNotIn('duration', by_rule['PERF-001'][0])

    def test_manual_without_static_candidate_does_not_invent_objects(self):
        self.order['confirmed_findings'].append({'rule_id': 'BIZ-001', 'status': 'confirmed'})
        finding = next(x for x in process(self.order)['assessment']['findings'] if x['rule_id'] == 'BIZ-001')
        self.assertEqual(finding['structured_evidence_v2'], [])

    def test_unsupported_format_has_no_fabricated_findings(self):
        root = self.root / 'empty'
        root.mkdir()
        (root / 'file.pbix').write_bytes(b'not parsed')
        self.assertEqual(analyze(root)['candidate_findings'], [])
        with self.assertRaises(SystemExit):
            analyze(root / 'file.pbix')

    def test_missing_table_declaration_not_invented_in_v2(self):
        target = self.project / 'Demo.SemanticModel' / 'definition' / 'Measures.tmdl'
        target.write_text('measure Margin = [Profit] / [Revenue]\n')
        result = analyze(self.project)
        evidence = next(f for f in result['candidate_findings'] if f['rule_id'] == 'DAX-003')['structured_evidence_v2'][0]
        self.assertIsNone(evidence['table_name'])
        self.assertIsNone(evidence['qualified_object_name'])

    def test_changed_evidence_and_legacy_results_block_approval(self):
        old = app.RUNTIME_DIR
        self.addCleanup(setattr, app, 'RUNTIME_DIR', old)
        app.RUNTIME_DIR = self.root / 'orders'
        self.order['order_id'] = 'EVIDENCE-001'
        base, order_path, delivery = app.order_paths('EVIDENCE-001')
        base.mkdir(parents=True)
        order_path.write_text(json.dumps(self.order))
        self.assertIn('finalized=1', app.finalize('EVIDENCE-001').headers['location'])
        result_path = app.current_generation(delivery) / 'internal' / 'processed_assessment.json'
        result = json.loads(result_path.read_text())
        result['analysis']['candidate_findings'][0]['structured_evidence_v2'][0]['detection_rationale'] = 'tampered'
        result_path.write_text(json.dumps(result))
        self.assertNotEqual(app.delivery_state(order_path, delivery), 'delivery_approved')
        self.assertIn('finalized=1', app.finalize('EVIDENCE-001').headers['location'])
        result_path = app.current_generation(delivery) / 'internal' / 'processed_assessment.json'
        result = json.loads(result_path.read_text())
        del result['analysis']['evidence_schema_version']
        result_path.write_text(json.dumps(result))
        self.assertNotEqual(app.delivery_state(order_path, delivery), 'delivery_approved')
        self.assertEqual(app.download_all('EVIDENCE-001').status_code, 303)
        with patch.object(app, 'process', side_effect=ValueError('bad evidence')):
            self.assertNotIn('finalized=1', app.finalize('EVIDENCE-001').headers['location'])
        self.assertFalse((base / 'delivery_approval.json').exists())


if __name__ == '__main__':
    unittest.main()
