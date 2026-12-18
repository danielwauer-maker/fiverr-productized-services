"""Conservative five-page Basic report rendered from the current assessment."""
from pathlib import Path
import textwrap
import basic_image_report as b
from customer_findings_v2 import customer_finding


def _base(result, title, page):
    im, d = b._new_page()
    # Keep arbitrary project names inside the available header space.
    for i, height in enumerate((30, 45, 65)):
        d.rounded_rectangle((b.M+i*24, 135-height, b.M+17+i*24, 135), 4, fill=b.YELLOW)
    b._txt(d, (b.M+105, 86), ('Power BI Kurzprüfung' if result.get('language') == 'de' else 'Power BI Quick Audit'), b.F['h3'], b.NAVY)
    d.multiline_text((b.M, 155), title, font=b._font(56, True), fill=b.NAVY, spacing=0)
    project = str(result.get('project_name') or ('Power-BI-Projekt' if result.get('language') == 'de' else 'Power BI project'))
    date = str(result.get('report_date') or ('Prüfung' if result.get('language') == 'de' else 'Assessment'))
    b._wrap(d, _break_long_words(project + ' · ' + date), (b.M, 292, b.W-b.M-35, 355),
            b.F['body_b'], b.NAVY, spacing=2, max_lines=2)
    d.rectangle((b.M, 355, b.M+72, 361), fill=b.YELLOW)
    b._txt(d, (b.W-b.M, b.H-48), f'{page:02d}', b.F['small'], b.NAVY, anchor='rs')
    return im, d


def _footer(d, language):
    if language == "en":
        b._footer(d)
        return
    d.line((b.M,b.H-90,b.M+510,b.H-90),fill=b.MUTED,width=1)
    b._txt(d,(b.M,b.H-78),"Erstellt von Daniel Wauer",b.F["label"],b.NAVY)
    b._txt(d,(b.M,b.H-48),"Power BI Prüfung & Optimierung",b.F["small"],b.MUTED)


def _break_long_words(value):
    return ' '.join(piece for word in str(value).split()
                    for piece in textwrap.wrap(word, width=25, break_on_hyphens=False))


