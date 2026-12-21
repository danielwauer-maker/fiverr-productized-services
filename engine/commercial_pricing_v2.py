"""Internal explicit-input pricing; no approved quotes or measured effort."""
from decimal import Decimal, InvalidOperation, ROUND_CEILING, localcontext
from optimization_v2 import _hash
from commercial_v2 import build_work_plan

VERSION = '2.0-decimal-pricing-1'


def number(value, name, maximum=Decimal('10000000')):
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        raise ValueError(f'Invalid {name}: use decimal text or integer')
    if len(str(value)) > 40:
        raise ValueError(f'Invalid {name}')
    try:
        n = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f'Invalid {name}') from exc
    if not n.is_finite() or not 0 <= n <= maximum or n.as_tuple().exponent < -6:
        raise ValueError(f'Invalid {name}')
    return n


def fmt(n):
    return format(n.normalize(), 'f') if n else '0'


def calculate_price(assessment, selected_rule_ids, estimates, config):
    """Rebuild the plan server-side; calculate a non-binding internal preview."""
    plan = build_work_plan(assessment, selected_rule_ids)
    if not isinstance(estimates, dict) or not isinstance(config, dict):
        raise ValueError('Estimates and configuration must be objects')
    keys = {p['work_package_id'] for p in plan['work_packages']}
    if set(estimates) - keys:
        raise ValueError('Unknown or stale work package estimate')
    required = ('currency', 'hourly_target', 'fee_percent', 'contingency_percent',
                'fixed_charges', 'rounding_increment', 'minimum_offer')
    if set(config) - set(required):
        raise ValueError('Unknown pricing configuration')
    missing = [k for k in required if config.get(k) is None]
    normalized = {}
    if config.get('currency') is not None:
        if config['currency'] not in ('USD', 'EUR'):
            raise ValueError('Unsupported currency')
        normalized['currency'] = config['currency']
    for key in required[1:]:
        if config.get(key) is not None:
            n = number(config[key], key, Decimal('100') if key in ('fee_percent', 'contingency_percent') else Decimal('10000000'))
            if key == 'fee_percent' and n >= 100:
                raise ValueError('Fee must be below 100 percent')
            if key in ('hourly_target', 'rounding_increment') and n <= 0:
                raise ValueError(f'{key} must be positive')
            if key == 'rounding_increment' and n < Decimal('0.01'):
                raise ValueError('Rounding increment must be at least one cent')
            if key == 'rounding_increment' and n != n.quantize(Decimal('0.01')):
                raise ValueError('Rounding increment must use whole cents')
            normalized[key] = fmt(n)
    rows = []
    for key in sorted(keys):
        raw = estimates.get(key)
        if raw is None:
            rows.append({'work_package_id': key, 'status': 'unavailable', 'minimum_hours': None, 'maximum_hours': None})
            continue
        if not isinstance(raw, dict) or set(raw) != {'minimum_hours', 'maximum_hours', 'rationale', 'status'}:
            raise ValueError('Invalid estimate fields')
        if raw['status'] not in ('provisional_operator_estimate', 'operator_verified_estimate'):
            raise ValueError('Invalid estimate status')
        rationale = raw['rationale']
        if not isinstance(rationale, str) or not 10 <= len(rationale.strip()) <= 1000:
            raise ValueError('Estimate requires a documented rationale')
        lo = number(raw['minimum_hours'], 'minimum hours', Decimal('10000'))
        hi = number(raw['maximum_hours'], 'maximum hours', Decimal('10000'))
        if hi < lo:
            raise ValueError('Maximum hours below minimum')
        rows.append({'work_package_id': key, 'status': raw['status'], 'minimum_hours': fmt(lo),
                     'maximum_hours': fmt(hi), 'rationale': rationale.strip()})
    result = {'methodology_version': VERSION, 'commercial_plan_id': plan['commercial_plan_id'],
              'estimates': rows, 'configuration': normalized, 'missing_configuration': missing,
              'missing_estimate_ids': [r['work_package_id'] for r in rows if r['status'] == 'unavailable'],
              'status': 'incomplete', 'calculation': None, 'offer_approved': False,
              'operator_review_required': True, 'disclosure_status': 'internal_only',
              'limitations': ['Operator estimates are not measured hours.', 'Reconcile overlapping work before quoting.', 'Fees are explicit assumptions; proceeds are before tax.']}
    if rows and not missing and not result['missing_estimate_ids']:
        with localcontext() as ctx:
            ctx.prec = 60
            rate, fee, buffer, fixed, step, floor = (Decimal(normalized[k]) for k in required[1:])
            fee /= 100
            buffer /= 100
            def endpoint(field):
                hours = sum((Decimal(r[field]) for r in rows), Decimal(0))
                labor = hours * rate
                contingency = labor * buffer
                proceeds = labor + contingency + fixed
                gross = proceeds / (1 - fee)
                rounded = (max(gross, floor) / step).to_integral_value(rounding=ROUND_CEILING) * step
                return {'hours': fmt(hours), 'labor': fmt(labor), 'contingency': fmt(contingency),
                        'fixed_charges': fmt(fixed), 'target_proceeds': fmt(proceeds),
                        'gross_before_rounding': fmt(gross), 'gross_offer': fmt(rounded),
                        'estimated_platform_fee': fmt(rounded * fee),
                        'estimated_proceeds_before_tax': fmt(rounded * (1 - fee))}
            result['calculation'] = {'minimum': endpoint('minimum_hours'), 'maximum': endpoint('maximum_hours')}
        result['status'] = 'calculated_operator_review_required'
    result['calculation_id'] = 'price2_' + _hash(result)
    return result
