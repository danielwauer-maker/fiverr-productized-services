"""Deterministic internal recommendation candidates; never customer-safe output.

Only confirmed V1 findings are considered. No customer expressions are modified,
and generated validation steps are proposed, never executed by this module.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from evidence_v2 import validate_record

SCHEMA_VERSION = '2.0'
REGISTRY_VERSION = '2.0'
REGISTRY = json.loads((Path(__file__).parent / 'recommendation_registry_v2.json').read_text(encoding='utf-8'))
RULES = {item['rule_id']: item for item in REGISTRY['rules']}
if len(RULES) != len(REGISTRY['rules']):
    raise ValueError('Duplicate recommendation rule')

SAFE_TITLES = {
    'REL-001': 'Review bidirectional filtering',
    'REL-002': 'Review many-to-many relationship semantics',
    'DAX-003': 'Review division behavior',
    'DAX-004': 'Review single-selection logic',
    'DAX-005': 'Review counting semantics',
    'DAX-007': 'Review iterator semantics and measure runtime',
    'DMA-003': 'Review date dimension requirements',
    'DMA-004': 'Review dimension relationship structure',
    'PERF-001': 'Review observed visual count and measure runtime',
    'GOV-003': 'Verify measure documentation and ownership',
}

# Only two unquoted simple measure references and one division operator.
_SIMPLE_DIVISION = re.compile(r'^\s*(\[[A-Za-z_][A-Za-z0-9_ ]*\])\s*/\s*(\[[A-Za-z_][A-Za-z0-9_ ]*\])\s*$')
_SAFE_NAME = re.compile(r'^[A-Za-z_][A-Za-z0-9_ ]{0,79}$')


def _code_example(record):
    expression = record.get('expression_excerpt')
    name = record.get('measure_name')
    if record.get('expression_complete') is not True or not isinstance(expression, str) or not isinstance(name, str):
        return None
    if '[redacted' in expression.lower() or '…' in expression or not _SAFE_NAME.fullmatch(name):
        return None
    match = _SIMPLE_DIVISION.fullmatch(expression)
    if not match:
        return None
    return {'evidence_id': record['evidence_id'], 'before_code': f'{name} = {expression}',
            'proposed_code': f'{name} = DIVIDE({match.group(1)}, {match.group(2)})',
            'code_language': 'DAX', 'code_applicability': 'conditional_not_executed',
            'limitations': 'Validate zero and blank denominators and all relevant contexts; this is not a guaranteed drop-in replacement.'}


def build_recommendation(finding):
    if finding.get('status') != 'confirmed':
        raise ValueError('Recommendations require a confirmed rule')
    rule_id = finding['rule_id']
    template = RULES[rule_id]
    evidence = finding.get('structured_evidence_v2', [])
    if not isinstance(evidence, list):
        raise ValueError('Invalid evidence list')
    by_id = {}
    for item in evidence:
        validate_record(item)
        if item['rule_id'] != rule_id:
            raise ValueError('Evidence belongs to a different rule')
        by_id[item['evidence_id']] = item
    records = [by_id[key] for key in sorted(by_id)]
    objects = []
    for item in records:
        objects.append({key: item.get(key) for key in ('evidence_id', 'object_type', 'object_name',
                       'qualified_object_name', 'table_name', 'measure_name', 'relationship_from',
                       'relationship_to', 'from_cardinality', 'to_cardinality', 'cross_filter_direction', 'active',
                       'report_page_id', 'report_page_name', 'visual_id',
                       'relative_source_path', 'observed_property', 'observed_value')})
    examples = []
    if rule_id == 'DAX-003':
        examples = [example for item in records if (example := _code_example(item)) is not None]
    observations = f'{len(records)} static evidence record(s) available; rule confirmation does not verify each object.' if records else 'No structured object evidence is available; verify the rule and obtain context.'
    if rule_id == 'PERF-001' and records:
        pages = sorted({(str(x.get('report_page_name') or x.get('report_page_id') or 'unknown'), x.get('observed_value')) for x in records}, key=lambda v: (v[0], str(v[1])))
        observations += ' Static page counts: ' + '; '.join(f'{name}: {count if isinstance(count, int) else "unknown"} total visuals' for name, count in pages) + '. Query-generating counts and runtime are unavailable.'
    limitations = sorted({x['evidence_limitations'] for x in records})
    recommendation = {
        'schema_version': SCHEMA_VERSION, 'registry_version': REGISTRY_VERSION, 'rule_id': rule_id,
        'evidence_ids': sorted(by_id), 'recommendation_title': SAFE_TITLES.get(rule_id, 'Conditional review: ' + template['title']),
        'observation_summary': observations, 'affected_objects': objects,
        'technical_rationale': template['technical_rationale'], 'potential_business_impact': template['potential_business_impact'],
        'recommended_action': template['recommended_action'], 'implementation_steps': template['implementation_steps'],
        'prerequisites': template['prerequisites'], 'before_code': None, 'proposed_code': None,
        'code_language': None, 'code_applicability': 'not_applicable' if rule_id != 'DAX-003' else ('conditional_examples_available' if examples else 'unavailable'),
        'code_examples': examples, 'validation_steps': template['validation_steps'],
        'validation_status': 'proposed_not_executed', 'acceptance_criteria': template['acceptance_criteria'],
        'relevant_exceptions': template['relevant_exceptions'], 'implementation_risks': template['implementation_risks'],
        'required_additional_context': template['required_additional_context'],
        'recommendation_status': 'conditional_recommendation' if records else 'insufficient_evidence',
        'evidence_limitations': limitations or ['No static object evidence is available.'],
        'runtime_validation_required': template['runtime_validation_required'], 'operator_review_required': True,
    }
    canonical = json.dumps(recommendation, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    recommendation['recommendation_id'] = 'rec2_' + hashlib.sha256(canonical).hexdigest()
    validate_recommendation(recommendation)
    return recommendation


def validate_recommendation(record):
    required = ('recommendation_id', 'schema_version', 'rule_id', 'recommendation_title', 'observation_summary',
                'technical_rationale', 'potential_business_impact', 'recommended_action', 'validation_steps',
                'recommendation_status', 'evidence_limitations')
    if not isinstance(record, dict) or any(not record.get(key) for key in required):
        raise ValueError('Missing required recommendation field')
    if record['schema_version'] != SCHEMA_VERSION or record['recommendation_status'] not in {'conditional_recommendation', 'insufficient_evidence'}:
        raise ValueError('Invalid recommendation semantics')
    if record.get('validation_status') != 'proposed_not_executed' or record.get('operator_review_required') is not True:
        raise ValueError('Recommendation must require operator review')
    payload = {key: value for key, value in record.items() if key != 'recommendation_id'}
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')).hexdigest()
    if record['recommendation_id'] != 'rec2_' + digest:
        raise ValueError('Recommendation identifier does not match content')
    if any(example.get('evidence_id') not in record['evidence_ids'] for example in record['code_examples']):
        raise ValueError('Code example lacks supporting evidence')
    return True


def build_recommendations(findings):
    return [build_recommendation(f) for f in sorted(findings, key=lambda x: x['rule_id']) if f.get('status') == 'confirmed']
