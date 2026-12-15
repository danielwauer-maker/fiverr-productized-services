import json
import os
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
import report_generator
import run_delivery


class ArtifactLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.previous_runtime = app.RUNTIME_DIR
        self.addCleanup(setattr, app, 'RUNTIME_DIR', self.previous_runtime)
        app.RUNTIME_DIR = self.root / 'orders'
        self.project = build(self.root / 'project')
        self.base, self.order_path, self.delivery = app.order_paths('LIFECYCLE-001')
        self.base.mkdir(parents=True)
        self.order = json.loads((ROOT / 'ops/test_order_standard.json').read_text())
        self.order.update(order_id='LIFECYCLE-001', project_path=str(self.project))
        self.write_order()

    def write_order(self):
        self.order_path.write_text(json.dumps(self.order), encoding='utf-8')

    def finalize(self):
        result = app.finalize('LIFECYCLE-001')
        self.assertIn('finalized=1', result.headers['location'])
        return app.current_generation(self.delivery)

    def test_draft_to_final_replaces_complete_generation(self):
        decisions = self.order['confirmed_findings']
        self.order['confirmed_findings'] = []
        self.write_order()
        app.run(self.order_path, self.delivery)
        draft = app.current_generation(self.delivery)
        self.assertTrue(list((draft / 'internal').glob('DRAFT_*.pdf')))
        self.assertFalse(list((draft / 'customer').iterdir()))
        self.order['confirmed_findings'] = decisions
        self.write_order()
        app.run(self.order_path, self.delivery)
        current = app.current_generation(self.delivery)
        self.assertNotEqual(draft, current)
        self.assertFalse(draft.exists())
        self.assertFalse(list(current.rglob('DRAFT_*.pdf')))
        self.assertEqual(app.download_all('LIFECYCLE-001').status_code, 303)
        final = self.finalize()
        self.assertNotEqual(current, final)
        self.assertEqual(app.download_all('LIFECYCLE-001').status_code, 200)
        self.assertNotEqual(final, self.finalize())

    def test_package_transitions_have_no_obsolete_images(self):
        for package in ('basic', 'standard', 'premium'):
            self.order['package'] = package
            self.write_order()
            current = self.finalize()
            files = sorted(p.name for p in (current / 'customer').iterdir())
            self.assertEqual(files, sorted(app.customer_artifact_names(self.order)))
            self.assertEqual(len(list((self.delivery / 'generations').iterdir())), 1)

    def test_failed_pdf_keeps_old_generation_unapproved_and_recovers(self):
        old = self.finalize()
        original = (old / 'customer' / app.customer_artifact_names(self.order)[0]).read_bytes()
        with patch.object(report_generator, 'generate_pdf', side_effect=RuntimeError('PDF failure')):
            response = app.finalize('LIFECYCLE-001')
        self.assertIn('PDF%20failure', response.headers['location'])
        self.assertEqual(app.current_generation(self.delivery), old)
        self.assertEqual((old / 'customer' / app.customer_artifact_names(self.order)[0]).read_bytes(), original)
        self.assertEqual(app.download_all('LIFECYCLE-001').status_code, 303)
        self.assertTrue((self.delivery / 'generation_pending.json').exists())
        self.assertNotEqual(self.finalize(), old)
        self.assertFalse((self.delivery / 'generation_pending.json').exists())

    def test_failed_png_does_not_publish_partial_basic_generation(self):
        self.order['package'] = 'basic'
        self.write_order()
        old = self.finalize()
        with patch.object(run_delivery, 'generate_basic_report_images', side_effect=RuntimeError('PNG failure')):
            response = app.finalize('LIFECYCLE-001')
        self.assertIn('PNG%20failure', response.headers['location'])
        self.assertEqual(app.current_generation(self.delivery), old)
        self.assertEqual(app.download_all('LIFECYCLE-001').status_code, 303)
        self.assertNotEqual(self.finalize(), old)

    def test_publication_failure_never_publishes_new_generation(self):
        old = self.finalize()
        original_replace = os.replace
        def fail_pointer(src, dst):
            if Path(dst).name == 'current_generation.json':
                raise OSError('publication failed')
            return original_replace(src, dst)
        with patch.object(app.os, 'replace', side_effect=fail_pointer):
            response = app.finalize('LIFECYCLE-001')
        self.assertIn('publication%20failed', response.headers['location'])
        self.assertEqual(app.current_generation(self.delivery), old)
        self.assertEqual(app.download_all('LIFECYCLE-001').status_code, 303)
        self.assertNotEqual(self.finalize(), old)

    def test_missing_new_report_cannot_use_old_report(self):
        old = self.finalize()
        original = app.run_pipeline
        def missing(*args, **kwargs):
            manifest = original(*args, **kwargs)
            (args[1] / manifest['customer_report']).unlink()
            return manifest
        with patch.object(app, 'run_pipeline', side_effect=missing):
            self.assertNotIn('finalized=1', app.finalize('LIFECYCLE-001').headers['location'])
        self.assertEqual(app.current_generation(self.delivery), old)
        self.assertEqual(app.download_all('LIFECYCLE-001').status_code, 303)

    def test_abandoned_marked_generation_cleaned_unknown_preserved(self):
        old = self.finalize()
        generations = self.delivery / 'generations'
        abandoned = generations / ('a' * 32)
        abandoned.mkdir()
        (abandoned / 'generation.json').write_text(json.dumps({'generation': 'a' * 32}))
        (abandoned / 'partial').write_text('partial')
        unknown = generations / 'not-owned'
        unknown.mkdir()
        (unknown / 'data').write_text('preserve')
        self.finalize()
        self.assertFalse(old.exists())
        self.assertFalse(abandoned.exists())
        self.assertEqual((unknown / 'data').read_text(), 'preserve')

    def test_legacy_requires_new_generation_and_preserves_source(self):
        self.delivery.mkdir()
        (self.delivery / 'old.pdf').write_bytes(b'old')
        (self.base / 'delivery_approval.json').write_text('{"version":2}')
        before = (self.project / 'Demo.pbip').read_bytes()
        self.assertEqual(app.download_all('LIFECYCLE-001').status_code, 303)
        self.finalize()
        self.assertEqual((self.project / 'Demo.pbip').read_bytes(), before)
        self.assertEqual((self.delivery / 'old.pdf').read_bytes(), b'old')
        self.assertEqual(app.download_all('LIFECYCLE-001').status_code, 200)

    def test_symlink_output_rejected_without_touching_target(self):
        target = self.root / 'external'
        target.mkdir()
        (target / 'keep').write_text('keep')
        try:
            self.delivery.symlink_to(target, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest('Symlinks unavailable')
        self.assertNotIn('finalized=1', app.finalize('LIFECYCLE-001').headers['location'])
        self.assertEqual((target / 'keep').read_text(), 'keep')

    def test_direct_pipeline_cannot_write_into_generation(self):
        current = self.finalize()
        with self.assertRaises(ValueError):
            app.run_pipeline(self.order_path, current / 'internal')
        self.assertEqual(app.download_all('LIFECYCLE-001').status_code, 200)

    def test_standalone_pipeline_keeps_previous_output_on_failure(self):
        output = self.root / 'standalone'
        manifest = app.run_pipeline(self.order_path, output)
        report = output / manifest['customer_report']
        original = report.read_bytes()
        with patch.object(report_generator, 'generate_pdf', side_effect=RuntimeError('PDF failure')):
            with self.assertRaises(RuntimeError):
                app.run_pipeline(self.order_path, output)
        self.assertEqual(report.read_bytes(), original)
        self.assertFalse(list(self.root.glob('.audit-stage-*')))
        app.run_pipeline(self.order_path, output)
        self.assertTrue(report.is_file())

    def test_standalone_pipeline_preserves_unmanaged_output(self):
        output = self.root / 'unmanaged'
        output.mkdir()
        (output / 'customer-data').write_text('preserve')
        with self.assertRaises(ValueError):
            app.run_pipeline(self.order_path, output)
        self.assertEqual((output / 'customer-data').read_text(), 'preserve')

    def test_standalone_publication_failure_restores_previous_output(self):
        output = self.root / 'standalone'
        manifest = app.run_pipeline(self.order_path, output)
        original = (output / manifest['customer_report']).read_bytes()
        replace = os.replace
        def fail_stage(src, dst):
            if Path(src).name.startswith('.audit-stage-'):
                raise OSError('publication failed')
            return replace(src, dst)
        with patch.object(run_delivery.os, 'replace', side_effect=fail_stage):
            with self.assertRaises(OSError):
                app.run_pipeline(self.order_path, output)
        self.assertEqual((output / manifest['customer_report']).read_bytes(), original)

    def test_source_in_order_directory_blocks_recursive_delete(self):
        source = self.base / 'source'
        source.mkdir()
        project = source / 'customer.pbip'
        project.write_text('keep')
        self.order['project_path'] = str(project)
        self.write_order()
        response = app.delete_order('LIFECYCLE-001')
        self.assertEqual(response.status_code, 409)
        self.assertEqual(project.read_text(), 'keep')


if __name__ == '__main__':
    unittest.main()
