"""Conservative internal assessment coverage; not a customer-safe projection."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from evidence_v2 import minimize

ROOT = Path(__file__).resolve().parent
CAPABILITIES = json.loads((ROOT / 'evidence_capabilities_v2.json').read_text(encoding='utf-8'))['rules']
ENGINE = json.loads((ROOT / 'assessment-engine-v1.json').read_text(encoding='utf-8'))
CATEGORY_ORDER = list(ENGINE['score']['category_weights'])
CAP_BY_ID = {item['rule_id']: item for item in CAPABILITIES}
if len(CAPABILITIES) != 58 or len(CAP_BY_ID) != 58:
    raise ValueError('Coverage requires exactly 58 distinct catalog rules')
CATALOG = [rule for path in sorted((ROOT / 'rules').glob('*.json')) for rule in json.loads(path.read_text(encoding='utf-8'))]
if len(CATALOG) != 58 or {rule['id'] for rule in CATALOG} != set(CAP_BY_ID):
    raise ValueError('Coverage capabilities do not match the rule catalog')
if any(CAP_BY_ID[rule['id']]['category'] != rule['category'] or CAP_BY_ID[rule['id']]['detection_mode'] != rule['detection_mode'] for rule in CATALOG):
    raise ValueError('Coverage capability metadata differs from the catalog')

STATES = ('fully_assessed', 'partially_assessed', 'not_assessed', 'not_applicable', 'out_of_scope', 'applicability_unknown')
SCHEMA_VERSION = '2.0'
METHODOLOGY_VERSION = '2.0-conservative-1'

# Counts follow the actual V1 loops, not catalog capability alone.
INPUTS = {'REL-001':'relationships', 'REL-002':'relationships', 'DMA-004':'relationships',
          'DAX-003':'measures', 'DAX-004':'measures', 'DAX-005':'measures',
          'DAX-006':'measures', 'DAX-007':'measures', 'DAX-008':'measures',
          'DMA-003':'columns', 'PERF-001':'visual_pages', 'GOV-001':'measures', 'GOV-003':'measures'}
if set(INPUTS) != {item['rule_id'] for item in CAPABILITIES if item['detector_available']}:
    raise ValueError('Detector execution map does not match the capability registry')


def execution_records(summary, page_visual_counts, findings, parse_errors=0):
    """Record execution of the loops actually reached in a successful analyzer run."""
    counts = dict(summary)
    counts['visual_pages'] = len(page_visual_counts)
    candidates = Counter(f['rule_id'] for f in findings)
    records = []
    for rule_id in sorted(INPUTS):
        kind = INPUTS[rule_id]
        count = counts.get(kind, 0)
        if not isinstance(count, int) or count < 0:
            raise ValueError('Invalid detector input count')
        if candidates[rule_id] and not count:
            raise ValueError('Candidate cannot exist without evaluated inputs')
        if not count:
            outcome = 'input_unavailable'
        elif candidates[rule_id]:
            outcome = 'candidate_detected'
        elif rule_id == 'PERF-001' and parse_errors:
            outcome = 'inconclusive'
        else:
            outcome = 'no_candidate'
        records.append({'detector_id': 'analyzer_v1:' + rule_id, 'rule_id': rule_id,
                        'required_input_type': kind, 'available_input_type': kind if count else None,
                        'evaluated_object_count': count, 'candidate_count': candidates[rule_id],
                        'execution_result': outcome,
                        'source_completeness': 'partial_or_unknown',
                        'parse_error_count': parse_errors if rule_id == 'PERF-001' else 0,
                        'evidence_ids': sorted({e['evidence_id'] for f in findings if f['rule_id'] == rule_id for e in f.get('structured_evidence_v2', [])}),
                        'limitations': 'V1 parses limited static structures; a completed scan does not establish full source or semantic coverage.'})
    return records


def metrics(records):
    if any(item.get('coverage_status') not in STATES for item in records):
        raise ValueError('Invalid coverage status')
    counts = Counter(item['coverage_status'] for item in records)
    total = len(records)
    out = counts['out_of_scope']
    in_scope = total - out
    denominator = in_scope - counts['not_applicable']
    def percent(n):
        # Integer arithmetic, round half up to two decimals; no partial credit.
        return ((n * 10000 * 2 + denominator) // (2 * denominator)) / 100 if denominator else None
    return {'catalog_count': total, 'in_scope_count': in_scope, 'denominator': denominator,
            'counts': {state: counts[state] for state in STATES},
            'strict_percent': percent(counts['fully_assessed']),
            'partial_percent': percent(counts['partially_assessed'])}


def build_coverage(analysis, order, confirmed, review, rejected):
    executions = analysis.get('detector_executions')
    if not isinstance(executions, list) or len(executions) != len(INPUTS):
        raise ValueError('Missing detector execution records')
    by_id = {entry['rule_id']: entry for entry in executions}
    if set(by_id) != set(INPUTS) or len(by_id) != len(executions):
        raise ValueError('Invalid detector execution records')
    decisions = order.get('coverage_scope_decisions', {})
    if not isinstance(decisions, dict) or set(decisions) - set(CAP_BY_ID):
        raise ValueError('Invalid coverage scope decisions')
    candidates = {f['rule_id'] for f in analysis['candidate_findings']}
    confirmed_ids = {f['rule_id'] for f in confirmed}
    rejected_ids = {f['rule_id'] for f in rejected}
    review_ids = {f['rule_id'] for f in review}
    evidence = {}
    for finding in analysis['candidate_findings']:
        evidence.setdefault(finding['rule_id'], set()).update(e['evidence_id'] for e in finding.get('structured_evidence_v2', []))
    result = []
    for rule_id in sorted(CAP_BY_ID):
        capability = CAP_BY_ID[rule_id]
        execution = by_id.get(rule_id)
        choice = decisions.get(rule_id)
        if choice is not None:
            if not isinstance(choice, dict) or choice.get('status') not in ('out_of_scope', 'not_applicable') or not isinstance(choice.get('rationale'), str) or len(choice['rationale'].strip()) < 10:
                raise ValueError('Scope exclusions require an explicit documented rationale')
            status = choice['status']
            rationale = 'Explicit operator decision: ' + minimize(choice['rationale'], 300)
        elif execution is None:
            status = 'not_assessed'
            rationale = 'No implemented static detector ran for this rule.'
        elif execution['execution_result'] in ('input_unavailable', 'failed', 'inconclusive'):
            status = 'applicability_unknown' if execution['execution_result'] == 'input_unavailable' else 'not_assessed'
            rationale = 'Relevant source objects were unavailable or evaluation was inconclusive; applicability is not established.'
        elif execution['execution_result'] in ('candidate_detected', 'no_candidate') and execution['evaluated_object_count'] > 0:
            status = 'partially_assessed'
            rationale = 'A limited static detector ran; full source, expert, business and runtime requirements are not established.'
        else:
            raise ValueError('Invalid detector execution outcome')
        finding_status = ('confirmed_candidate' if rule_id in candidates and rule_id in confirmed_ids else
                          'rejected_candidate' if rule_id in candidates and rule_id in rejected_ids else
                          'review_required' if rule_id in review_ids else
                          'candidate' if rule_id in candidates else
                          'manual_confirmation' if rule_id in confirmed_ids else
                          'manual_rejection' if rule_id in rejected_ids else 'no_candidate_reported')
        record = {'schema_version': SCHEMA_VERSION, 'methodology_version': METHODOLOGY_VERSION,
                  'rule_id': rule_id, 'assessment_category': capability['category'], 'detection_mode': capability['detection_mode'],
                  'package_scope_status': 'explicitly_excluded' if status == 'out_of_scope' else 'in_scope_default',
                  'applicability_status': 'not_applicable_by_operator' if status == 'not_applicable' else 'unknown',
                  'detector_capability': capability['evidence_support_status'],
                  'detector_execution_status': execution['execution_result'] if execution else 'not_implemented',
                  'source_availability': execution['available_input_type'] if execution else None,
                  'source_completeness': execution['source_completeness'] if execution else 'unavailable',
                  'evaluated_object_count': execution['evaluated_object_count'] if execution else 0,
                  'evaluation_status': 'limited_static_evaluation' if status == 'partially_assessed' else 'not_established',
                  'finding_status': finding_status, 'evidence_ids': sorted(evidence.get(rule_id, set())),
                  'operator_verification_status': 'finding_decision_only' if rule_id in confirmed_ids or rule_id in rejected_ids else 'not_recorded',
                  'runtime_evidence_status': 'unavailable', 'business_context_status': 'not_validated',
                  'coverage_status': status, 'coverage_rationale': rationale,
                  'missing_evidence': capability['required_evidence_types'],
                  'limitations': [capability['limitations'], 'Finding confirmation or absence does not establish complete rule coverage.']}
        content = json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        record['coverage_record_id'] = 'cov2_' + hashlib.sha256(content).hexdigest()
        result.append(record)
    categories = []
    for category in CATEGORY_ORDER:
        subset = [record for record in result if record['assessment_category'] == category]
        categories.append({'category': category, **metrics(subset),
                           'limitations': ['Static detection, expert review and business/runtime context may be incomplete.']})
    workload = len(review) + sum(1 for f in confirmed if f.get('confirmation_source') != 'automatic_rule') + len(rejected)
    completed = workload - len(review)
    return {'schema_version': SCHEMA_VERSION, 'methodology_version': METHODOLOGY_VERSION,
            'records': result, 'overall': metrics(result), 'categories': categories,
            'expert_review': {'completed': completed, 'unresolved': len(review), 'manual_workload': workload,
                              'completion_percent': (round(completed * 100 / workload, 2) if workload else None)},
            'detector_capability_counts': dict(sorted(Counter(c['evidence_support_status'] for c in CAPABILITIES).items()))}
