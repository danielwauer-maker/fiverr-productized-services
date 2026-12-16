import io
import concurrent.futures
import asyncio
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
from app import main as app
from build_demo_fixture import build


class DeliveryZipTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.old_runtime = app.RUNTIME_DIR
        app.RUNTIME_DIR = cls.root / 'orders'
        cls.project = build(cls.root / 'project')
        cls.template = json.loads((ROOT / 'ops/test_order_standard.json').read_text())

    @classmethod
    def tearDownClass(cls):
        app.RUNTIME_DIR = cls.old_runtime
        cls.tmp.cleanup()

    def make_order(self, package):
        order_id = 'EXPORT-' + package.upper()
        base, order_path, delivery = app.order_paths(order_id)
        base.mkdir(parents=True, exist_ok=True)
        order = dict(self.template, order_id=order_id, package=package, project_path=str(self.project))
        order_path.write_text(json.dumps(order), encoding='utf-8')
        app.invalidate_approval(base)
        app.run(order_path, delivery)
        return order_id, base, order_path, delivery, order

    def test_direct_and_http_export_blocked_without_approval(self):
        order_id, _, _, _, _ = self.make_order('standard')
        with self.assertRaises(ValueError):
            app.build_delivery_zip(order_id)
        self.assertEqual(app.download_all(order_id).status_code, 303)
        self.assertEqual(app.download(order_id, 'Power_BI_Health_Assessment_EXPORT-STANDARD.pdf').status_code, 303)

    def test_all_packages_export_only_allowed_customer_files(self):
        for package in ('basic', 'standard', 'premium'):
            with self.subTest(package=package):
                order_id, base, _, delivery, order = self.make_order(package)
                self.assertIn('finalized=1', app.finalize(order_id).headers['location'])
                for name in ('DRAFT_report.pdf', 'other.pdf', '99_unexpected.png',
                             'Power_BI_Health_Assessment_OTHER.pdf', 'source.pbip', 'debug.log',
                             'optimization_offer.md', 'fiverr_delivery_message.txt', 'processed_assessment.json'):
                    (app.current_generation(delivery) / 'customer' / name).write_bytes(b'not for export')
                zip_path = app.build_delivery_zip(order_id)
                self.assertEqual(zip_path.name, order_id + '.zip')
                with zipfile.ZipFile(zip_path) as z:
                    self.assertEqual(z.namelist(), app.customer_artifact_names(order))
                    for forbidden in ('optimization_offer.md', 'fiverr_delivery_message.txt',
                                      'processed_assessment.json', 'delivery_manifest.json', 'review_required.json'):
                        self.assertNotIn(forbidden, z.namelist())
                response = app.download_all(order_id)
                self.assertEqual(response.status_code, 200)
                with zipfile.ZipFile(io.BytesIO(response.body)) as z:
                    self.assertEqual(z.namelist(), app.customer_artifact_names(order))
                self.assertEqual(app.download(order_id, 'optimization_offer.md').status_code, 303)
                self.assertEqual(app.download(order_id, '../' + app.customer_artifact_names(order)[0]).status_code, 303)
                self.assertEqual(app.download(order_id, 'fiverr_delivery_message.txt').status_code, 303)

    def test_legacy_approval_missing_changed_and_symlink_are_blocked(self):
        order_id, base, _, delivery, order = self.make_order('standard')
        app.finalize(order_id)
        approval = base / 'delivery_approval.json'
        record = json.loads(approval.read_text())
        approval.write_text(json.dumps(dict(record, version=1)))
        with self.assertRaises(ValueError):
            app.build_delivery_zip(order_id)
        app.finalize(order_id)
        report = app.current_generation(delivery) / 'customer' / app.customer_artifact_names(order)[0]
        content = report.read_bytes()
        report.write_bytes(content + b'changed')
        self.assertEqual(app.download_all(order_id).status_code, 303)
        report.write_bytes(content)
        self.assertEqual(app.download_all(order_id).status_code, 303)
        report.unlink()
        self.assertEqual(app.download_all(order_id).status_code, 303)
        app.finalize(order_id)
        report = app.current_generation(delivery) / 'customer' / app.customer_artifact_names(order)[0]
        report.unlink()
        target = self.root / 'outside.pdf'
        target.write_bytes(content)
        try:
            report.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest('Symlinks unavailable')
        self.assertEqual(app.download_all(order_id).status_code, 303)
        self.assertEqual(app.download(order_id, report.name).status_code, 303)

    def test_export_detects_invalidation_during_snapshot(self):
        order_id, base, _, _, _ = self.make_order('standard')
        app.finalize(order_id)
        original = app.approval_fingerprint
        def invalidate(*args, **kwargs):
            result = original(*args, **kwargs)
            app.invalidate_approval(base)
            return result
        with patch.object(app, 'approval_fingerprint', side_effect=invalidate):
            self.assertEqual(app.download_all(order_id).status_code, 303)

    def test_unsafe_order_id_rejected(self):
        with self.assertRaises(ValueError):
            app.build_delivery_zip('../bad')

    def test_concurrent_export_and_finalization_fail_closed(self):
        order_id, base, _, _, _ = self.make_order('standard')
        app.finalize(order_id)
        with app.order_lock(base):
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                self.assertEqual(pool.submit(app.download_all, order_id).result().status_code, 409)
                self.assertEqual(pool.submit(app.finalize, order_id).result().status_code, 409)

    def test_internal_pipeline_rerun_revokes_approval(self):
        order_id, _, order_path, delivery, _ = self.make_order('standard')
        app.finalize(order_id)
        app.run_pipeline(order_path, delivery / 'internal')
        self.assertEqual(app.download_all(order_id).status_code, 303)

    def test_project_inside_delivery_is_never_modified(self):
        order_id, _, order_path, delivery, order = self.make_order('standard')
        project = delivery / 'customer-project'
        project.mkdir(exist_ok=True)
        source = project / 'Customer.pbip'
        source.write_text('original', encoding='utf-8')
        order['project_path'] = str(source)
        order_path.write_text(json.dumps(order), encoding='utf-8')
        self.assertNotIn('finalized=1', app.finalize(order_id).headers['location'])
        self.assertEqual(source.read_text(encoding='utf-8'), 'original')

    def test_asgi_customer_routes_enforce_policy(self):
        order_id, _, _, _, order = self.make_order('standard')
        async def request(path):
            messages = []
            async def receive():
                return {'type': 'http.request', 'body': b'', 'more_body': False}
            async def send(message):
                messages.append(message)
            scope = {'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1',
                     'method': 'GET', 'scheme': 'http', 'path': path,
                     'raw_path': path.encode(), 'query_string': b'', 'headers': [],
                     'server': ('test', 80), 'client': ('test', 1234), 'root_path': ''}
            await app.app(scope, receive, send)
            return messages[0]['status']
        zip_url = f'/order/{order_id}/download-all'
        self.assertEqual(asyncio.run(request(zip_url)), 303)
        app.finalize(order_id)
        self.assertEqual(asyncio.run(request(zip_url)), 200)
        self.assertEqual(asyncio.run(request(f'/order/{order_id}/download/optimization_offer.md')), 303)
        self.assertEqual(asyncio.run(request(f'/order/{order_id}/download/{app.customer_artifact_names(order)[0]}')), 200)


if __name__ == '__main__':
    unittest.main()
