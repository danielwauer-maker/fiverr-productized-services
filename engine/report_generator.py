#!/usr/bin/env python3
"""Generate package-specific customer deliverables from a processed assessment."""
from __future__ import annotations

from pathlib import Path
from html import escape
import json, math
from customer_findings_v2 import customer_finding, customer_objects

HERE = Path(__file__).resolve().parent
PROFILES = json.loads((HERE / "package_profiles.json").read_text(encoding="utf-8"))

CATEGORY_LABELS = {
    "data_model_architecture": "Data Model Architecture",
    "relationships": "Relationships",
    "dax_quality": "DAX Quality",
    "power_query_transformation": "Power Query / Transformation",
    "performance": "Performance",
    "dashboard_ux_visual_design": "Dashboard UX & Visual Design",
    "business_kpi_alignment": "Business & KPI Alignment",
    "maintainability_governance": "Maintainability & Governance",
}
PRIORITY_ORDER = {"P1": 1, "P2": 2, "P3": 3, "P4": 4}
SEVERITY_ORDER = {"critical": 1, "high": 2, "medium": 3, "low": 4}


def basic_category_points(result, include_maximum=False):
    """Project weighted points without inferring coverage from missing values."""
    groups = [
        ("Data model + relationships", ("data_model_architecture", "relationships")),
        ("DAX quality", ("dax_quality",)),
        ("Power Query", ("power_query_transformation",)),
        ("Performance", ("performance",)),
        ("Dashboard UX", ("dashboard_ux_visual_design",)),
        ("Business / KPI + governance", ("business_kpi_alignment", "maintainability_governance")),
    ]
    categories = result["assessment"].get("category_scores", {})
    weights = json.loads((HERE / "assessment-engine-v1.json").read_text(encoding="utf-8"))["score"]["category_weights"]
    rows = []
    for label, keys in groups:
        values = [categories.get(key) for key in keys]
        valid = all(isinstance(v, (int, float)) and not isinstance(v, bool)
                    and math.isfinite(v) and 0 <= v <= weights[key]
                    for key, v in zip(keys, values))
        maximum = sum(weights[key] for key in keys)
        points = str(sum(values)) if valid else "Unavailable"
        rows.append((label, points, maximum) if include_maximum else (label, points))
    return rows


def _sorted_findings(result):
    return sorted(
        result["assessment"].get("findings", []),
        key=lambda f: (PRIORITY_ORDER.get(f.get("priority"), 9), SEVERITY_ORDER.get(f.get("severity"), 9), f.get("title", "")),
    )


def _recommendation(finding):
    return customer_finding(finding)[1]


def _effort_hours(findings):
    bands = {"low": (0.5, 1.5), "medium": (1.5, 4.0), "high": (4.0, 8.0)}
    low = high = 0.0
    for f in findings:
        lo, hi = bands.get(f.get("effort", "medium"), bands["medium"])
        if f.get("priority") == "P1":
            hi *= 1.2
        low += lo
        high += hi
    return max(1.0, low), max(2.0, high)


def _round50(value):
    return int(math.ceil(value / 50.0) * 50)


def build_optimization_offer(result):
    language = report_language(result)
    findings = _sorted_findings(result)
    profile = PROFILES[result["package"]]
    low_h, high_h = _effort_hours(findings)
    hourly = 95
    low_price = max(250, _round50(low_h * hourly))
    high_price = max(low_price + 100, _round50(high_h * hourly))
    top = findings[:5]
    bullets = "\n".join(f"- {f.get('priority', 'P?')}: {f.get('title')}" for f in top) or "- No remediation scope has been confirmed yet."
    bullets_de = "\n".join(f"- {f.get('priority', 'P?')}: {customer_finding(f, language)[0]}" for f in top) or "- Noch kein Maßnahmenumfang bestätigt."
    offer_de = f"""Power BI Optimierung – individuelles Angebot

Vorgeschlagener Umfang:
{bullets_de}

Geschätzter Aufwand: {low_h:.1f}–{high_h:.1f} Stunden
Unverbindlicher Preisrahmen: ${low_price}–${high_price}

Der endgültige Preis setzt eine Umfangsprüfung voraus. Die Umsetzung ist nicht Teil der Prüfung.
"""
    return {
        "estimated_hours_low": round(low_h, 1),
        "estimated_hours_high": round(high_h, 1),
        "suggested_price_low_usd": low_price,
        "suggested_price_high_usd": high_price,
        "text": offer_de if language == "de" else f"""Power BI Optimization – Custom Offer\n\nBased on the assessment, I recommend a focused optimization phase addressing the highest-priority findings first.\n\nProposed scope:\n{bullets}\n\nEstimated implementation effort: {low_h:.1f}–{high_h:.1f} hours\nSuggested Fiverr custom-offer range: ${low_price}–${high_price}\n\nThe final fixed price should be confirmed after a short scope check. Implementation is separate from the assessment and can be followed by a Re-Validation to verify the improvements.\n"""
    }


