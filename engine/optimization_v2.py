"""Internal conditional V1 score scenarios; never evidence of implementation."""
from __future__ import annotations

import hashlib
import json
from evaluate import ENGINE, RULES, evaluate

SCHEMA_VERSION = '2.0'
METHODOLOGY_VERSION = '2.0-v1-reevaluation-2'
QUICK_WIN_DEFINITION = 'Business impact medium/high AND effort low AND severity not low.'


def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def _validated_inputs(assessment):
    review = assessment.get('optimization_review')
    if not isinstance(review, dict) or review.get('unresolved_rule_ids') != []:
        raise ValueError('Completed expert review is required for a score scenario')
    findings = assessment.get('findings')
    if not isinstance(findings, list):
        raise ValueError('Missing confirmed findings')
    by_id = {}
    for finding in findings:
        rule = finding.get('rule_id')
        if rule not in RULES or finding.get('status') != 'confirmed' or rule in by_id:
            raise ValueError('Invalid or duplicate confirmed finding')
        by_id[rule] = finding
    baseline = evaluate(list(by_id.values()))
    for key in ('score', 'band', 'category_scores'):
        if baseline[key] != assessment.get(key):
            raise ValueError('Assessment score is inconsistent with V1 evaluator')
    for item in baseline['findings']:
        source = by_id[item['rule_id']]
        if any(source.get(key) != item[key] for key in ('priority', 'severity', 'impact', 'effort', 'category', 'score_deduction')):
            raise ValueError('Finding classification is inconsistent with V1 evaluator')
    coverage = assessment.get('coverage_v2')
    recommendations = assessment.get('recommendations_v2')
    if not isinstance(coverage, dict) or not isinstance(recommendations, list):
        raise ValueError('Missing coverage or recommendations')
    recs = {item['rule_id']: item for item in recommendations}
    if len(recs) != len(recommendations) or set(recs) != set(by_id):
        raise ValueError('Recommendations do not match confirmed findings')
    from recommendation_v2 import validate_recommendation
    for rule, rec in recs.items():
        validate_recommendation(rec)
        evidence_ids = sorted({item['evidence_id'] for item in by_id[rule].get('structured_evidence_v2', [])})
        if rec['evidence_ids'] != evidence_ids:
            raise ValueError('Recommendation evidence does not match finding')
    overall = coverage.get('overall', {})
    if not isinstance(overall.get('counts'), dict):
        raise ValueError('Missing coverage summary')
    from coverage_v2 import metrics
    records = coverage.get('records')
    if not isinstance(records, list) or len(records) != len(RULES) or {item.get('rule_id') for item in records} != set(RULES):
        raise ValueError('Coverage does not match the rule catalog')
    for record in records:
        payload = {key: value for key, value in record.items() if key != 'coverage_record_id'}
        if record.get('coverage_record_id') != 'cov2_' + _hash(payload):
            raise ValueError('Invalid coverage record identifier')
    if metrics(records) != overall:
        raise ValueError('Coverage counts are inconsistent')
    snapshot = {key: overall[key] for key in ('catalog_count', 'in_scope_count', 'denominator', 'counts', 'strict_percent', 'partial_percent')}
    identity = {'schema_version': SCHEMA_VERSION, 'methodology_version': METHODOLOGY_VERSION,
                'score': baseline['score'], 'band': baseline['band'], 'categories': baseline['category_scores'],
                'findings': [{'rule_id': rule, 'priority': by_id[rule]['priority'], 'severity': by_id[rule]['severity'],
                              'impact': by_id[rule]['impact'], 'effort': by_id[rule]['effort'],
                              'deduction': by_id[rule]['score_deduction'],
                              'recommendation_id': recs[rule]['recommendation_id'],
                              'evidence_ids': recs[rule]['evidence_ids']} for rule in sorted(by_id)],
                'coverage': snapshot, 'coverage_methodology': coverage.get('methodology_version'),
                'coverage_record_ids': sorted(item['coverage_record_id'] for item in records)}
    return by_id, baseline, recs, snapshot, 'base2_' + _hash(identity)