def _card(d, y, title, text, height=190):
    b._rr(d, (b.M, y, b.W-b.M, y+height), 20)
    b._fit_title(d, title, (b.M+30,y+22,b.W-b.M-35,y+90), 29, 21, 2)
    line_height = d.textbbox((0, 0), 'Ag', font=b.F['small'])[3] + 4
    lines_that_fit = max(1, min(3, (height - 113) // line_height))
    b._wrap(d, _break_long_words(text), (b.M+30,y+95,b.W-b.M-35,y+height-18), b.F['small'], b.MUTED, spacing=4, max_lines=lines_that_fit)


def _findings(result):
    from report_generator import _sorted_findings, PROFILES
    return _sorted_findings(result)[:PROFILES['basic']['max_priority_findings']]


def render(result, out_dir):
    language = result.get("language", "en")
    if language not in ("en", "de"):
        raise ValueError("Unsupported report language")
    labels_de = {"POWER BI\nQUICK AUDIT":"POWER BI\nKURZPRÜFUNG","EXECUTIVE\nSUMMARY":"ZUSAMMEN-\nFASSUNG","DETAILED\nFINDINGS":"DETAILLIERTE\nFESTSTELLUNGEN","ASSESSMENT\nBOUNDARY":"PRÜFUNGS-\nGRENZEN","PRIORITIZED\nACTION PLAN":"PRIORISIERTER\nMASSNAHMENPLAN","OVERALL HEALTH SCORE":"GESAMTBEWERTUNG","CONFIRMED FINDINGS":"BESTÄTIGTE FESTSTELLUNGEN","OVERALL QUALITY SCORE (WEIGHTED)":"GEWICHTETE GESAMTBEWERTUNG","CATEGORY SCORE POINTS":"KATEGORIEPUNKTE","ASSESSMENT & NEXT STEP":"PRÜFUNG UND NÄCHSTER SCHRITT","STATIC ANALYSIS":"STATISCHE ANALYSE","PERFORMANCE":"LEISTUNG","BUSINESS AND UX":"GESCHÄFT UND UX","SCORES":"BEWERTUNG","Unavailable":"Nicht verfügbar","No confirmed findings":"Keine bestätigten Feststellungen","1  Validate findings":"1  Feststellungen validieren","2  Agree scope":"2  Umfang abstimmen","3  Test changes":"3  Änderungen testen","4  Reassess":"4  Erneut prüfen"}
    labels_de.update({"ASSESSMENT BOUNDARY":"PRÜFUNGSGRENZEN","Static indicators require semantic, business and, where relevant, runtime validation. Unchecked areas are not evidence of quality.":"Statische Hinweise erfordern fachliche, semantische und gegebenenfalls laufzeitbezogene Validierung. Ungeprüfte Bereiche sind kein Qualitätsnachweis.","Points reflect confirmed findings, not complete coverage. Validate semantics, business context and runtime before changes.":"Punkte spiegeln bestätigte Feststellungen wider, keine vollständige Prüfabdeckung. Semantik, Geschäftskontext und Laufzeit vor Änderungen validieren.","This does not establish that the project is free of issues.":"Dies belegt keine Fehlerfreiheit des Projekts.","The assessment uses available project metadata and selected static indicators. It does not establish complete rule coverage.":"Die Prüfung nutzt verfügbare Projektmetadaten und ausgewählte statische Hinweise. Eine vollständige Regelabdeckung ist nicht nachgewiesen.","Query activity, runtime, cardinality and production behavior are not established by static visual counts.":"Statische Visualanzahlen belegen weder Abfrageaktivität noch Laufzeit, Kardinalität oder Produktionsverhalten.","KPI meaning, ownership, business impact, accessibility and user acceptance require additional context.":"KPI-Bedeutung, Verantwortung, Geschäftsauswirkung, Barrierefreiheit und Anwenderakzeptanz erfordern zusätzlichen Kontext.","The overall score is a rule-based assessment score, not proof that all categories have been fully reviewed.":"Die Gesamtbewertung ist regelbasiert und kein Nachweis einer vollständigen Prüfung aller Kategorien.","Review observations and intended semantics with the model owner.":"Beobachtungen und beabsichtigte Semantik mit dem Modellverantwortlichen prüfen.","Confirm priorities, dependencies, exclusions, effort and schedule before implementation.":"Prioritäten, Abhängigkeiten, Ausschlüsse, Aufwand und Zeitplan vor Umsetzung abstimmen.","Compare representative totals, security behavior and relevant runtime measurements.":"Repräsentative Summen, Sicherheitsverhalten und relevante Laufzeitmessungen vergleichen.","Repeat the assessment after changes and document the evidence and remaining limitations.":"Prüfung nach Änderungen wiederholen und Nachweise sowie verbleibende Grenzen dokumentieren.","Data model + relationships":"Datenmodell und Beziehungen","DAX quality":"DAX-Qualität","Power Query":"Power Query","Performance":"Leistung","Dashboard UX":"Dashboard-UX","Business / KPI + governance":"Geschäft / KPI und Governance","Not rated":"Nicht bewertet","Good":"Gut"})
    labels_de.update({"Strong":"Stark","Excellent":"Ausgezeichnet","Needs Improvement":"Verbesserungsbedarf","High Optimization Potential":"Hohes Optimierungspotenzial","Critical":"Kritisch"})
    def tr(label):
        return labels_de.get(label, label) if language == "de" else label
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    names = ['01_basic_cover.png', '02_basic_executive_summary.png',
             '03_basic_detailed_findings.png', '04_basic_dashboard_model_assessment.png',
             '05_basic_prioritized_action_plan.png']
    paths = [out_dir / name for name in names]
    assessment = result.get('assessment', {})
    findings = _findings(result)

    im,d = _base(result, tr('POWER BI\nQUICK AUDIT'), 1)
    b._rr(d, (b.M, 440, b.W-b.M, 730), 24)
    b._txt(d, (b.M+42, 475), tr('OVERALL HEALTH SCORE'), b.F['label'], b.MUTED)
    score = assessment.get('score')
    if isinstance(score, (int, float)) and not isinstance(score, bool) and 0 <= score <= 100:
        b._txt(d, (b.M+42, 530), str(score), b.F['score'], b.NAVY)
        b._txt(d, (b.M+240, 570), '/ 100', b.F['score2'], b.MUTED)
        b._txt(d, (b.M+42, 670), tr(str(assessment.get('band') or 'Not rated')), b.F['body_b'], b.BLUE)
    else:
        b._txt(d, (b.M+42, 555), tr('Unavailable'), b.F['h2'], b.NAVY)
    _card(d, 770, tr('CONFIRMED FINDINGS'), (f'{len(assessment.get("findings", []))} bestätigte Feststellungen im Prüfumfang.' if language == 'de' else f'{len(assessment.get("findings", []))} findings in the assessed scope.'), 190)
    _card(d, 1000, tr('ASSESSMENT BOUNDARY'), tr('Static indicators require semantic, business and, where relevant, runtime validation. Unchecked areas are not evidence of quality.'), 240)
    _footer(d, language); im.save(paths[0], 'PNG', optimize=True)

    im,d = _base(result, tr('EXECUTIVE\nSUMMARY'), 2)
    _card(d, 405, tr('OVERALL QUALITY SCORE (WEIGHTED)'),
          f'{score}/100' if isinstance(score, (int, float)) and not isinstance(score, bool) and 0 <= score <= 100 else tr('Unavailable'), 160)
    b._txt(d, (b.M, 590), tr('CATEGORY SCORE POINTS'), b.F['label'], b.MUTED)
    from report_generator import basic_category_points
    for i, (label, points, maximum) in enumerate(basic_category_points(result, include_maximum=True)):
        y = 635 + i * 85
        b._rr(d, (b.M, y, b.W-b.M, y+70), 14)
        b._txt(d, (b.M+30, y+20), tr(label), b.F['body_b'], b.NAVY)
        b._txt(d, (b.W-b.M-30, y+25), f'{points} / {maximum}' if points != 'Unavailable' else tr(points), b.F['small'], b.NAVY, anchor='rm')
        if points != 'Unavailable' and 0 <= float(points) <= maximum:
            left, right = b.M+30, b.W-b.M-30
            d.rounded_rectangle((left, y+54, right, y+62), 4, fill='#D9E0E7')
            end = left + int((right-left)*float(points)/maximum)
            if end > left:
                d.rounded_rectangle((left, y+54, end, y+62), 4, fill=b.BLUE)
    _card(d, 1170, tr('ASSESSMENT & NEXT STEP'),
          tr('Points reflect confirmed findings, not complete coverage. Validate semantics, business context and runtime before changes.'), 230)
    _footer(d, language); im.save(paths[1], 'PNG', optimize=True)

    im,d = _base(result, tr('DETAILED\nFINDINGS'), 3)
    total = len(assessment.get('findings', []))
    b._txt(d, (b.M, 365), (f'{len(findings)} von {total} Feststellungen. Empfehlungen auch im PDF.' if language == 'de' else f'Showing {len(findings)} of {total} confirmed findings. Recommendations also in PDF.'), b.F['tiny'], b.MUTED)
    if not findings:
        _card(d, 405, tr('No confirmed findings'), tr('This does not establish that the project is free of issues.'), 200)
    for i, f in enumerate(findings):
        title, action = customer_finding(f, language)
        _card(d, 405+i*240, str(f.get('priority', '')) + '  |  ' + title, action, 220)
    _footer(d, language); im.save(paths[2], 'PNG', optimize=True)

    im,d = _base(result, 'DASHBOARD- UND\nMODELLPRÜFUNG' if language == 'de' else 'DASHBOARD &\nMODEL ASSESSMENT', 4)
    analysis = result.get('analysis') or {}
    metadata = analysis.get('metadata') or {}
    summary = analysis.get('summary') or {}
    def count(key):
        value = summary.get(key)
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return str(value)
        value = metadata.get(key)
        return str(len(value)) if isinstance(value, list) else tr('Unavailable')
    for i, (label, key) in enumerate([('Tabellen' if language == 'de' else 'Tables','tables'),('Measures','measures'),('Beziehungen' if language == 'de' else 'Relationships','relationships'),('Visuals','visuals')]):
        x = b.M + (i % 2)*550
        y = 405 + (i // 2)*105
        b._rr(d,(x,y,x+520,y+90),14)
        b._txt(d,(x+18,y+12),label,b.F['small'],b.MUTED)
        b._txt(d,(x+18,y+45),count(key),b.F['body_b'],b.NAVY)
    _card(d, 640, tr('STATIC ANALYSIS'), tr('The assessment uses available project metadata and selected static indicators. It does not establish complete rule coverage.'), 220)
    _card(d, 870, tr('PERFORMANCE'), tr('Query activity, runtime, cardinality and production behavior are not established by static visual counts.'), 220)
    _card(d, 1100, tr('BUSINESS AND UX'), tr('KPI meaning, ownership, business impact, accessibility and user acceptance require additional context.'), 220)
    _card(d, 1330, tr('SCORES'), tr('The overall score is a rule-based assessment score, not proof that all categories have been fully reviewed.'), 220)
    _footer(d, language); im.save(paths[3], 'PNG', optimize=True)

    im,d = _base(result, tr('PRIORITIZED\nACTION PLAN'), 5)
    for i, (title, text) in enumerate([
        (tr('1  Validate findings'), tr('Review observations and intended semantics with the model owner.')),
        (tr('2  Agree scope'), tr('Confirm priorities, dependencies, exclusions, effort and schedule before implementation.')),
        (tr('3  Test changes'), tr('Compare representative totals, security behavior and relevant runtime measurements.')),
        (tr('4  Reassess'), tr('Repeat the assessment after changes and document the evidence and remaining limitations.')),
    ]):
        _card(d, 405+i*280, tr(title), text, 240)
    _footer(d, language); im.save(paths[4], 'PNG', optimize=True)
    return paths