def report_language(result):
    language = result.get("language", "en")
    if language not in ("en", "de"):
        raise ValueError("Unsupported report language")
    return language


def build_delivery_summary(result):
    language = report_language(result)
    score = result["assessment"]["score"]
    band = result["assessment"]["band"]
    findings = _sorted_findings(result)
    counts = {p: sum(1 for f in findings if f.get("priority") == p) for p in PRIORITY_ORDER}
    other = len(findings) - sum(counts.values())
    priority_summary = ", ".join(f"{count} {p}" for p, count in counts.items())
    if other:
        priority_summary += f", {other} other"
    top = findings[:3]
    if language == "de":
        top_de = "\n".join(f"- {f.get('priority', 'P?')}: {customer_finding(f, language)[0]}" for f in top) or "- Keine bestätigten technischen Feststellungen im Prüfumfang."
        return f"""Guten Tag {result.get('customer_name', '')},

vielen Dank für Ihren Auftrag. Die Power-BI-Prüfung für {result.get('project_name', 'Ihr Projekt')} ist abgeschlossen.

Bewertung im untersuchten Prüfumfang: {score}/100
Bestätigte Feststellungen: {len(findings)}

Höchste Prioritäten:
{top_de}

Der beigefügte Bericht erläutert die Feststellungen und empfohlenen nächsten Schritte. Nicht geprüfte Bereiche sind kein Qualitätsnachweis. Fachliche und laufzeitbezogene Aussagen bedürfen gegebenenfalls weiterer Validierung.

Mit freundlichen Grüßen
Daniel
"""
    top_text = "\n".join(f"- {f['priority']}: {customer_finding(f)[0]}" for f in top) or "- No confirmed technical findings in the assessed scope."
    return f"""Hi {result.get('customer_name', 'there')},

thank you for your order. I completed the Power BI assessment for {result.get('project_name', 'your project')}.

Score within assessed scope: {score}/100 – {band}
Confirmed priority findings: {len(findings)} ({priority_summary})

Top priorities:
{top_text}

The attached report explains the findings, business/technical impact and recommended next steps. Unchecked areas are not evidence of quality; business and runtime validation may still be required.

Best regards,
Daniel
"""


def _safe(text):
    return escape(str(text or ""))


