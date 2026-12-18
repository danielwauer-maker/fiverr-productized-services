"""Conservative, manually curated customer wording for static indicators.

This projection intentionally does not expose internal evidence or generated code.
Unknown rules fall back to an identifier and a request for manual review.
"""

CUSTOMER_FINDINGS = {
    'REL-001': ('Bidirectional filtering indicator', 'Review intended filter paths and compare slicers, totals and security behavior before any change.'),
    'REL-002': ('Many-to-many relationship indicator', 'Review grain, uniqueness and model semantics; consider alternatives only when justified.'),
    'DAX-003': ('Division behavior requires review', 'Check positive, negative, zero and blank denominators and relevant filter contexts before changing the expression.'),
    'DAX-004': ('Single-selection logic requires review', 'Review selection contexts and alternative results before considering a replacement.'),
    'DAX-005': ('Counting semantics require review', 'Determine whether rows or nonblank values should be counted; COUNT and COUNTROWS are not equivalent in general.'),
    'DAX-007': ('Iterator pattern requires review', 'Review the calculation semantics and measure representative runtimes; table cardinality and slowness are not established.'),
    'DMA-003': ('Date indicator requires review', 'Check actual calendar and time-intelligence requirements before considering a date dimension.'),
    'DMA-004': ('Dimension relationship requires review', 'Review hierarchy, grain and totals; the relationship alone does not establish a modeling error.'),
    'PERF-001': ('Static visual count indicator', 'Measure representative report performance; visual query activity and runtime were not measured.'),
    'GOV-003': ('Documentation and ownership require review', 'Check descriptions, ownership and KPI definitions; missing documentation and business criticality were not established.'),
}


def customer_finding(finding):
    """Return vetted text only; never trust an unknown catalog title as evidence."""
    rule_id = str(finding.get('rule_id') or 'Unknown rule')
    return CUSTOMER_FINDINGS.get(rule_id, (
        'Finding requires review',
        'Review the available evidence and relevant business context before deciding whether action is needed.',
    ))
