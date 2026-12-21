"""Deterministic, minimized internal evidence for the existing static detectors.

This is not a customer-safe report representation. Missing metadata is None;
absence must not be interpreted as a negative observation.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import PurePosixPath

SCHEMA_VERSION = '2.0'
REQUIRED = ('schema_version', 'evidence_id', 'rule_id', 'detection_mode', 'evidence_type',
            'evidence_basis', 'detection_rationale', 'evidence_limitations', 'review_requirement')

LIMITATIONS = {
    'REL-001': 'Bidirectional filtering is metadata, not proof of an incorrect relationship; validate intended filtering and exceptions.',
    'REL-002': 'Many-to-many cardinality alone does not establish an error; validate model semantics and intended grain.',
    'DAX-003': 'The operator is a static indicator; denominator guarantees and zero/blank behavior require semantic review.',
    'DAX-004': 'Pattern presence does not establish equivalent behavior for all selection contexts.',
    'DAX-005': 'COUNT and COUNTROWS are not universally equivalent; confirm blanks, types and counting intent.',
    'DAX-006': 'Zero and BLANK may have different intended business meanings; confirm requirements.',
    'DAX-007': 'An iterator is not evidence of slow execution or high cardinality; runtime timings and row counts are unavailable.',
    'DAX-008': 'A repeated IF token is a heuristic; actual nesting and duplicated branches are not verified.',
    'DMA-003': 'A date-like column and no date-named table do not prove a missing business requirement or a missing marked date table.',
    'DMA-004': 'A dimension-to-dimension relationship alone does not establish excessive snowflaking or measured performance impact.',
    'PERF-001': 'Static visual count is not measured slowness; query-generating visuals, durations and resource use are not measured.',
    'GOV-001': 'A naming pattern does not by itself establish poor governance or business meaning.',
    'GOV-003': 'The detector observes preceding TMDL description comments; unobserved descriptions and business criticality require expert verification.',
}

# Mask all DAX string literals rather than attempting to identify every secret.
_LITERAL = re.compile(r'"(?:""|[^"\n])*"')
_SECRET = re.compile(r'(?i)\b(password|pwd|token|api[_-]?key|secret|authorization|connectionstring)\s*[:=]\s*[^,;)}]+')
_BEARER = re.compile(r'(?i)\bbearer\s+[^\s,;)}]+')
_PATH = re.compile(r'(?<![A-Za-z0-9])(?:[A-Za-z]:[\\/]|/(?!\s|$))(?:[^\s,;)]*[\\/])*[^\s,;)]*')
_EMAIL = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b')


def minimize(value, limit=240):
    if value is None:
        return None
    text = str(value).replace('\r', ' ').replace('\n', ' ')
    text = _LITERAL.sub('"[redacted]"', text)
    text = _SECRET.sub(lambda m: m.group(1) + '=[redacted]', text)
    text = _BEARER.sub('Bearer [redacted]', text)
    text = _EMAIL.sub('[redacted-email]', text)
    text = _PATH.sub('[redacted-path]', text)
    return text[:limit] + ('…' if len(text) > limit else '')


def relative_path(value):
    if not value:
        return None
    raw = str(value).replace('\\', '/')
    path = PurePosixPath(raw)
    if path.is_absolute() or '..' in path.parts or re.match(r'^[A-Za-z]:', raw):
        return None
    return minimize(path.as_posix())


def make_record(rule_id, mode, evidence_type, *, rationale, limitation, **fields):
    if mode not in {'automatic', 'hybrid', 'manual'} or not rule_id or not evidence_type:
        raise ValueError('Invalid evidence identity')
    result = {'schema_version': SCHEMA_VERSION, 'rule_id': rule_id, 'detection_mode': mode,
              'evidence_type': evidence_type,
              'evidence_basis': 'static_heuristic' if evidence_type == 'date_column_indicator' else 'direct_metadata',
              'detection_basis': 'static_heuristic',
              'detection_rationale': minimize(rationale), 'evidence_limitations': minimize(limitation, 500),
              'review_requirement': 'automatic_confirmation_eligible' if mode == 'automatic' else 'expert_confirmation_required',
              'required_additional_context': 'Validate semantics, business context and runtime evidence where relevant.',
              'metadata_state': 'unknown_when_null', 'relative_source_path': None,
              'object_type': None, 'object_name': None, 'qualified_object_name': None}
    for key, value in fields.items():
        if key == 'relative_source_path':
            result[key] = relative_path(value)
        elif isinstance(value, (str, type(None))):
            result[key] = minimize(value)
        elif isinstance(value, (int, float, bool)):
            result[key] = value
        else:
            raise ValueError('Evidence fields must be scalar')
    result['availability'] = {
        'object_name': 'known' if result.get('object_name') is not None else 'unknown',
        'relative_source_path': 'known' if result.get('relative_source_path') is not None else 'unknown',
        'source_location': ('known' if result.get('source_location') is not None else 'unknown') if 'source_location' in result else 'not_applicable',
        'runtime_evidence': 'unavailable',
    }
    canonical = json.dumps(result, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    result['evidence_id'] = 'ev2_' + hashlib.sha256(canonical.encode('utf-8')).hexdigest()
    validate_record(result)
    return result


def validate_record(record):
    if not isinstance(record, dict) or any(not record.get(key) for key in REQUIRED):
        raise ValueError('Missing required evidence field')
    if record['schema_version'] != SCHEMA_VERSION or not re.fullmatch(r'ev2_[0-9a-f]{64}', record['evidence_id']):
        raise ValueError('Invalid evidence version or identifier')
    if record['detection_mode'] not in {'automatic', 'hybrid', 'manual'} or record['evidence_basis'] not in {'direct_metadata', 'static_heuristic'} or record.get('detection_basis') != 'static_heuristic':
        raise ValueError('Invalid evidence semantics')
    source = record.get('relative_source_path')
    if source is not None and (not isinstance(source, str) or relative_path(source) != source):
        raise ValueError('Invalid relative evidence path')
    availability = record.get('availability')
    if not isinstance(availability, dict) or any(value not in {'known', 'unknown', 'unavailable', 'not_applicable'} for value in availability.values()):
        raise ValueError('Invalid availability state')
    content = {key: value for key, value in record.items() if key != 'evidence_id'}
    encoded = json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    if record['evidence_id'] != 'ev2_' + hashlib.sha256(encoded).hexdigest():
        raise ValueError('Evidence identifier does not match content')
    return True


def build_records(finding, measures, relationships, columns, visuals, pages):
    rid, mode = finding['rule_id'], finding['detection_mode']
    evidence = finding.get('evidence') or {}
    limit = LIMITATIONS.get(rid, 'Static evidence requires expert validation; runtime and business context are unavailable.')
    records = []
    def add(kind, rationale, **kwargs):
        records.append(make_record(rid, mode, kind, rationale=rationale, limitation=limit, **kwargs))
    if rid.startswith('DAX-'):
        for measure in measures:
            if measure['name'] == evidence.get('measure') and measure['expression'] == evidence.get('expression'):
                observed = {'DAX-003': '/', 'DAX-004': 'HASONEVALUE and VALUES', 'DAX-005': 'COUNT',
                            'DAX-006': 'COALESCE or IF/ISBLANK', 'DAX-007': 'iterator function',
                            'DAX-008': 'repeated IF'}.get(rid)
                add('dax_expression', 'A static expression pattern was observed; it is not a measured runtime result.',
                    object_type='measure', object_name=measure['name'], table_name=measure['table'] if measure.get('table_declared') else None,
                    measure_name=measure['name'], qualified_object_name=f"{measure['table']}[{measure['name']}]" if measure.get('table_declared') else None,
                    expression_excerpt=measure['expression'], expression_complete=measure.get('expression_complete', False), observed_property='pattern', observed_value=observed,
                    relative_source_path=measure.get('source_path'), source_location=measure.get('source_line'))
    elif rid in {'REL-001', 'REL-002', 'DMA-004'}:
        for rel in relationships:
            if (rid.startswith('REL-') and rel == evidence.get('relationship')) or (rid == 'DMA-004' and rel['name'] in evidence.get('dimension_to_dimension_relationships', [])):
                def endpoint(value):
                    return value.split('.', 1) if isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_]+\.[A-Za-z0-9_]+', value) else (None, None)
                from_table, from_column = endpoint(rel.get('fromColumn'))
                to_table, to_column = endpoint(rel.get('toColumn'))
                add('relationship_metadata', 'Relationship properties were observed in the static model definition.',
                    object_type='relationship', object_name=rel['name'], relationship_from=rel.get('fromColumn'),
                    relationship_to=rel.get('toColumn'), from_table=from_table, from_column=from_column,
                    to_table=to_table, to_column=to_column, from_cardinality=rel.get('fromCardinality'),
                    to_cardinality=rel.get('toCardinality'), cross_filter_direction=rel.get('crossFilteringBehavior'),
                    active=rel.get('isActive'), relative_source_path=rel.get('source_path'), source_location=rel.get('source_line'))
    elif rid == 'DMA-003':
        for col in columns:
            if f"{col['table']}.{col['name']}" in evidence.get('date_columns', []):
                add('date_column_indicator', 'A date-named column was found without a date-named table.',
                    object_type='column', object_name=col['name'], table_name=col['table'] if col.get('table_declared') else None,
                    qualified_object_name=f"{col['table']}[{col['name']}]" if col.get('table_declared') else None, relative_source_path=col.get('source_path'),
                    observed_property='date_named_table_detected', observed_value=False)
    elif rid == 'PERF-001':
        for visual in visuals:
            if visual.get('page') == evidence.get('page'):
                page = next((p for p in pages if p['folder'] == visual['page']), {})
                add('visual_metadata', 'Visual metadata was counted on this page; no performance was measured.',
                    object_type='visual', object_name=visual.get('id'), report_page_id=page.get('id'),
                    report_page_name=page.get('name'), visual_id=visual.get('id'), visual_type=visual.get('visualType'),
                    relative_source_path=visual.get('path'), observed_property='total_visual_count',
                    observed_value=evidence.get('visual_count'), query_generating_visual_count=None)
    elif rid in {'GOV-001', 'GOV-003'}:
        for measure in measures:
            if (rid == 'GOV-003' and measure.get('description_status') != 'present') or measure['name'] in evidence.get('suspicious_measure_names', []):
                add('measure_metadata', 'A measure was observed; the existing detector does not establish business criticality.',
                    object_type='measure', object_name=measure['name'], table_name=measure['table'] if measure.get('table_declared') else None,
                    measure_name=measure['name'], qualified_object_name=f"{measure['table']}[{measure['name']}]" if measure.get('table_declared') else None,
                    relative_source_path=measure.get('source_path'), source_location=measure.get('source_line'),
                    observed_property='description_status', observed_value=None)
    unique = {item['evidence_id']: item for item in records}
    return [unique[key] for key in sorted(unique)]