def generate_pdf(result, output_path: Path):
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, Flowable
    except ImportError as exc:
        raise RuntimeError("PDF generation requires reportlab. Install with: pip install -r requirements.txt") from exc

    language = report_language(result)
    labels_de = {"Executive Summary":"Zusammenfassung","Health Overview":"Bewertungsübersicht","Business goal":"Geschäftsziel","Primary concern":"Hauptanliegen","Priority Findings":"Priorisierte Feststellungen","Recommended Next Steps":"Empfohlene nächste Schritte","Optimization Blueprint":"Optimierungsplan","Assessment Boundary":"Prüfungsumfang und Grenzen","Area":"Bereich","Score points":"Bewertungspunkte","POWER BI HEALTH ASSESSMENT":"POWER BI QUALITÄTSPRÜFUNG","Clear findings. Clear priorities. Actionable next steps.":"Klare Feststellungen. Klare Prioritäten. Konkrete nächste Schritte."}
    labels_de.update({"The score reflects confirmed findings in the assessed scope; it does not establish that all rules or business requirements were checked.":"Die Bewertung berücksichtigt bestätigte Feststellungen im geprüften Umfang. Sie belegt nicht, dass alle Regeln oder Geschäftsanforderungen geprüft wurden.","Category points reflect the scoring model; they are not measures of completeness or standalone quality ratings.":"Die Kategoriepunkte bilden das Bewertungsmodell ab. Sie messen weder die Vollständigkeit noch die eigenständige Qualität einer Kategorie.","No confirmed findings were identified in the currently assessed automated scope. This does not guarantee that the report is free of issues; hybrid and manual checks may still require expert validation.":"Im aktuell automatisiert geprüften Umfang wurden keine Feststellungen bestätigt. Dies garantiert keine Fehlerfreiheit; hybride und manuelle Prüfungen können weiterhin eine fachliche Validierung erfordern.","This assessment is a static technical review of the provided Power BI project evidence. It does not replace production monitoring, business-owner validation, data-source verification or user acceptance testing. Findings requiring runtime or business context must be validated before implementation.":"Diese Prüfung ist eine statische technische Analyse der bereitgestellten Power-BI-Projektinformationen. Sie ersetzt weder Produktionsmonitoring noch fachliche Validierung, Datenquellenprüfung oder Anwenderabnahme. Feststellungen mit Laufzeit- oder Geschäftskontext müssen vor der Umsetzung validiert werden.","Review priority findings":"Priorisierte Feststellungen prüfen","Validate evidence and business context before deciding on changes.":"Nachweise und Geschäftskontext vor Änderungen validieren.","Assess potential quick wins":"Kurzfristige Verbesserungen bewerten","Estimate effort and dependencies before selecting work.":"Aufwand und Abhängigkeiten vor der Auswahl bewerten.","Validate performance and behavior":"Leistung und Verhalten validieren","Re-test model behavior, refresh/query performance and key report interactions.":"Modellverhalten, Aktualisierungs- und Abfrageleistung sowie zentrale Berichtsinteraktionen erneut testen.","Re-Validate":"Erneut prüfen","Run the assessment again after implementation and document the improvement.":"Nach der Umsetzung die Prüfung wiederholen und die Verbesserungen dokumentieren.","The recommended implementation sequence is: model correctness → relationship/filter behavior → DAX and transformation quality → performance → UX/reporting polish → governance. This sequence minimizes rework by fixing structural causes before downstream symptoms.":"Empfohlene Reihenfolge: Modellkorrektheit → Beziehungs- und Filterverhalten → DAX- und Transformationsqualität → Leistung → Benutzerfreundlichkeit und Berichtsdesign → Governance. Strukturelle Ursachen werden vor nachgelagerten Symptomen behandelt."})
    labels_de.update({"Recommendation": "Empfehlung", "Severity": "Schweregrad", "Indicative effort": "Geschätzter Aufwand", "high": "hoch", "medium": "mittel", "low": "niedrig", "critical": "kritisch"})
    labels_de.update({"Data model + relationships":"Datenmodell und Beziehungen","DAX quality":"DAX-Qualität","Performance":"Leistung","Dashboard UX":"Dashboard-UX","Business / KPI + governance":"Geschäft / KPI und Governance","Data Model Architecture":"Datenmodellarchitektur","Relationships":"Beziehungen","DAX Quality":"DAX-Qualität","Power Query / Transformation":"Power Query / Transformation","Dashboard UX & Visual Design":"Dashboard-UX und Design","Business & KPI Alignment":"Geschäfts- und KPI-Ausrichtung","Maintainability & Governance":"Wartbarkeit und Governance","Unavailable":"Nicht verfügbar","Good":"Gut","Excellent":"Ausgezeichnet","Critical":"Kritisch","Fair":"Befriedigend","Poor":"Schwach","Power BI Quick Audit":"Power BI Kurzprüfung","Power BI Health Audit":"Power BI Qualitätsprüfung","Complete Power BI Assessment":"Umfassende Power BI Prüfung"})
    labels_de.update({"Strong":"Stark","Needs Improvement":"Verbesserungsbedarf","High Optimization Potential":"Hohes Optimierungspotenzial"})
    def tr(label):
        return labels_de.get(label, label) if language == "de" else label

    profile = PROFILES[result["package"]]
    findings = _sorted_findings(result)[: profile["max_priority_findings"]]
    score = result["assessment"]["score"]
    band = result["assessment"]["band"]
    review_count = result.get("review", {}).get("review_required_count", 0)

    navy = colors.HexColor("#0B1F33")
    blue = colors.HexColor("#245A91")
    yellow = colors.HexColor("#F2C811")
    green = colors.HexColor("#1E9E63")
    orange = colors.HexColor("#E39A22")
    red = colors.HexColor("#D64545")
    light = colors.HexColor("#F5F7FA")
    muted = colors.HexColor("#66788A")

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="TitleWhite", parent=styles["Title"], textColor=colors.white, fontSize=25, leading=30, spaceAfter=8))
    styles.add(ParagraphStyle(name="SubWhite", parent=styles["BodyText"], textColor=colors.white, fontSize=11, leading=16))
    styles.add(ParagraphStyle(name="H1Navy", parent=styles["Heading1"], textColor=navy, fontSize=23, leading=27, spaceAfter=10))
    styles.add(ParagraphStyle(name="H2Blue", parent=styles["Heading2"], textColor=blue, fontSize=13, leading=16, spaceAfter=5))
    styles.add(ParagraphStyle(name="BodySmall", parent=styles["BodyText"], fontSize=9.5, leading=14, textColor=colors.HexColor("#1E2A36")))
    styles.add(ParagraphStyle(name="Score", parent=styles["Title"], alignment=TA_CENTER, fontSize=38, leading=44, textColor=navy))
    styles.add(ParagraphStyle(name="Muted", parent=styles["BodyText"], fontSize=8.5, leading=12, textColor=muted))

    doc = SimpleDocTemplate(str(output_path), pagesize=A4, rightMargin=16*mm, leftMargin=16*mm, topMargin=14*mm, bottomMargin=14*mm,
                            title=f"Power BI Health Assessment – {result.get('project_name', '')}", author="Daniel Wauer")
    story = []

    class CategoryBar(Flowable):
        def __init__(self, value, maximum):
            super().__init__()
            self.width, self.height = 63*mm, 4*mm
            self.ratio = value / maximum if value is not None and maximum else None
        def draw(self):
            self.canv.setFillColor(colors.HexColor("#D9E0E7"))
            self.canv.roundRect(0, 0, self.width, self.height, 2, fill=1, stroke=0)
            if self.ratio is not None and self.ratio > 0:
                self.canv.setFillColor(blue)
                self.canv.roundRect(0, 0, self.width*self.ratio, self.height, 2, fill=1, stroke=0)


    cover = Table([[Paragraph(tr("POWER BI HEALTH ASSESSMENT"), styles["TitleWhite"])],
                   [Paragraph(_safe(tr(profile["name"])), styles["SubWhite"])],
                   [Spacer(1, 14*mm)],
                   [Paragraph(_safe(result.get("project_name", "Power BI Project")), styles["TitleWhite"])],
                   [Paragraph(f"{'Erstellt für' if language == 'de' else 'Prepared for'} {_safe(result.get('customer_name', 'Client'))}", styles["SubWhite"])],
                   [Spacer(1, 9*mm)],
                   [Paragraph(tr("Clear findings. Clear priorities. Actionable next steps."), styles["SubWhite"])]],
                  colWidths=[178*mm], rowHeights=[None,None,20*mm,None,None,12*mm,None])
    cover.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,-1), navy), ("BOX", (0,0), (-1,-1), 0, navy), ("LEFTPADDING", (0,0), (-1,-1), 12*mm), ("RIGHTPADDING", (0,0), (-1,-1), 12*mm), ("TOPPADDING", (0,0), (-1,-1), 8*mm), ("BOTTOMPADDING", (0,0), (-1,-1), 8*mm)]))
    cover_metrics = Table([
        [Paragraph("BEWERTUNG IM PRÜFUMFANG" if language == "de" else "SCORE WITHIN ASSESSED SCOPE", styles["Muted"]), Paragraph("BESTÄTIGTE FESTSTELLUNGEN" if language == "de" else "CONFIRMED FINDINGS", styles["Muted"])],
        [Paragraph(f"{score}/100", styles["Score"]), Paragraph(str(len(result["assessment"].get("findings", []))), styles["Score"])],
        [Paragraph(_safe(tr(band)), styles["H2Blue"]), Paragraph("Im geprüften Umfang" if language == "de" else "Within assessed scope", styles["BodySmall"])]
    ], colWidths=[89*mm,89*mm])
    cover_metrics.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),light),("VALIGN",(0,0),(-1,-1),"MIDDLE"),("LINEBEFORE",(1,0),(1,-1),1,colors.HexColor("#D9E0E7")),("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8),("LEFTPADDING",(0,0),(-1,-1),12)]))
    story.extend([cover, Spacer(1,8*mm), cover_metrics, Spacer(1,5*mm), Paragraph(tr("The score reflects confirmed findings in the assessed scope; it does not establish that all rules or business requirements were checked."), styles["Muted"]), PageBreak()])

    story.append(Paragraph(tr("Executive Summary"), styles["H1Navy"]))
    story.append(Paragraph((f"Die geprüfte Power-BI-Lösung erreicht <b>{score}/100</b> ({_safe(tr(band))}). Die Prüfung betrachtet technische Qualität, Wartbarkeit und Berichtsreife anhand der verfügbaren statischen Projektnachweise." if language == "de" else f"The assessed Power BI solution achieved a Health Score of <b>{score}/100</b> ({_safe(band)}). The assessment focused on technical quality, maintainability and reporting readiness within the available static project evidence."), styles["BodySmall"]))
    story.append(Spacer(1, 5*mm))
    score_table = Table([[Paragraph(f"{score}/100", styles["Score"]), Paragraph(f"<b>{len(result['assessment'].get('findings', []))}</b><br/>{'bestätigte Feststellungen' if language == 'de' else 'confirmed findings'}", styles["BodySmall"]), Paragraph(f"<b>{review_count}</b><br/>{'fachlich zu prüfende Punkte' if language == 'de' else 'items requiring expert review'}", styles["BodySmall"])]], colWidths=[55*mm,55*mm,55*mm])
    score_table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,-1), light), ("BOX", (0,0), (-1,-1), 0.5, colors.HexColor("#D9E0E7")), ("VALIGN", (0,0), (-1,-1), "MIDDLE"), ("ALIGN", (0,0), (-1,-1), "CENTER"), ("TOPPADDING", (0,0), (-1,-1), 8), ("BOTTOMPADDING", (0,0), (-1,-1), 8)]))
    story.extend([score_table, Spacer(1, 6*mm)])
    story.append(Paragraph(tr("The score reflects confirmed findings in the assessed scope; it does not establish that all rules or business requirements were checked."), styles["Muted"]))
    story.append(Paragraph(tr("Business goal"), styles["H2Blue"]))
    story.append(Paragraph(_safe(result.get("business_goal")), styles["BodySmall"]))
    story.append(Paragraph(tr("Primary concern"), styles["H2Blue"]))
    story.append(Paragraph(_safe(result.get("primary_concern")), styles["BodySmall"]))

    if result["package"] == "basic" or profile.get("include_category_scores"):
        story.extend([Spacer(1, 6*mm), Paragraph(tr("Health Overview"), styles["H1Navy"])])
        rows = [[tr("Area"), "", tr("Score points")]]
        categories = result["assessment"].get("category_scores", {})
        if result["package"] == "basic":
            for label, points, maximum in basic_category_points(result, include_maximum=True):
                rows.append([Paragraph(_safe(tr(label)), styles["BodySmall"]), CategoryBar(float(points) if points != "Unavailable" else None, maximum), f"{points} / {maximum}" if points != "Unavailable" else tr(points)])
        else:
            weights = json.loads((HERE / "assessment-engine-v1.json").read_text(encoding="utf-8"))["score"]["category_weights"]
            for key, maximum in weights.items():
                value = categories.get(key)
                valid = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and 0 <= value <= maximum
                rows.append([Paragraph(_safe(tr(CATEGORY_LABELS[key])), styles["BodySmall"]), CategoryBar(value if valid else None, maximum), f"{value} / {maximum}" if valid else tr("Unavailable")])
        t = Table(rows, colWidths=[73*mm,69*mm,36*mm], repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), navy), ("TEXTCOLOR", (0,0), (-1,0), colors.white), ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"), ("VALIGN", (0,0), (-1,-1), "MIDDLE"), ("LINEBELOW", (0,1), (-1,-1), 0.3, colors.HexColor("#D9E0E7")), ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, light]), ("TOPPADDING", (0,0), (-1,-1), 6), ("BOTTOMPADDING", (0,0), (-1,-1), 6)]))
        story.append(t)
        story.append(Paragraph(tr("Category points reflect the scoring model; they are not measures of completeness or standalone quality ratings."), styles["Muted"]))

    story.extend([PageBreak(), Paragraph(tr("Priority Findings"), styles["H1Navy"])])
    total_findings = len(result["assessment"].get("findings", []))
    if total_findings > len(findings):
        story.append(Paragraph(f"Die folgenden {len(findings)} von {total_findings} bestätigten Feststellungen sind nach Priorität ausgewählt." if language == "de" else f"The following {len(findings)} of {total_findings} confirmed findings are selected by priority.", styles["Muted"]))
    if not findings:
        story.append(Paragraph(tr("No confirmed findings were identified in the currently assessed automated scope. This does not guarantee that the report is free of issues; hybrid and manual checks may still require expert validation."), styles["BodySmall"]))
    for f in findings:
        color = red if f.get("priority") == "P1" else orange if f.get("priority") == "P2" else blue
        header = Table([[Paragraph(f"<b>{_safe(f.get('priority'))} · {_safe(customer_finding(f, language)[0])}</b>", styles["BodySmall"])]], colWidths=[165*mm])
        header.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,-1), colors.HexColor("#EEF3F8")), ("LINEBEFORE", (0,0), (0,-1), 4, color), ("LEFTPADDING", (0,0), (-1,-1), 8), ("TOPPADDING", (0,0), (-1,-1), 7), ("BOTTOMPADDING", (0,0), (-1,-1), 7)]))
        body = [header,
                Paragraph(f"<b>{tr('Area')}:</b> {_safe(tr(CATEGORY_LABELS.get(f.get('category'), f.get('category'))))} &nbsp;&nbsp; <b>{tr('Severity')}:</b> {_safe(tr(f.get('severity')))} &nbsp;&nbsp; <b>{tr('Indicative effort')}:</b> {_safe(tr(f.get('effort')))}", styles["Muted"]),
                Paragraph(f"<b>{tr('Recommendation')}:</b> {_safe(customer_finding(f, language)[1])}", styles["BodySmall"]), Spacer(1, 4*mm)]
        if result["package"] in ("standard", "premium"):
            objects = customer_objects(f, language)
            if objects:
                label = ("Betroffene Berichtsseiten" if language == "de" else "Affected report pages") if f.get("rule_id") == "PERF-001" else ("Beispiele betroffener Measures" if language == "de" else "Examples of affected measures")
                body.insert(2, Paragraph(f"<b>{label}:</b> {_safe('; '.join(objects))}", styles["BodySmall"]))
            if f.get("rule_id") == "GOV-003":
                acceptance = ("Fachliche Definition, Einheit, Filterbedingungen und Verantwortlichkeit dokumentieren; KPI-Ergebnisse vor und nach der Änderung vergleichen." if language == "de" else "Document business definition, unit, filter conditions and ownership; compare KPI results before and after the change.")
                body.insert(-1, Paragraph(f"<b>{'Abnahmekriterium' if language == 'de' else 'Acceptance criterion'}:</b> {_safe(acceptance)}", styles["BodySmall"]))
            elif f.get("rule_id") == "PERF-001":
                acceptance = ("Repräsentative Interaktionen mit dem Performance Analyzer messen und dokumentieren; Änderungen nur bei nachgewiesenem Bedarf vornehmen." if language == "de" else "Measure and document representative interactions using Performance Analyzer; make changes only when justified by evidence.")
                body.insert(-1, Paragraph(f"<b>{'Abnahmekriterium' if language == 'de' else 'Acceptance criterion'}:</b> {_safe(acceptance)}", styles["BodySmall"]))
        story.append(KeepTogether(body))

    # Only observed metadata is displayed; absent values remain unavailable.
    story.extend([PageBreak(), Paragraph("Dashboard- und Modellprüfung" if language == "de" else "Dashboard & Model Assessment", styles["H1Navy"])])
    analysis = result.get("analysis") or {}
    metadata = analysis.get("metadata") or {}
    summary = analysis.get("summary") or {}
    def observed_count(key):
        value = summary.get(key)
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return str(value)
        value = metadata.get(key)
        return str(len(value)) if isinstance(value, list) else tr("Unavailable")
    metrics = [("Tabellen" if language == "de" else "Tables", observed_count("tables")),
               ("Measures", observed_count("measures")),
               ("Beziehungen" if language == "de" else "Relationships", observed_count("relationships")),
               ("Visuals", observed_count("visuals"))]
    metric_table = Table([[Paragraph(_safe(label), styles["Muted"]) for label, value in metrics],
                          [Paragraph(_safe(value), styles["H2Blue"]) for label, value in metrics]], colWidths=[42*mm]*4)
    metric_table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),light),("VALIGN",(0,0),(-1,-1),"MIDDLE"),("TOPPADDING",(0,0),(-1,-1),10),("BOTTOMPADDING",(0,0),(-1,-1),10)]))
    story.extend([metric_table, Spacer(1,8*mm)])
    coverage = result["assessment"].get("coverage_v2", {}).get("overall", {})
    counts = coverage.get("counts", {})
    states = ("fully_assessed", "partially_assessed", "not_assessed", "applicability_unknown", "not_applicable", "out_of_scope")
    values = [counts.get(key) for key in states]
    total = coverage.get("catalog_count")
    if all(type(v) is int and v >= 0 for v in values) and type(total) is int and total == sum(values) and total > 0:
        labels = ("Vollständig geprüft", "Teilweise geprüft", "Nicht geprüft", "Anwendbarkeit offen", "Nicht anwendbar", "Außerhalb des Umfangs") if language == "de" else ("Fully assessed", "Partially assessed", "Not assessed", "Applicability unknown", "Not applicable", "Out of scope")
        story.append(Paragraph("Tatsächliche Regelabdeckung" if language == "de" else "Actual rule coverage", styles["H2Blue"]))
        story.append(Paragraph(_safe(f"{total} " + ("Katalogregeln: " if language == "de" else "catalog rules: ") + "; ".join(f"{label}: {value}" for label, value in zip(labels, values))), styles["BodySmall"]))
        story.append(Paragraph("Teilprüfungen sind keine vollständigen Prüfungen. Der Score misst nicht die Prüfabdeckung." if language == "de" else "Partial checks are not complete assessments. The score does not measure coverage.", styles["Muted"]))
        story.append(Spacer(1, 4*mm))
    else:
        story.append(Paragraph("Regelabdeckung nicht verfügbar." if language == "de" else "Rule coverage unavailable.", styles["Muted"]))
    sections = [
        ("Dashboard UX", "Visuelle Hierarchie, Navigation und Barrierefreiheit müssen mit Anwendern geprüft werden.", "Visual hierarchy, navigation and accessibility require user validation."),
        ("Datenmodell" if language == "de" else "Data model", "Beziehungen, Filterpfade und fachliche Granularität vor Änderungen validieren.", "Validate relationships, filter paths and business grain before changes."),
        ("Leistung" if language == "de" else "Performance", "Laufzeit und Abfrageaktivität sind durch statische Metadaten nicht nachgewiesen.", "Runtime and query activity are not established by static metadata."),
        ("Dashboard-Vorschau" if language == "de" else "Dashboard preview", "Keine verifizierte Bildschirmaufnahme in diesem Bericht eingebettet.", "No verified dashboard screenshot is embedded in this report."),
    ]
    for title, german, english in sections:
        panel = Table([[Paragraph(_safe(title), styles["H2Blue"])], [Paragraph(german if language == "de" else english, styles["BodySmall"])]], colWidths=[168*mm])
        panel.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),light),("LINEBEFORE",(0,0),(0,-1),3,blue),("LEFTPADDING",(0,0),(-1,-1),12),("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8)]))
        story.extend([KeepTogether([panel, Spacer(1,5*mm)])])

    story.extend([PageBreak(), Paragraph(tr("Recommended Next Steps"), styles["H1Navy"])])
    roadmap = [
        ("1", "Review priority findings", "Validate evidence and business context before deciding on changes."),
        ("2", "Assess potential quick wins", "Estimate effort and dependencies before selecting work."),
        ("3", "Validate performance and behavior", "Re-test model behavior, refresh/query performance and key report interactions."),
        ("4", "Re-Validate", "Run the assessment again after implementation and document the improvement."),
    ]
    rows = [[Paragraph(f"<b>{n}</b>", styles["BodySmall"]), Paragraph(f"<b>{_safe(tr(title))}</b><br/>{_safe(tr(desc))}", styles["BodySmall"])] for n,title,desc in roadmap]
    rt = Table(rows, colWidths=[12*mm,153*mm])
    rt.setStyle(TableStyle([("VALIGN", (0,0), (-1,-1), "TOP"), ("ROWBACKGROUNDS", (0,0), (-1,-1), [colors.white, light]), ("GRID", (0,0), (-1,-1), 0.3, colors.HexColor("#D9E0E7")), ("TOPPADDING", (0,0), (-1,-1), 7), ("BOTTOMPADDING", (0,0), (-1,-1), 7)]))
    story.append(rt)

    if result["package"] in ("standard", "premium"):
        story.extend([PageBreak(), Paragraph("Technische Validierungsmatrix" if language == "de" else "Technical Validation Matrix", styles["H1Navy"])])
        story.append(Paragraph("Die folgenden Prüfaufgaben sind Vorschläge, keine bereits durchgeführten Tests." if language == "de" else "The following validation tasks are proposed, not completed tests.", styles["Muted"]))
        rows = [[Paragraph(x, styles["BodySmall"]) for x in (("Priorität", "Prüfaufgabe", "Status") if language == "de" else ("Priority", "Validation task", "Status"))]]
        for f in findings:
            title, recommendation = customer_finding(f, language)
            rows.append([Paragraph(_safe(f.get("priority")), styles["BodySmall"]),
                         Paragraph(f"<b>{_safe(title)}</b><br/>{_safe(recommendation)}", styles["BodySmall"]),
                         Paragraph("Offen" if language == "de" else "Pending", styles["Muted"])])
        if not findings:
            rows.append(["—", Paragraph("Keine bestätigten Feststellungen im geprüften Umfang." if language == "de" else "No confirmed findings in assessed scope.", styles["BodySmall"]), "—"])
        matrix = Table(rows, colWidths=[22*mm,124*mm,24*mm], repeatRows=1)
        matrix.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#D9E0E7")),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,light]),("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8)]))
        story.append(matrix)

    if profile.get("include_blueprint"):
        story.extend([Spacer(1, 7*mm), Paragraph(tr("Optimization Blueprint"), styles["H1Navy"]), Paragraph(tr("The recommended implementation sequence is: model correctness → relationship/filter behavior → DAX and transformation quality → performance → UX/reporting polish → governance. This sequence minimizes rework by fixing structural causes before downstream symptoms."), styles["BodySmall"])])

    if profile.get("include_blueprint"):
        story.extend([PageBreak(), Paragraph("Umsetzungs- und Abnahmeplan" if language == "de" else "Implementation & Acceptance Plan", styles["H1Navy"])])
        phases = [
            ("Baseline sichern", "Save baseline", "Ausgangswerte, Modellversion und repräsentative KPI-Ergebnisse dokumentieren.", "Record baseline, model version and representative KPI results."),
            ("Änderungen isolieren", "Isolate changes", "Nur fachlich bestätigte Änderungen in einer Testkopie umsetzen.", "Implement only validated changes in a test copy."),
            ("Regression prüfen", "Check regressions", "KPI-Ergebnisse, Filterverhalten, Sicherheit und Refresh mit der Baseline vergleichen.", "Compare KPI results, filtering, security and refresh against baseline."),
            ("Freigabe und Rückfallplan", "Approval and rollback", "Fachliche Freigabe einholen und Rückkehr zur Ausgangsversion vorbereiten.", "Obtain business approval and prepare rollback to baseline."),
        ]
        for n,(de_title,en_title,de_body,en_body) in enumerate(phases,1):
            story.extend([Paragraph(f"{n:02d} · {_safe(de_title if language == 'de' else en_title)}", styles["H2Blue"]), Paragraph(de_body if language == "de" else en_body, styles["BodySmall"]), Spacer(1,5*mm)])
        story.append(Paragraph("Aufwand, Termine und erwartete Verbesserungen erst nach Validierung vereinbaren." if language == "de" else "Agree effort, dates and expected improvements only after validation.", styles["Muted"]))

    story.extend([Spacer(1, 8*mm), Paragraph(tr("Assessment Boundary"), styles["H2Blue"]), Paragraph(tr("This assessment is a static technical review of the provided Power BI project evidence. It does not replace production monitoring, business-owner validation, data-source verification or user acceptance testing. Findings requiring runtime or business context must be validated before implementation."), styles["Muted"])])
    def page_chrome(canvas, doc):
        canvas.saveState()
        width, height = A4
        canvas.setFillColor(yellow)
        canvas.rect(16*mm, height-9*mm, 18*mm, 1.5*mm, fill=1, stroke=0)
        canvas.setStrokeColor(colors.HexColor("#D9E0E7"))
        canvas.line(16*mm, 11*mm, width-16*mm, 11*mm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(muted)
        canvas.drawString(16*mm, 7*mm, "Daniel Wauer | Power BI Prüfung und Optimierung" if language == "de" else "Daniel Wauer | Power BI Audit & Optimization")
        canvas.drawRightString(width-16*mm, 7*mm, str(doc.page))
        canvas.restoreState()

    doc.build(story, onFirstPage=page_chrome, onLaterPages=page_chrome)


def generate_deliverables(result, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    review_count = result.get("review", {}).get("review_required_count", 0)
    prefix = "DRAFT_" if review_count else ""
    report_path = out_dir / f"{prefix}Power_BI_Health_Assessment_{result['order_id']}.pdf"
    generate_pdf(result, report_path)

    delivery = build_delivery_summary(result)
    (out_dir / "fiverr_delivery_message.txt").write_text(delivery, encoding="utf-8")

    offer = build_optimization_offer(result)
    (out_dir / "optimization_offer.md").write_text(offer["text"], encoding="utf-8")

    summary = {
        "order_id": result["order_id"],
        "package": result["package"],
        "language": report_language(result),
        "score": result["assessment"]["score"],
        "band": result["assessment"]["band"],
        "confirmed_findings": len(result["assessment"].get("findings", [])),
        "review_required": review_count,
        "customer_report": report_path.name,
        "final_ready": review_count == 0,
        "optimization_offer": {k: v for k, v in offer.items() if k != "text"},
    }
    (out_dir / "delivery_manifest.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary
