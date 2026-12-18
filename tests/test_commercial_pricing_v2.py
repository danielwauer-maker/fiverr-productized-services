import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'engine'), str(ROOT / 'scripts')]
from build_demo_fixture import build
from process_order import process
from commercial_v2 import build_work_plan
from commercial_pricing_v2 import calculate_price


class CommercialPricingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        order = json.loads((ROOT / 'ops/test_order_standard.json').read_text())
        order['project_path'] = str(build(Path(tmp.name) / 'Demo'))
        self.a = process(order)['assessment']
        self.ids = ['DAX-003']
        self.key = build_work_plan(self.a, self.ids)['work_packages'][0]['work_package_id']
        self.est = {self.key: {'minimum_hours': '4', 'maximum_hours': '8', 'rationale': 'Synthetic example only', 'status': 'provisional_operator_estimate'}}
        self.cfg = dict(currency='USD', hourly_target='100', fee_percent='20', contingency_percent='15',
                        fixed_charges='150', rounding_increment='50', minimum_offer='0')

    def calc(self):
        return calculate_price(self.a, self.ids, self.est, self.cfg)

    def test_reference_decimal_rounding(self):
        r = self.calc()
        lo, hi = r['calculation']['minimum'], r['calculation']['maximum']
        self.assertEqual((lo['gross_before_rounding'], hi['gross_before_rounding']), ('762.5', '1337.5'))
        self.assertEqual((lo['gross_offer'], hi['gross_offer']), ('800', '1350'))
        self.assertEqual((lo['estimated_proceeds_before_tax'], hi['estimated_proceeds_before_tax']), ('640', '1080'))
        self.assertFalse(r['offer_approved'])

    def test_missing_estimates_and_configuration(self):
        self.est = {}
        self.cfg.pop('hourly_target')
        r = self.calc()
        self.assertEqual(r['status'], 'incomplete')
        self.assertIsNone(r['calculation'])
        self.assertEqual(r['missing_estimate_ids'], [self.key])
        self.assertIn('hourly_target', r['missing_configuration'])

    def test_invalid_fees_and_numbers(self):
        for bad in ('100', '-1', 'NaN', 'Infinity', True):
            with self.subTest(bad=bad):
                self.cfg['fee_percent'] = bad
                with self.assertRaises(ValueError):
                    self.calc()

    def test_invalid_range_and_stale_id(self):
        self.est[self.key]['maximum_hours'] = '3'
        with self.assertRaises(ValueError):
            self.calc()
        self.est = {'stale': {}}
        with self.assertRaises(ValueError):
            self.calc()

    def test_zero_fee_and_minimum_offer(self):
        self.cfg.update(fee_percent='0', minimum_offer='1001')
        r = self.calc()['calculation']
        self.assertEqual(r['minimum']['gross_offer'], '1050')
        self.assertEqual(r['maximum']['gross_offer'], '1100')
        self.assertEqual(r['minimum']['estimated_platform_fee'], '0')

    def test_deterministic_equivalent_inputs(self):
        first = self.calc()
        self.cfg['hourly_target'] = '100.00'
        self.est[self.key]['minimum_hours'] = '4.0'
        self.assertEqual(first, self.calc())

    def test_empty_selection_never_quotes(self):
        r = calculate_price(self.a, [], {}, self.cfg)
        self.assertIsNone(r['calculation'])

    def test_invalid_rounding(self):
        for bad in ('0', '0.001', '1.005'):
            self.cfg['rounding_increment'] = bad
            with self.assertRaises(ValueError):
                self.calc()

    def test_multiple_work_packages_sum_once(self):
        ids = ['DAX-003', 'DAX-005', 'DAX-003']
        p = build_work_plan(self.a, ids)
        estimates = {w['work_package_id']: self.est[self.key].copy() for w in p['work_packages']}
        r = calculate_price(self.a, ids, estimates, self.cfg)
        self.assertEqual(r['calculation']['minimum']['hours'], '8')
        self.assertEqual(r['calculation']['maximum']['hours'], '16')
