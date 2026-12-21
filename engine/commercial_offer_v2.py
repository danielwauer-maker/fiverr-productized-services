"""Internal offer drafts and content-bound operator review (not delivery approval)."""
from copy import deepcopy
from optimization_v2 import _hash
from commercial_v2 import build_work_plan
from commercial_pricing_v2 import calculate_price

VERSION = '2.0-offer-draft-1'


def _text(value, label, maximum=1000, minimum=1):
    if not isinstance(value, str) or not minimum <= len(value.strip()) <= maximum:
        raise ValueError(f'Invalid {label}')
    return value.strip()


def build_offer(assessment, selected_rule_ids, estimates, config, *, order_id, scope_note, exclusions=None, delivery_days=None):
    """Build an internal proposal from authoritative current inputs."""
    order_id = _text(order_id, 'order identity', 128)
    scope_note = _text(scope_note, 'scope note', 2000, 10)
    if exclusions is None:
        exclusions = []
    if not isinstance(exclusions, list) or len(exclusions) > 30:
        raise ValueError('Invalid exclusions')
    exclusions = sorted(set(_text(x, 'exclusion') for x in exclusions))
    if delivery_days is not None and (type(delivery_days) is not int or not 1 <= delivery_days <= 365):
        raise ValueError('Delivery days must be explicitly entered as a positive integer')
    plan = build_work_plan(assessment, selected_rule_ids)
    price = calculate_price(assessment, selected_rule_ids, estimates, config)
    ready = bool(plan['work_packages']) and price['calculation'] is not None and all(
        x['status'] == 'operator_verified_estimate' for x in price['estimates']
    ) and delivery_days is not None
    status = ('ready_for_operator_review' if ready else
              'incomplete_calculation' if price['calculation'] is None else 'draft')
    draft = {
        'methodology_version': VERSION,
        'order_id': order_id,
        'title': 'Power BI optimization — proposed scope',
        'plan': plan,
        'pricing': price,
        'scope_note': scope_note,
        'exclusions': sorted(set(plan['exclusions'] + exclusions)),
        'delivery_days': delivery_days,
        'status': status,
        'proposed_deliverables': ['Agreed technical changes', 'Documented validation results', 'Implementation handover'],
        'revalidation': deepcopy(plan['revalidation']),
        'operator_review_required': True,
        'disclosure_status': 'internal_only',
        'offer_transmitted': False,
        'limitations': ['No guaranteed score or runtime improvement.', 'Revalidation is separately scoped and not purchased.', 'Price and timing require operator confirmation.'],
    }
    draft['draft_id'] = 'offer2_' + _hash(draft)
    return draft


def _check_draft(draft):
    if not isinstance(draft, dict) or draft.get('methodology_version') != VERSION:
        raise ValueError('Invalid offer draft version')
    if draft.get('draft_id') != 'offer2_' + _hash({k: v for k, v in draft.items() if k != 'draft_id'}):
        raise ValueError('Offer draft content mismatch')
    if draft.get('disclosure_status') != 'internal_only' or draft.get('offer_transmitted') is not False:
        raise ValueError('Invalid offer disclosure boundary')


def review_offer(assessment, selected_rule_ids, estimates, config, *, order_id, scope_note,
                 expected_draft_id, reviewer, review_rationale, exclusions=None, delivery_days=None):
    """Rebuild current draft; explicitly attest commercial inputs, not delivery."""
    draft = build_offer(assessment, selected_rule_ids, estimates, config, order_id=order_id,
                        scope_note=scope_note, exclusions=exclusions, delivery_days=delivery_days)
    if expected_draft_id != draft['draft_id']:
        raise ValueError('Offer draft is stale')
    if draft['status'] != 'ready_for_operator_review':
        raise ValueError('Offer requires verified estimates, pricing and explicit delivery timing')
    review = {'methodology_version': VERSION, 'draft_id': draft['draft_id'],
              'order_id': draft['order_id'], 'reviewer': _text(reviewer, 'reviewer', 128),
              'review_rationale': _text(review_rationale, 'review rationale', 2000, 20),
              'status': 'commercially_reviewed_internal',
              'disclosure_status': 'internal_only', 'delivery_authorized': False,
              'offer_transmitted': False}
    review['review_id'] = 'offerreview2_' + _hash(review)
    return review


def review_state(current_draft, previous_review=None):
    """Resolve state for a freshly rebuilt draft; no authorization token."""
    _check_draft(current_draft)
    if previous_review is None:
        return current_draft['status']
    if not isinstance(previous_review, dict):
        return 'stale'
    payload = {k: v for k, v in previous_review.items() if k != 'review_id'}
    if (previous_review.get('methodology_version') != VERSION
            or previous_review.get('review_id') != 'offerreview2_' + _hash(payload)
            or previous_review.get('draft_id') != current_draft['draft_id']
            or previous_review.get('order_id') != current_draft['order_id']
            or current_draft['status'] != 'ready_for_operator_review'
            or previous_review.get('status') != 'commercially_reviewed_internal'
            or previous_review.get('delivery_authorized') is not False
            or previous_review.get('offer_transmitted') is not False
            or previous_review.get('disclosure_status') != 'internal_only'):
        return 'stale'
    return 'commercially_reviewed_internal'
