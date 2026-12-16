import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
from app import main as app
from build_demo_fixture import build


class OperatorInterfaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.old = app.RUNTIME_DIR
        self.addCleanup(setattr, app, 'RUNTIME_DIR', self.old)
        app.RUNTIME_DIR = Path(self.tmp.name) / 'orders'
        self.project = build(Path(self.tmp.name) / 'project')
        self.base, self.path, self.delivery = app.order_paths('UI-TEST-001')
        self.base.mkdir(parents=True)
        self.order = json.loads((ROOT / 'ops/test_order_standard.json').read_text())
        self.order.update(order_id='UI-TEST-001', project_path=str(self.project))
        self.write_order()

    def write_order(self):
        self.path.write_text(json.dumps(self.order), encoding='utf-8')

    def html(self, query=''):
        async def request():
            messages = []
            async def receive():
                return {'type': 'http.request', 'body': b'', 'more_body': False}
            async def send(message):
                messages.append(message)
            path = '/order/UI-TEST-001'
            scope = {'type':'http', 'asgi':{'version':'3.0'}, 'http_version':'1.1',
                     'method':'GET', 'scheme':'http', 'path':path, 'raw_path':path.encode(),
                     'query_string':query.encode(), 'headers':[], 'server':('test', 80),
                     'client':('test', 1234), 'root_path':''}
            await app.app(scope, receive, send)
            self.assertEqual(messages[0]['status'], 200)
            return b''.join(m.get('body', b'') for m in messages if m['type'] == 'http.response.body').decode()
        return asyncio.run(request())

    def test_unresolved_review_hides_score_and_band(self):
        self.order['confirmed_findings'] = []
        self.write_order()
        app.run(self.path, self.delivery)
        html = self.html()
        self.assertIn('Assessment in progress', html)
        self.assertIn('Expert review required', html)
        self.assertNotIn('95<small>/100', html)
        self.assertNotIn('Excellent</strong>', html)
        self.assertNotIn('/download-all', html)
        self.assertNotIn('Generate final delivery</button>', html)
        self.assertIn('Automatically confirmed', html)
        self.assertIn('Unresolved expert review', html)

    def test_validated_score_and_approval_are_distinct(self):
        app.run(self.path, self.delivery)
        html = self.html('finalized=1')
        self.assertIn('78<small>/100</small>', html)
        self.assertIn('Approval is pending', html)
        self.assertNotIn('Final delivery generated.', html)
        self.assertNotIn('/download-all', html)
        self.assertNotIn('Delivery approved for the current assessment.', html)
        self.assertIn('Generate final delivery</button>', html)
        app.finalize('UI-TEST-001')
        approved = self.html()
        self.assertIn('Delivery approved for the current assessment.', approved)
        self.assertIn('/download-all', approved)
        self.assertIn('Internal operator information', approved)
        self.assertIn('Internal estimate', approved)
        self.assertIn('Review the message before copying or sending.', approved)

    def test_failed_or_changed_generation_hides_old_score(self):
        app.finalize('UI-TEST-001')
        (self.delivery / 'generation_pending.json').write_text('{}')
        html = self.html('finalized=1&error=/private/secret')
        self.assertIn('Generation failed or interrupted', html)
        self.assertNotIn('78<small>/100', html)
        self.assertNotIn('/private/secret', html)
        self.assertNotIn('Final delivery generated.', html)
        self.assertNotIn('/download-all', html)
        (self.delivery / 'generation_pending.json').unlink()
        self.order['business_goal'] += ' Updated.'
        self.write_order()
        html = self.html()
        self.assertIn('Assessment requires regeneration', html)
        self.assertNotIn('78<small>/100', html)
        self.assertIn('Regenerate assessment</button>', html)

    def test_missing_legacy_and_invalid_artifacts_need_regeneration(self):
        self.delivery.mkdir()
        (self.delivery / 'processed_assessment.json').write_text('{}')
        html = self.html()
        self.assertIn('Assessment requires regeneration', html)
        self.assertNotIn('Generate final delivery</button>', html)
        app.run(self.path, self.delivery)
        generation = app.current_generation(self.delivery)
        (generation / 'customer' / app.customer_artifact_names(self.order)[0]).unlink()
        html = self.html()
        self.assertIn('Assessment requires regeneration', html)
        self.assertNotIn('78<small>/100', html)

    def test_finding_order_and_review_counts(self):
        app.run(self.path, self.delivery)
        context = app.order_view_context('UI-TEST-001')
        counts = context['counts']
        self.assertEqual(counts['automatic'] + counts['expert'], context['result']['review']['confirmed_count'])
        self.assertEqual(counts['rejected'], context['result']['review']['rejected_count'])
        self.assertEqual(counts['unresolved'], 0)
        self.assertEqual(context['findings'], sorted(context['findings'], key=app.finding_sort_key))
        items = [{'priority':'P2','title':'z','rule_id':'z'}, {'priority':'P1','title':'b','rule_id':'b'},
                 {'priority':'P1','title':'a','rule_id':'a'}, {'priority':'P0','title':'a','rule_id':'x'},
                 {'priority':'P3','title':'a','rule_id':'q'}]
        self.assertEqual([x['rule_id'] for x in sorted(items, key=app.finding_sort_key)], ['a','b','z','q','x'])

    def test_changed_evidence_with_unchanged_analysis_hides_score(self):
        app.finalize('UI-TEST-001')
        pbip = self.project / 'Demo.pbip'
        original = pbip.read_bytes()
        pbip.write_bytes(original + b' ')
        self.assertIn('Assessment requires regeneration', self.html())
        self.assertNotIn('78<small>/100', self.html())
        pbip.write_bytes(original)
        self.assertNotIn('/download-all', self.html())

    def test_zero_review_workload_has_no_false_percentage(self):
        self.project = build(Path(self.tmp.name) / 'zero-review', optimized=True)
        (self.project / 'Demo.SemanticModel' / 'definition' / 'Measures.tmdl').unlink()
        self.order.update(project_path=str(self.project), confirmed_findings=[], auto_confirm_automatic=True)
        self.write_order()
        app.run(self.path, self.delivery)
        context = app.order_view_context('UI-TEST-001')
        self.assertEqual(context['counts'], {'automatic': 0, 'expert': 0, 'rejected': 0, 'unresolved': 0})
        html = self.html()
        self.assertIn('Assessment review complete', html)
        self.assertNotIn('100%', html)
        self.assertNotIn('/download-all', html)

    def test_rejected_decisions_are_counted_separately(self):
        self.order['confirmed_findings'][0]['status'] = 'rejected'
        self.write_order()
        app.run(self.path, self.delivery)
        context = app.order_view_context('UI-TEST-001')
        self.assertEqual(context['counts']['rejected'], 1)
        self.assertEqual(context['counts']['automatic'] + context['counts']['expert'], context['result']['review']['confirmed_count'])
        self.assertIn('Rejected', self.html())


if __name__ == '__main__':
    unittest.main()
