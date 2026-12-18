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
    b._txt(d, (b.M+105, 86), 'Power BI Quick Audit', b.F['h3'], b.NAVY)
    d.multiline_text((b.M, 155), title, font=b._font(56, True), fill=b.NAVY, spacing=0)
    project = str(result.get('project_name') or 'Power BI project')
    date = str(result.get('report_date') or 'Assessment')
    b._wrap(d, _break_long_words(project + ' · ' + date), (b.M, 292, b.W-b.M-35, 355),
            b.F['body_b'], b.NAVY, spacing=2, max_lines=2)
    d.rectangle((b.M, 355, b.M+72, 361), fill=b.YELLOW)
    b._txt(d, (b.W-b.M, b.H-48), f'{page:02d}', b.F['small'], b.NAVY, anchor='rs')
    return im, d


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
    return b._top_findings(result, 10)


def render(result, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    names = ['01_basic_cover.png', '02_basic_executive_summary.png',
             '03_basic_detailed_findings.png', '04_basic_dashboard_model_assessment.png',
             '05_basic_prioritized_action_plan.png']
    paths = [out_dir / name for name in names]
    assessment = result.get('assessment', {})
    findings = _findings(result)

    im,d = _base(result, 'POWER BI\nQUICK AUDIT', 1)
    b._rr(d, (b.M, 440, b.W-b.M, 730), 24)
    b._txt(d, (b.M+42, 475), 'OVERALL HEALTH SCORE', b.F['label'], b.MUTED)
    score = assessment.get('score')
    if isinstance(score, (int, float)) and not isinstance(score, bool) and 0 <= score <= 100:
        b._txt(d, (b.M+42, 530), str(score), b.F['score'], b.NAVY)
        b._txt(d, (b.M+240, 570), '/ 100', b.F['score2'], b.MUTED)
        b._txt(d, (b.M+42, 670), str(assessment.get('band') or 'Not rated'), b.F['body_b'], b.BLUE)
    else:
        b._txt(d, (b.M+42, 555), 'Unavailable', b.F['h2'], b.NAVY)
    _card(d, 770, 'CONFIRMED FINDINGS', f'{len(assessment.get("findings", []))} findings in the assessed scope.', 190)
    _card(d, 1000, 'ASSESSMENT BOUNDARY', 'Static indicators require semantic, business and, where relevant, runtime validation. Unchecked areas are not evidence of quality.', 240)
    b._footer(d); im.save(paths[0], 'PNG', optimize=True)

    im,d = _base(result, 'EXECUTIVE\nSUMMARY', 2)
    _card(d, 405, 'OVERALL QUALITY SCORE (WEIGHTED)',
          f'{score}/100' if isinstance(score, (int, float)) and not isinstance(score, bool) and 0 <= score <= 100 else 'Unavailable', 160)
    b._txt(d, (b.M, 590), 'CATEGORY SCORE POINTS', b.F['label'], b.MUTED)
    groups = [
        ('Data model + relationships', ('data_model_architecture', 'relationships')),
        ('DAX quality', ('dax_quality',)),
        ('Power Query', ('power_query_transformation',)),
        ('Performance', ('performance',)),
        ('Dashboard UX', ('dashboard_ux_visual_design',)),
        ('Business / KPI + governance', ('business_kpi_alignment', 'maintainability_governance')),
    ]
    categories = assessment.get('category_scores', {})
    for i, (label, keys) in enumerate(groups):
        y = 635 + i * 85
        values = [categories.get(key) for key in keys]
        points = str(sum(values)) if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values) else 'Unavailable'
        b._rr(d, (b.M, y, b.W-b.M, y+70), 14)
        b._txt(d, (b.M+30, y+20), label, b.F['body_b'], b.NAVY)
        b._txt(d, (b.W-b.M-30, y+35), points, b.F['body_b'], b.NAVY, anchor='rm')
    _card(d, 1170, 'ASSESSMENT & NEXT STEP',
          'Points reflect confirmed findings, not complete coverage. Validate semantics, business context and runtime before changes.', 230)
    b._footer(d); im.save(paths[1], 'PNG', optimize=True)

    im,d = _base(result, 'DETAILED\nFINDINGS', 3)
    b._txt(d, (b.M, 365), 'Up to four priority findings are shown; additional findings may not be shown.', b.F['tiny'], b.MUTED)
    if not findings:
        _card(d, 405, 'No confirmed findings', 'This does not establish that the project is free of issues.', 200)
    for i, f in enumerate(findings[:4]):
        title, action = customer_finding(f)
        _card(d, 405+i*300, str(f.get('priority', '')) + '  |  ' + title, action, 270)
    b._footer(d); im.save(paths[2], 'PNG', optimize=True)

    im,d = _base(result, 'ASSESSMENT\nBOUNDARY', 4)
    _card(d, 405, 'STATIC ANALYSIS', 'The assessment uses available project metadata and selected static indicators. It does not establish complete rule coverage.', 220)
    _card(d, 665, 'PERFORMANCE', 'Query activity, runtime, cardinality and production behavior are not established by static visual counts.', 220)
    _card(d, 925, 'BUSINESS AND UX', 'KPI meaning, ownership, business impact, accessibility and user acceptance require additional context.', 220)
    _card(d, 1185, 'SCORES', 'The overall score is a rule-based assessment score, not proof that all categories have been fully reviewed.', 220)
    b._footer(d); im.save(paths[3], 'PNG', optimize=True)

    im,d = _base(result, 'PRIORITIZED\nACTION PLAN', 5)
    for i, (title, text) in enumerate([
        ('1  Validate findings', 'Review observations and intended semantics with the model owner.'),
        ('2  Agree scope', 'Confirm priorities, dependencies, exclusions, effort and schedule before implementation.'),
        ('3  Test changes', 'Compare representative totals, security behavior and relevant runtime measurements.'),
        ('4  Reassess', 'Repeat the assessment after changes and document the evidence and remaining limitations.'),
    ]):
        _card(d, 405+i*280, title, text, 240)
    b._footer(d); im.save(paths[4], 'PNG', optimize=True)
    return paths
