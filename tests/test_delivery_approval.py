import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
from app import main as app
from build_demo_fixture import build


class DeliveryApprovalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.old_runtime = app.RUNTIME_DIR
        app.RUNTIME_DIR = cls.root / 'orders'
        cls.project = build(cls.root / 'project')
        cls.base, cls.order_path, cls.delivery = app.order_paths('TEST-STD-001')
        cls.base.mkdir(parents=True)
        cls.order = json.loads((ROOT / 'ops/test_order_standard.json').read_text())
        cls.order['order_id'] = 'TEST-STD-001'
        cls.order['project_path'] = str(cls.project)
        cls.order_path.write_text(json.dumps(cls.order), encoding='utf-8')
        app.run(cls.order_path, cls.delivery)
        cls.original_order = cls.order_path.read_bytes()

    @classmethod
    def tearDownClass(cls):
        app.RUNTIME_DIR = cls.old_runtime
        cls.tmp.cleanup()

    def setUp(self):
        self.order_path.write_bytes(self.original_order)
        app.invalidate_approval(self.base)
        app.run(self.order_path, self.delivery)

    def state(self):
        return app.delivery_state(self.order_path, self.delivery)

    def approve(self):
        response = app.finalize('TEST-STD-001')
        self.assertIn('finalized=1', response.headers['location'])
        self.assertEqual(self.state(), 'delivery_approved')

    def test_completed_review_and_legacy_order_are_unapproved(self):
        self.assertEqual(self.state(), 'review_complete_not_approved')
        self.assertEqual(app.download_all('TEST-STD-001').status_code, 303)
        self.assertEqual(app.download('TEST-STD-001', 'fiverr_delivery_message.txt').status_code, 303)

    def test_explicit_finalization_allows_downloads(self):
        self.approve()
        self.assertEqual(app.download_all('TEST-STD-001').status_code, 200)
        self.assertEqual(app.download('TEST-STD-001', 'Power_BI_Health_Assessment_TEST-STD-001.pdf').status_code, 200)
        self.assertEqual(app.download('TEST-STD-001', 'fiverr_delivery_message.txt').status_code, 303)

    def test_changed_report_method_requires_regeneration(self):
        self.approve()
        old_generation = app.current_generation(self.delivery)
        with patch.object(app, 'report_method_fingerprint', return_value='changed-method'):
            self.assertNotEqual(self.state(), 'delivery_approved')
            self.assertEqual(app.download_all('TEST-STD-001').status_code, 303)
            self.assertIn('finalized=1', app.finalize('TEST-STD-001').headers['location'])
            self.assertNotEqual(app.current_generation(self.delivery), old_generation)
            self.assertEqual(self.state(), 'delivery_approved')

    def test_initial_unresolved_review_blocks_finalization(self):
        order = json.loads(self.original_order)
        order['confirmed_findings'] = []
        self.order_path.write_text(json.dumps(order), encoding='utf-8')
        app.run(self.order_path, self.delivery)
        self.assertEqual(self.state(), 'review_required')
        self.assertNotIn('finalized=1', app.finalize('TEST-STD-001').headers['location'])
        self.assertNotEqual(self.state(), 'delivery_approved')

    def test_review_rerun_invalidates_approval(self):
        self.approve()
        class Request:
            async def form(self):
                return {}
        asyncio.run(app.save_review(Request(), 'TEST-STD-001'))
        self.assertEqual(self.state(), 'review_complete_not_approved')
        self.assertEqual(app.download_all('TEST-STD-001').status_code, 303)

    def test_changed_order_evidence_and_deliverable_invalidate(self):
        self.approve()
        order = json.loads(self.original_order)
        order['business_goal'] += ' Changed.'
        self.order_path.write_text(json.dumps(order), encoding='utf-8')
        self.assertNotEqual(self.state(), 'delivery_approved')
        self.order_path.write_bytes(self.original_order)
        self.assertNotEqual(self.state(), 'delivery_approved')
        self.approve()
        evidence = self.project / 'Demo.pbip'
        original = evidence.read_bytes()
        try:
            evidence.write_bytes(original + b' ')
            self.assertNotEqual(self.state(), 'delivery_approved')
        finally:
            evidence.write_bytes(original)
        self.assertNotEqual(self.state(), 'delivery_approved')
        self.approve()
        (app.current_generation(self.delivery) / 'internal' / 'fiverr_delivery_message.txt').write_text('modified', encoding='utf-8')
        self.assertNotEqual(self.state(), 'delivery_approved')

    def test_failed_generation_invalidates_existing_approval(self):
        self.approve()
        with patch.object(app, 'run', side_effect=RuntimeError('generation failed')):
            self.assertEqual(app.finalize('TEST-STD-001').status_code, 303)
        self.assertNotEqual(self.state(), 'delivery_approved')
        self.assertFalse((self.base / 'delivery_approval.json').exists())

    def test_direct_pipeline_rerun_invalidates_approval(self):
        self.approve()
        app.run(self.order_path, self.delivery)
        self.assertEqual(self.state(), 'review_complete_not_approved')

    def test_missing_required_output_blocks_approval(self):
        with patch.object(app, 'run', return_value={}):
            (app.current_generation(self.delivery) / 'internal' / 'fiverr_delivery_message.txt').unlink()
            app.finalize('TEST-STD-001')
        self.assertNotEqual(self.state(), 'delivery_approved')


if __name__ == '__main__':
    unittest.main()
