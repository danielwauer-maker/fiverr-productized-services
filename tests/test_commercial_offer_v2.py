import copy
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
from commercial_offer_v2 import build_offer, review_offer, review_state


class CommercialOfferTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        order = json.loads((ROOT / 'ops/test_order_standard.json').read_text())
        order['project_path'] = str(build(Path(tmp.name) / 'Demo'))
        self.a = process(order)['assessment']
        self.ids = ['DAX-003']
        key = build_work_plan(self.a, self.ids)['work_packages'][0]['work_package_id']
        self.est = {key: {'minimum_hours': '4', 'maximum_hours': '8',
                         'rationale': 'Synthetic verified planning estimate',
                         'status': 'operator_verified_estimate'}}
        self.cfg = dict(currency='USD', hourly_target='100', fee_percent='20',
                        contingency_percent='15', fixed_charges='150',
                        rounding_increment='50', minimum_offer='0')
        self.kw = dict(order_id='SYNTHETIC-001', scope_note='Review and implement agreed division behavior',
                       delivery_days=5, exclusions=['Unrelated model changes'])

    def draft(self):
        return build_offer(self.a, self.ids, self.est, self.cfg, **self.kw)

    def review(self, draft):
        return review_offer(self.a, self.ids, self.est, self.cfg, **self.kw,
                            expected_draft_id=draft['draft_id'], reviewer='Synthetic operator',
                            review_rationale='Scope and overlapping work checked for synthetic test.')

    def test_explicit_review_is_internal_only(self):
        original = copy.deepcopy(self.a)
        draft = self.draft()
        self.assertEqual(draft['status'], 'ready_for_operator_review')
        self.assertEqual(review_state(draft), 'ready_for_operator_review')
        review = self.review(draft)
        self.assertEqual(review_state(draft, review), 'commercially_reviewed_internal')
        self.assertFalse(review['delivery_authorized'])
        self.assertFalse(review['offer_transmitted'])
        self.assertFalse(draft['pricing']['offer_approved'])
        self.assertEqual(self.a, original)

    def test_price_change_invalidates_review(self):
        draft = self.draft()
        review = self.review(draft)
        self.cfg['hourly_target'] = '110'
        self.assertEqual(review_state(self.draft(), review), 'stale')
        with self.assertRaises(ValueError):
            self.review(draft)

    def test_scope_and_order_change_invalidate_review(self):
        draft = self.draft()
        review = self.review(draft)
        self.kw['order_id'] = 'SYNTHETIC-002'
        self.assertEqual(review_state(self.draft(), review), 'stale')
        self.kw['order_id'] = 'SYNTHETIC-001'
        self.kw['scope_note'] += ' and additional testing'
        self.assertEqual(review_state(self.draft(), review), 'stale')

    def test_missing_and_provisional_estimates_block_review(self):
        key = next(iter(self.est))
        self.est[key]['status'] = 'provisional_operator_estimate'
        draft = self.draft()
        self.assertEqual(draft['status'], 'draft')
        with self.assertRaises(ValueError):
            self.review(draft)
        self.est = {}
        draft = self.draft()
        self.assertEqual(draft['status'], 'incomplete_calculation')
        with self.assertRaises(ValueError):
            self.review(draft)

    def test_delivery_timing_is_explicit(self):
        self.kw['delivery_days'] = None
        self.assertEqual(self.draft()['status'], 'draft')
        with self.assertRaises(ValueError):
            self.review(self.draft())
        for invalid in (True, 0, -1, '5'):
            self.kw['delivery_days'] = invalid
            with self.assertRaises(ValueError):
                self.draft()

    def test_tampering_is_not_valid_review(self):
        draft = self.draft()
        review = self.review(draft)
        review['delivery_authorized'] = True
        self.assertEqual(review_state(draft, review), 'stale')
        draft['scope_note'] = 'changed'
        with self.assertRaises(ValueError):
            review_state(draft)

    def test_determinism_and_no_automatic_revalidation(self):
        draft = self.draft()
        self.assertEqual(draft, self.draft())
        self.assertEqual(self.review(draft), self.review(draft))
        self.assertEqual(draft['revalidation']['status'], 'optional_not_purchased')
        self.assertEqual(draft['disclosure_status'], 'internal_only')

    def test_empty_scope_and_unresolved_review(self):
        self.ids, self.est = [], {}
        draft = self.draft()
        self.assertEqual(draft['status'], 'incomplete_calculation')
        with self.assertRaises(ValueError):
            self.review(draft)
        self.a['optimization_review']['unresolved_rule_ids'] = ['DAX-003']
        with self.assertRaises(ValueError):
            self.draft()
