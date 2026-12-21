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


CUSTOMER_FINDINGS_DE = {
    "REL-001": [
        "Hinweis auf bidirektionale Filterung",
        "Vorgesehene Filterpfade prüfen und Slicer, Summen sowie Sicherheitsverhalten vor Änderungen vergleichen."
    ],
    "REL-002": [
        "Hinweis auf n:m-Beziehung",
        "Granularität, Eindeutigkeit und Modellsemantik prüfen; Alternativen nur bei fachlicher Begründung erwägen."
    ],
    "DAX-003": [
        "Divisionsverhalten prüfen",
        "Positive, negative, nullwertige und leere Nenner sowie relevante Filterkontexte vor Änderungen prüfen."
    ],
    "DAX-004": [
        "Einzelauswahllogik prüfen",
        "Auswahlkontexte und alternative Ergebnisse vor einem möglichen Ersatz prüfen."
    ],
    "DAX-005": [
        "Zählsemantik prüfen",
        "Klären, ob Zeilen oder nichtleere Werte gezählt werden sollen; COUNT und COUNTROWS sind nicht generell gleichwertig."
    ],
    "DAX-007": [
        "Iteratormuster prüfen",
        "Berechnungssemantik prüfen und repräsentative Laufzeiten messen; Tabellenkardinalität und langsame Ausführung sind nicht nachgewiesen."
    ],
    "DMA-003": [
        "Datumshinweis prüfen",
        "Tatsächliche Kalender- und Zeitintelligenzanforderungen vor Einführung einer Datumsdimension prüfen."
    ],
    "DMA-004": [
        "Dimensionsbeziehung prüfen",
        "Hierarchie, Granularität und Summen prüfen; die Beziehung allein belegt keinen Modellierungsfehler."
    ],
    "PERF-001": [
        "Hinweis aus statischer Visualanzahl",
        "Repräsentative Berichtsleistung messen; Abfrageaktivität und Laufzeit der Visuals wurden nicht gemessen."
    ],
    "GOV-003": [
        "Dokumentation und Verantwortlichkeit prüfen",
        "Beschreibungen, Verantwortlichkeiten und KPI-Definitionen prüfen; fehlende Dokumentation und Geschäftskritikalität sind nicht nachgewiesen."
    ]
}

def customer_finding(finding, language="en"):
    """Return vetted text only; never trust an unknown catalog title as evidence."""
    rule_id = str(finding.get('rule_id') or 'Unknown rule')
    if language == "de":
        return tuple(CUSTOMER_FINDINGS_DE.get(rule_id, (
            "Feststellung erfordert Prüfung",
            "Verfügbare Nachweise und relevanten Geschäftskontext prüfen, bevor über Maßnahmen entschieden wird.",
        )))
    if language != "en":
        raise ValueError("Unsupported report language")
    return CUSTOMER_FINDINGS.get(rule_id, (
        'Finding requires review',
        'Review the available evidence and relevant business context before deciding whether action is needed.',
    ))


def customer_objects(finding, language="en", limit=5):
    """Bounded projection of observed identifiers, never raw evidence or expressions."""
    import re
    from evidence_v2 import validate_record, minimize
    rule = finding.get("rule_id")
    if rule not in CUSTOMER_FINDINGS:
        return []
    def safe_name(value):
        return isinstance(value, str) and len(value) <= 100 and bool(
            re.fullmatch(r"[\w .%()&+\-]+", value)) and bool(value.strip()) and minimize(value) == value
    names = set()
    for record in finding.get("structured_evidence_v2") or []:
        if not isinstance(record, dict) or record.get("rule_id") != rule:
            continue
        try:
            validate_record(record)
        except (ValueError, TypeError, KeyError):
            continue
        if rule == "PERF-001":
            page = record.get("report_page_name")
            count = record.get("observed_value")
            if safe_name(page) and type(count) is int and 0 <= count <= 100000:
                names.add(f"{page} ({count} Visuals)" if language == "de" else f"{page} ({count} visuals)")
            continue
        table = record.get("table_name")
        measure = record.get("measure_name")
        if safe_name(table) and safe_name(measure):
            names.add(f"{table}[{measure}]")
    ordered = sorted(names, key=lambda n: (n.casefold(), n))
    shown = ordered[:limit]
    if len(ordered) > limit:
        shown.append(f"+ {len(ordered)-limit} weitere" if language == "de" else f"+ {len(ordered)-limit} more")
    return shown


def customer_validation(finding, recommendations, language="en"):
    """Project reviewed bilingual validation guidance only from a linked recommendation."""
    from recommendation_v2 import validate_recommendation
    rule = finding.get("rule_id")
    matches = [r for r in recommendations if isinstance(r, dict) and r.get("rule_id") == rule]
    if len(matches) != 1:
        return None
    record = matches[0]
    try:
        validate_recommendation(record)
        if set(record["evidence_ids"]) != {e["evidence_id"] for e in finding.get("structured_evidence_v2", [])}:
            return None
    except (ValueError, TypeError, KeyError):
        return None
    guidance = {
        "GOV-003": ("Fachliche Definition, Einheit, Filterbedingungen und Verantwortlichkeit dokumentieren; KPI-Ergebnisse vor und nach der Änderung vergleichen.", "Document business definition, unit, filter conditions and ownership; compare KPI results before and after the change."),
        "PERF-001": ("Repräsentative Interaktionen mit dem Performance Analyzer messen und dokumentieren; Änderungen nur bei nachgewiesenem Bedarf vornehmen.", "Measure and document representative interactions using Performance Analyzer; make changes only when justified by evidence."),
        "DAX-003": ("Ergebnisse bei positiven, negativen, leeren und nullwertigen Nennern sowie in relevanten Filterkontexten vergleichen.", "Compare results for positive, negative, blank and zero denominators in relevant filter contexts."),
        "REL-001": ("Filterpfade, Summen, Slicer und gegebenenfalls Sicherheitsrollen vor und nach Änderungen prüfen.", "Check filter paths, totals, slicers and applicable security roles before and after changes."),
        "REL-002": ("Schlüssel-Eindeutigkeit, Granularität und Summen anhand repräsentativer Daten prüfen.", "Check key uniqueness, grain and totals using representative data."),
    }
    pair = guidance.get(rule)
    return pair[0 if language == "de" else 1] if pair else None