def simulate(assessment, selected_rule_ids, scenario_type='custom', title='Custom selection'):
    """Side-effect-free reevaluation of an explicit subset of confirmed rule IDs."""
    if scenario_type not in {'custom', 'no_changes', 'quick_wins', 'p1', 'p1_p2', 'all_confirmed'} or not isinstance(title, str) or not title:
        raise ValueError('Invalid scenario identity')
    by_id, baseline, recs, coverage, baseline_id = _validated_inputs(assessment)
    if not isinstance(selected_rule_ids, (list, tuple)) or any(not isinstance(x, str) for x in selected_rule_ids):
        raise ValueError('Selected rule IDs must be a list of strings')
    selected = sorted(set(selected_rule_ids))
    if set(selected) - set(by_id):
        raise ValueError('Selected rules must be confirmed findings')
    remaining = sorted(set(by_id) - set(selected))
    target = evaluate([by_id[rule] for rule in remaining])
    gain = target['score'] - baseline['score']
    if not 0 <= gain <= 100 or not 0 <= target['score'] <= 100:
        raise ValueError('Invalid scenario result')
    categories = [{'category': category, 'baseline': baseline['category_scores'][category],
                   'conditional': target['category_scores'][category],
                   'change': target['category_scores'][category] - baseline['category_scores'][category]}
                  for category in ENGINE['score']['category_weights']]
    result = {'schema_version': SCHEMA_VERSION, 'methodology_version': METHODOLOGY_VERSION,
              'scenario_type': scenario_type, 'scenario_title': title, 'baseline_assessment_identifier': baseline_id,
              'baseline_health_score': baseline['score'], 'baseline_classification': baseline['band'],
              'baseline_category_scores': baseline['category_scores'], 'selected_rule_ids': selected,
              'unresolved_rule_ids': [],
              'selected_recommendation_ids': sorted(recs[rule]['recommendation_id'] for rule in selected),
              'selected_evidence_ids': sorted({eid for rule in selected for eid in recs[rule]['evidence_ids']}),
              'assumed_resolved_findings': selected, 'remaining_confirmed_findings': remaining,
              'nominal_selected_deductions': sum(RULES[rule]['score_deduction'] for rule in selected),
              'conditional_recoverable_points': gain, 'conditional_target_score': target['score'],
              'conditional_target_classification': target['band'], 'conditional_category_scores': target['category_scores'],
              'category_score_changes': categories,
              'required_prerequisites': sorted({text for rule in selected for text in recs[rule]['prerequisites']}),
              'relevant_exceptions': sorted({text for rule in selected for text in recs[rule]['relevant_exceptions']}),
              'implementation_risks': sorted({text for rule in selected for text in recs[rule]['implementation_risks']}),
              'validation_steps': sorted({text for rule in selected for text in recs[rule]['validation_steps']}),
              'implementation_dependencies': {'status': 'unknown', 'items': []},
              'evidence_limitations': sorted({text for rule in selected for text in recs[rule]['evidence_limitations']}),
              'assessment_coverage_snapshot': coverage,
              'scenario_status': 'conditional_not_a_prediction', 'validation_status': 'not_validated',
              'validated_score': None, 'validated_score_change': None,
              'runtime_improvement_status': 'unavailable', 'business_impact_status': 'unavailable',
              'operator_review_required': True,
              'interpretation': 'Arithmetic only; no implementation or runtime improvement is verified. Full score does not establish full coverage.'}
    result['scenario_id'] = 'scenario2_' + _hash(result)
    validate_scenario(result, assessment)
    return result


