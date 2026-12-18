import sys
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
from customer_findings_v2 import customer_finding
from report_generator import _recommendation, build_delivery_summary
import basic_image_report as drawing
from basic_customer_report_v3 import render


class CustomerFindingTests(unittest.TestCase):
    def test_unsafe_legacy_titles_are_not_used_in_delivery_message(self):
        finding = {'rule_id': 'DAX-007', 'title': 'Complex iterator over a high-cardinality table',
                   'priority': 'P1', 'category': 'dax_quality'}
        result = {'customer_name': 'Test', 'project_name': 'Test',
                  'assessment': {'score': 78, 'band': 'Good', 'findings': [finding]}}
        message = build_delivery_summary(result)
        self.assertNotIn('high-cardinality', message)
        self.assertIn('Iterator pattern requires review', message)
        self.assertIn('not established', _recommendation(finding))

    def test_unknown_rules_do_not_expose_unreviewed_title(self):
        title, action = customer_finding({'rule_id': 'X-001', 'title': 'Unverified serious issue'})
        self.assertEqual(title, 'Finding requires review')
        self.assertIn('evidence', action)

    def test_visual_count_is_not_reported_as_measured_performance(self):
        _, action = customer_finding({'rule_id': 'PERF-001'})
        self.assertIn('not measured', action)

    def test_basic_report_does_not_render_old_titles_or_fake_deadlines(self):
        result = {'project_name': 'Test', 'assessment': {'score': 78, 'band': 'Good',
                  'findings': [{'rule_id': 'DAX-007', 'title': 'Complex iterator over a high-cardinality table',
                                'priority': 'P1', 'severity': 'high'}]}}
        seen = []
        original_txt, original_wrap, original_title = drawing._txt, drawing._wrap, drawing._fit_title
        def capture_txt(d, xy, text, *args, **kwargs):
            seen.append(str(text)); return original_txt(d, xy, text, *args, **kwargs)
        def capture_wrap(d, text, *args, **kwargs):
            seen.append(str(text)); return original_wrap(d, text, *args, **kwargs)
        def capture_title(d, text, *args, **kwargs):
            seen.append(str(text)); return original_title(d, text, *args, **kwargs)
        with TemporaryDirectory() as tmp, patch.object(drawing, '_txt', capture_txt), \
             patch.object(drawing, '_wrap', capture_wrap), patch.object(drawing, '_fit_title', capture_title):
            self.assertEqual(len(render(result, Path(tmp))), 5)
        output = '\n'.join(seen)
        self.assertIn('Iterator pattern requires review', output)
        self.assertNotIn('high-cardinality table', output)
        self.assertNotIn('1–2 weeks', output)
        self.assertNotIn('Query efficiency', output)


if __name__ == '__main__':
    unittest.main()
