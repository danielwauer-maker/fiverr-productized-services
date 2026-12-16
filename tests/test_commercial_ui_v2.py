import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'engine'), str(ROOT / 'scripts')]
from build_demo_fixture import build
from commercial_v2 import build_work_plan
from app import main as app


class CommercialUITests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        previous = app.RUNTIME_DIR
        self.addCleanup(setattr, app, 'RUNTIME_DIR', previous)
        app.RUNTIME_DIR = self.root / 'orders'
        self.base, self.order_path, self.delivery = app.order_paths('COM-001')
        self.base.mkdir(parents=True)
        self.order = json.loads((ROOT / 'ops/test_order_standard.json').read_text())
        self.order.update(order_id='COM-001', project_path=str(build(self.root / 'Demo')))
        self.order_path.write_text(json.dumps(self.order), encoding='utf-8')
        self.state = self.base / 'commercial_plan_v2.json'

    def request(self, method='GET', suffix='', values=None):
        async def run():
            path = '/order/COM-001' + suffix
            payload = urlencode(values or {}, doseq=True).encode()
            messages = []
            sent = False
            async def receive():
                nonlocal sent
                if not sent:
                    sent = True
                    return {'type':'http.request','body':payload,'more_body':False}
                return {'type':'http.disconnect'}
            async def send(message):
                messages.append(message)
            scope = {'type':'http','asgi':{'version':'3.0'},'http_version':'1.1',
                     'method':method,'scheme':'http','path':path,'raw_path':path.encode(),
                     'query_string':b'','headers':[(b'content-type', b'application/x-www-form-urlencoded')],
                     'server':('test',80),'client':('test',1234),'root_path':''}
            await app.app(scope, receive, send)
            return messages[0]['status'], b''.join(m.get('body',b'') for m in messages if m['type']=='http.response.body').decode()
        return asyncio.run(run())

    def finalize(self):
        self.assertIn('finalized=1', app.finalize('COM-001').headers['location'])

    def values(self):
        context = app.order_view_context('COM-001')
        key = build_work_plan(context['result']['assessment'], ['DAX-003'])['work_packages'][0]['work_package_id']
        return {'action':'save','rule_id':'DAX-003','lo_'+key:'4','hi_'+key:'8',
                'why_'+key:'Synthetic planning estimate','verified_'+key:'yes',
                'currency':'USD','hourly_target':'100','fee_percent':'20',
                'contingency_percent':'15','fixed_charges':'150','rounding_increment':'50',
                'minimum_offer':'0','scope_note':'Synthetic agreed scope and overlap check','delivery_days':'5'}

    def test_missing_state_is_normal_and_first_save_works(self):
        self.finalize()
        self.assertFalse(self.state.exists())
        status, html = self.request()
        self.assertEqual(status, 200)
        self.assertIn('Commercial intelligence', html)
        self.assertIn('Internal estimate', html)
        self.assertIn('legacy heuristic, unverified', html)
        self.assertEqual(self.request('POST','/commercial',{'action':'select','rule_id':'DAX-003'})[0],200)
        self.assertFalse(self.state.exists())
        self.assertEqual(self.request('POST','/commercial',self.values())[0],303)
        self.assertTrue(self.state.is_file())
        self.assertEqual(app.order_view_context('COM-001')['commercial_status'],'ready_for_operator_review')

    def test_review_and_edit_preserve_delivery_approval(self):
        self.finalize()
        approval = (self.base / 'delivery_approval.json').read_bytes()
        values = self.values()
        self.assertEqual(self.request('POST','/commercial',values)[0],303)
        draft = app.order_view_context('COM-001')['commercial_draft']
        review = {'action':'review','draft_id':draft['draft_id'],'reviewer':'Synthetic operator',
                  'review_rationale':'Verified synthetic scope and pricing assumptions.'}
        self.assertEqual(self.request('POST','/commercial',review)[0],303)
        self.assertEqual(app.order_view_context('COM-001')['commercial_status'],'commercially_reviewed_internal')
        self.assertEqual((self.base / 'delivery_approval.json').read_bytes(),approval)
        self.assertEqual(app.download_all('COM-001').status_code,200)
        values['hourly_target'] = '110'
        self.assertEqual(self.request('POST','/commercial',values)[0],303)
        self.assertEqual(app.order_view_context('COM-001')['commercial_status'],'ready_for_operator_review')
        self.assertEqual(self.request('POST','/commercial',review)[0],400)
        self.assertEqual((self.base / 'delivery_approval.json').read_bytes(),approval)

    def test_unresolved_assessment_blocks_commercial(self):
        self.order['confirmed_findings'] = []
        self.order_path.write_text(json.dumps(self.order),encoding='utf-8')
        app.run(self.order_path,self.delivery)
        status, html = self.request()
        self.assertEqual(status,200)
        self.assertNotIn('Commercial intelligence',html)
        self.assertEqual(self.request('POST','/commercial',{'action':'select','rule_id':'DAX-003'})[0],409)
        self.assertFalse(self.state.exists())

    def test_unsafe_state_fails_closed(self):
        self.finalize()
        self.state.mkdir()
        self.assertEqual(app.order_view_context('COM-001')['commercial_status'],'stale')
        self.assertEqual(self.request('POST','/commercial',self.values())[0],400)
        self.assertTrue(self.state.is_dir())

    def test_corrupt_state_does_not_break_order_view(self):
        self.finalize()
        self.state.write_text('invalid JSON',encoding='utf-8')
        status, html = self.request()
        self.assertEqual(status,200)
        self.assertIn('Commercial status: stale',html)