def validate_scenario(scenario, assessment=None):
    if not isinstance(scenario, dict) or scenario.get('schema_version') != SCHEMA_VERSION or scenario.get('methodology_version') != METHODOLOGY_VERSION:
        raise ValueError('Invalid scenario version')
    required = {'scenario_id', 'scenario_type', 'scenario_title', 'baseline_assessment_identifier',
                'baseline_health_score', 'baseline_classification', 'baseline_category_scores',
                'selected_rule_ids', 'remaining_confirmed_findings', 'selected_recommendation_ids',
                'selected_evidence_ids', 'nominal_selected_deductions', 'conditional_recoverable_points',
                'conditional_target_score', 'conditional_target_classification', 'conditional_category_scores',
                'category_score_changes', 'assessment_coverage_snapshot', 'validated_score', 'validated_score_change'}
    if not required.issubset(scenario):
        raise ValueError('Scenario is incomplete')
    if scenario['scenario_type'] not in {'custom', 'no_changes', 'quick_wins', 'p1', 'p1_p2', 'all_confirmed'} or scenario.get('unresolved_rule_ids') != []:
        raise ValueError('Invalid scenario identity or unresolved review')
    content = {key: value for key, value in scenario.items() if key != 'scenario_id'}
    if scenario.get('scenario_id') != 'scenario2_' + _hash(content):
        raise ValueError('Scenario identifier does not match content')
    if scenario.get('scenario_status') != 'conditional_not_a_prediction' or scenario.get('validation_status') != 'not_validated':
        raise ValueError('Invalid scenario status')
    if scenario.get('validated_score') is not None or scenario.get('validated_score_change') is not None:
        raise ValueError('Scenario cannot claim a validated result')
    if scenario.get('operator_review_required') is not True or scenario.get('runtime_improvement_status') != 'unavailable' or scenario.get('business_impact_status') != 'unavailable':
        raise ValueError('Scenario must disclose unavailable outcomes')
    selected, remaining = scenario['selected_rule_ids'], scenario['remaining_confirmed_findings']
    if not isinstance(selected, list) or not isinstance(remaining, list) or selected != sorted(set(selected)) or remaining != sorted(set(remaining)) or set(selected) & set(remaining) or (set(selected) | set(remaining)) - set(RULES):
        raise ValueError('Invalid selected or remaining rules')
    if scenario['nominal_selected_deductions'] != sum(RULES[rule]['score_deduction'] for rule in selected):
        raise ValueError('Invalid nominal deductions')
    weights = ENGINE['score']['category_weights']
    baseline, target = scenario['baseline_category_scores'], scenario['conditional_category_scores']
    if set(baseline) != set(weights) or set(target) != set(weights):
        raise ValueError('Invalid category set')
    if any(not isinstance(baseline[key], int) or not isinstance(target[key], int) or not 0 <= baseline[key] <= target[key] <= weights[key] for key in weights):
        raise ValueError('Invalid category values')
    if sum(baseline.values()) != scenario['baseline_health_score'] or sum(target.values()) != scenario['conditional_target_score']:
        raise ValueError('Invalid category totals')
    expected_changes = [{'category': key, 'baseline': baseline[key], 'conditional': target[key], 'change': target[key] - baseline[key]} for key in weights]
    if scenario['category_score_changes'] != expected_changes:
        raise ValueError('Invalid category changes')
    for score_key, band_key in (('baseline_health_score', 'baseline_classification'), ('conditional_target_score', 'conditional_target_classification')):
        band = next((item['label'] for item in ENGINE['score']['bands'] if item['min'] <= scenario[score_key] <= item['max']), None)
        if band is None or scenario[band_key] != band:
            raise ValueError('Invalid score classification')
    if scenario['conditional_target_score'] - scenario['baseline_health_score'] != scenario['conditional_recoverable_points']:
        raise ValueError('Inconsistent score delta')
    if assessment is not None:
        by_id, original, recs, coverage, baseline_id = _validated_inputs(assessment)
        if set(selected) | set(remaining) != set(by_id) or scenario['baseline_assessment_identifier'] != baseline_id:
            raise ValueError('Scenario does not match the baseline')
        actual = evaluate([by_id[rule] for rule in remaining])
        if (scenario['baseline_health_score'] != original['score'] or scenario['baseline_category_scores'] != original['category_scores']
                or scenario['conditional_target_score'] != actual['score'] or scenario['conditional_category_scores'] != actual['category_scores']
                or scenario['assessment_coverage_snapshot'] != coverage):
            raise ValueError('Scenario differs from authoritative evaluation')
        if (scenario['selected_recommendation_ids'] != sorted(recs[rule]['recommendation_id'] for rule in selected)
                or scenario['selected_evidence_ids'] != sorted({eid for rule in selected for eid in recs[rule]['evidence_ids']})):
            raise ValueError('Scenario references do not match selected findings')
    return True


def build_potential(assessment, unresolved_rule_ids):
    """Create fixed scenario summaries, suppressing provisional numeric outcomes."""
    unresolved = sorted(set(unresolved_rule_ids))
    if unresolved:
        return {'schema_version': SCHEMA_VERSION, 'methodology_version': METHODOLOGY_VERSION,
                'status': 'review_required', 'unresolved_rule_ids': unresolved,
                'scenarios': [], 'finding_potential': [], 'validated_score': None, 'validated_score_change': None}
    if ENGINE['classification']['quick_win_definition'] != QUICK_WIN_DEFINITION:
        raise ValueError('Unknown quick-win methodology')
    by_id, baseline, recs, coverage, _ = _validated_inputs(assessment)
    ids = sorted(by_id)
    quick = [rule for rule in ids if by_id[rule]['impact'] in ('medium', 'high') and by_id[rule]['effort'] == 'low' and by_id[rule]['severity'] != 'low']
    p1 = [rule for rule in ids if by_id[rule]['priority'] == 'P1']
    p12 = [rule for rule in ids if by_id[rule]['priority'] in ('P1', 'P2')]
    specs = [('no_changes', 'No changes', []), ('quick_wins', 'Quick wins', quick),
             ('p1', 'Critical priorities (P1)', p1), ('p1_p2', 'Highest and high priorities (P1/P2)', p12),
             ('all_confirmed', 'Theoretical known-finding resolution ceiling', ids)]
    scenarios = [simulate(assessment, selected, kind, title) for kind, title, selected in specs]
    details = []
    for rule in ids:
        marginal = simulate(assessment, [rule])
        rec = recs[rule]
        details.append({'rule_id': rule, 'priority': by_id[rule]['priority'], 'category': by_id[rule]['category'],
                        'nominal_deduction': RULES[rule]['score_deduction'],
                        'individual_marginal_gain': marginal['conditional_recoverable_points'],
                        'recommendation_ids': [rec['recommendation_id']], 'evidence_ids': rec['evidence_ids'],
                        'affected_objects': rec['affected_objects'], 'prerequisites': rec['prerequisites'],
                        'validation_steps': rec['validation_steps'], 'evidence_limitations': rec['evidence_limitations']})
    return {'schema_version': SCHEMA_VERSION, 'methodology_version': METHODOLOGY_VERSION,
            'status': 'conditional_scenarios_available', 'unresolved_rule_ids': [],
            'scenarios': scenarios, 'finding_potential': details,
            'validated_score': None, 'validated_score_change': None}
