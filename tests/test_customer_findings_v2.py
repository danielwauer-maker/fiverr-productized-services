import sys
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'engine'))
from customer_findings_v2 import customer_finding
from report_generator import _recommendation, build_delivery_summary, generate_pdf
import basic_image_report as drawing
from basic_customer_report_v3 import render, _break_long_words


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

    def test_long_unbroken_words_are_split_for_image_layout(self):
        value = 'W' * 170
        self.assertEqual(''.join(_break_long_words(value).split()), value)
        self.assertTrue(all(len(word) <= 25 for word in _break_long_words(value).split()))

    def test_generated_standard_pdf_uses_curated_customer_text(self):
        import reportlab.platypus as platypus
        original = platypus.Paragraph
        texts = []
        def capture(text, *args, **kwargs):
            texts.append(str(text))
            return original(text, *args, **kwargs)
        finding = {'rule_id': 'PERF-001', 'title': 'excessive number of query-generating visuals',
                   'priority': 'P1', 'category': 'performance', 'severity': 'high', 'effort': 'medium'}
        result = {'package': 'standard', 'project_name': 'Test',
                  'assessment': {'score': 78, 'band': 'Good', 'findings': [finding], 'category_scores': {}}}
        with TemporaryDirectory() as tmp, patch.object(platypus, 'Paragraph', capture):
            path = Path(tmp) / 'report.pdf'
            generate_pdf(result, path)
            self.assertTrue(path.read_bytes().startswith(b'%PDF-'))
        content = '\n'.join(texts)
        self.assertIn('Static visual count indicator', content)
        self.assertIn('runtime were not measured', content)
        self.assertNotIn('excessive number of query-generating visuals', content)
        self.assertIn('does not establish that all rules', content)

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


class NativeParserRegressionTests(unittest.TestCase):
    def test_native_pbir_and_tmdl(self):
        import json
        from analyzer_v1 import analyze
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            def write(name, content):
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding='utf-8')
            write('model.tmdl', 'model Model\n')
            write('tables/dim_date.tmdl', 'table dim_date\n\tcolumn date_key\n')
            write('tables/fact_sales.tmdl', "table fact_sales\n\tcolumn date_key\n\t/// Documented measure\n\tmeasure Margin =\n\t\tVAR P = [Profit]\n\t\tRETURN P / [Revenue]\n\t\tformatString: 0.00\n\tmeasure Label = \"COUNT(/)\"\n")
            write('relationships.tmdl', 'relationship r1\n\tfromColumn: fact_sales.date_key\n\ttoColumn: dim_date.date_key\n')
            write('Report/definition/pages/p1/page.json', json.dumps({'name':'p1','displayName':'Sales'}))
            for i in range(15):
                write(f'Report/definition/pages/p1/visuals/v{i}/visual.json', json.dumps({'name':f'v{i}','visual':{'visualType':'card'}}))
            result = analyze(root)
            self.assertEqual(result['summary']['tables'], 2)
            self.assertEqual(result['summary']['measures'], 2)
            self.assertEqual(result['summary']['visuals'], 15)
            self.assertEqual(result['metadata']['page_visual_counts'], {'p1':15})
            self.assertEqual(result['metadata']['date_dimension_relationships'], ['r1'])
            findings = result['candidate_findings']
            ids = {f['rule_id'] for f in findings}
            self.assertNotIn('DMA-003', ids)
            self.assertNotIn('DAX-005', ids)
            self.assertIn('PERF-001', ids)
            self.assertIn('DAX-003', ids)
            gov = next(f for f in findings if f['rule_id']=='GOV-003')
            self.assertEqual(gov['evidence']['description_not_observed_count'], 1)
            self.assertEqual({e['object_name'] for e in gov['structured_evidence_v2']}, {'Label'})
            from customer_findings_v2 import customer_objects
            from coverage_v2 import build_coverage
            self.assertEqual(customer_objects(gov, 'de'), ['fact_sales[Label]'])
            perf = next(f for f in findings if f['rule_id']=='PERF-001')
            self.assertEqual(customer_objects(perf, 'de'), ['Sales (15 Visuals)'])
            tampered = dict(gov)
            tampered['structured_evidence_v2'] = [
                dict(gov['structured_evidence_v2'][0], measure_name='Injected')
            ]
            self.assertEqual(customer_objects(tampered), [])
            coverage = build_coverage(result, {}, findings, [], [])
            import reportlab.platypus as platypus
            original = platypus.Paragraph
            texts = []
            def capture(text, *args, **kwargs):
                texts.append(str(text))
                return original(text, *args, **kwargs)
            from evaluate import evaluate
            assessment = evaluate([{**f, 'status': 'confirmed'} for f in findings])
            assessment['coverage_v2'] = coverage
            from recommendation_v2 import build_recommendations
            from customer_findings_v2 import customer_validation
            assessment['recommendations_v2'] = build_recommendations(assessment['findings'])
            confirmed_gov = next(f for f in assessment['findings'] if f['rule_id'] == 'GOV-003')
            self.assertIsNotNone(customer_validation(confirmed_gov, assessment['recommendations_v2'], 'de'))
            self.assertIsNone(customer_validation(confirmed_gov, [], 'de'))
            altered = [dict(r, acceptance_criteria=['Injected']) for r in assessment['recommendations_v2']]
            self.assertIsNone(customer_validation(confirmed_gov, altered, 'de'))
            for language in ('de', 'en'):
                texts.clear()
                with patch.object(platypus, 'Paragraph', capture):
                    generate_pdf({'package':'premium','language':language,
                                  'assessment':assessment,'analysis':result}, root / f'{language}.pdf')
                content = '\n'.join(texts)
                self.assertIn('fact_sales[Label]', content)
                self.assertIn('Sales (15', content)
                self.assertIn('Tatsächliche Regelabdeckung' if language == 'de' else 'Actual rule coverage', content)
                self.assertIn('Abnahmekriterium' if language == 'de' else 'Acceptance criterion', content)
                self.assertIn('Performance Analyzer', content)
                self.assertNotIn('rec2_', content)
                self.assertNotIn('ev2_', content)
                self.assertNotIn('relationships.tmdl', content)


if __name__ == '__main__':
    unittest.main()
