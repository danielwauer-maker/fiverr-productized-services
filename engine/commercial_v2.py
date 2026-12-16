"""Internal, side-effect-free commercial work package candidates (C.5.1)."""
from copy import deepcopy
from optimization_v2 import simulate, _hash

VERSION = '2.0-work-packages-1'


def build_work_plan(assessment, selected_rule_ids):
    """Recompute scope from the current assessment, never from client totals."""
    scenario = simulate(assessment, selected_rule_ids)
    selected = scenario['selected_rule_ids']
    findings = {f['rule_id']: f for f in assessment['findings']}
    recs = {r['rule_id']: r for r in assessment['recommendations_v2']}
    packages = []
    for rule in sorted(selected, key=lambda rid: (findings[rid]['priority'], rid)):
        rec = recs[rule]
        item = {
            'methodology_version': VERSION,
            'baseline_assessment_identifier': scenario['baseline_assessment_identifier'],
            'rule_ids': [rule],
            'priority': findings[rule]['priority'],
            'title': rec['recommendation_title'],
            'recommendation_ids': [rec['recommendation_id']],
            'evidence_ids': rec['evidence_ids'],
            'affected_objects': rec['affected_objects'],
            'technical_objective': rec['recommended_action'],
            'implementation_steps': rec['implementation_steps'],
            'prerequisites': rec['prerequisites'],
            'required_context': rec['required_additional_context'],
            'risks': rec['implementation_risks'],
            'exceptions': rec['relevant_exceptions'],
            'validation_steps': rec['validation_steps'],
            'acceptance_criteria': rec['acceptance_criteria'],
            'runtime_validation_required': rec['runtime_validation_required'],
            'evidence_limitations': rec['evidence_limitations'],
            'dependencies': {'status': 'unknown', 'items': []},
            'grouping_rationale': 'One candidate per confirmed rule; shared work across rules requires operator reconciliation.',
            'estimate': {'status': 'unavailable', 'minimum_hours': None, 'maximum_hours': None},
            'operator_review_required': True,
        }
        item['work_package_id'] = 'work2_' + _hash(item)
        packages.append(item)
    plan = {
        'methodology_version': VERSION,
        'baseline_assessment_identifier': scenario['baseline_assessment_identifier'],
        'source_scenario_id': scenario['scenario_id'],
        'selected_rule_ids': selected,
        'conditional_target_score': scenario['conditional_target_score'],
        'conditional_recoverable_points': scenario['conditional_recoverable_points'],
        'coverage_snapshot': scenario['assessment_coverage_snapshot'],
        'work_packages': packages,
        'implementation_phases': ['Verify prerequisites and scope', 'Implement agreed changes', 'Perform semantic regression and required runtime checks', 'Obtain business acceptance and hand over'],
        'exclusions': ['Unselected findings', 'Unagreed implementation', 'Guaranteed score or performance improvement'],
        'revalidation': {'status': 'optional_not_purchased', 'activities': ['Reassess selected findings', 'Compare semantic results and available runtime evidence', 'Recalculate actual score and coverage']},
        'estimation_status': 'unavailable',
        'pricing_status': 'unavailable',
        'draft_offer_status': 'not_prepared',
        'operator_review_required': True,
        'disclosure_status': 'internal_only',
        'limitations': ['Conditional arithmetic, not a measured outcome.', 'Work packages are candidates; reconcile overlaps before estimating.', 'No implementation or commercial approval is implied.'],
    }
    plan['commercial_plan_id'] = 'plan2_' + _hash(plan)
    return deepcopy(plan)
