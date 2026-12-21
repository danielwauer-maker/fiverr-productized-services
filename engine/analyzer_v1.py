#!/usr/bin/env python3
"""Power BI PBIP/PBIR/TMDL Analyzer V1.
Produces candidate findings mapped to Assessment Engine rule IDs.
It intentionally does not auto-confirm hybrid/manual rules.
"""
from pathlib import Path
import argparse, json, re
from evidence_v2 import build_records, minimize
from coverage_v2 import execution_records

HERE=Path(__file__).resolve().parent
ENGINE=json.loads((HERE/'assessment-engine-v1.json').read_text(encoding='utf-8'))
ALL_RULES=[]
for rule_file in sorted((HERE/'rules').glob('*.json')):
    ALL_RULES.extend(json.loads(rule_file.read_text(encoding='utf-8')))
RULES={r['id']:r for r in ALL_RULES}

TABLE_RE=re.compile(r'^\s*table\s+[\'\"]?([^\'\"\n]+?)[\'\"]?\s*$',re.M)
MEASURE_RE=re.compile(r'^\s*measure\s+[\'\"]?([^=\'\"\n]+?)[\'\"]?\s*=\s*(.+)$',re.M)
COLUMN_RE=re.compile(r'^\s*column\s+[\'\"]?([^=\'\"\n]+?)[\'\"]?(?:\s*=\s*(.+))?$',re.M)
REL_BLOCK_RE=re.compile(r'^relationship\s+([^\n]+)\n(.*?)(?=^relationship\s+|\Z)',re.M|re.S)

def prop(block,name):
    m=re.search(rf'^\s*{re.escape(name)}:\s*(.+?)\s*$',block,re.M)
    return m.group(1).strip() if m else None

def candidate(rule_id,evidence,confidence='medium'):
    r=RULES[rule_id]
    return {'rule_id':rule_id,'status':'candidate','detection_mode':r['detection_mode'],
            'title':r['title'],'confidence':confidence,'evidence':evidence,
            'default_severity':r['default_severity'],'default_business_impact':r['default_business_impact'],
            'default_effort':r['default_effort'],'score_deduction_if_confirmed':r['score_deduction'],
            'review_note':r['review_note']}

def find_project(path:Path):
    path=path.resolve()
    if path.is_file() and path.suffix.lower()=='.pbip': return path.parent
    if path.is_dir(): return path
    raise SystemExit('Provide a PBIP file or PBIP project directory.')

def analyze(path:Path):
    project=find_project(path)
    tmdls=sorted(project.rglob('*.tmdl'))
    jsons=sorted(project.rglob('*.json'))
    tables=[]; measures=[]; columns=[]; relationships=[]
    for f in tmdls:
        text=f.read_text(encoding='utf-8',errors='ignore')
        if f.name.lower().startswith('relationship'):
            for match in REL_BLOCK_RE.finditer(text):
                name,block=match.groups()
                relationships.append({'name':name.strip(),'source_path':f.relative_to(project).as_posix(),'source_line':text.count('\n',0,match.start(1))+1,'fromColumn':prop(block,'fromColumn'),'toColumn':prop(block,'toColumn'),
                    'fromCardinality':prop(block,'fromCardinality'),'toCardinality':prop(block,'toCardinality'),
                    'crossFilteringBehavior':prop(block,'crossFilteringBehavior'),'isActive':prop(block,'isActive')})
            continue
        tm=TABLE_RE.search(text)
        table=tm.group(1).strip() if tm else None
        if tm:
            tables.append(table)
        lines = text.splitlines()
        for i, line in enumerate(lines):
            match = re.match(r"^([ \t]*)measure\s+('(?:[^']|'')+'|[^=]+?)\s*=\s*(.*)$", line)
            if not match:
                continue
            indent, name, first = match.groups()
            depth = len(indent.expandtabs(4))
            body = []
            ambiguous_continuation = False
            for following in lines[i+1:]:
                if following.strip() and len(following.expandtabs(4))-len(following.expandtabs(4).lstrip()) <= depth:
                    if re.match(r'^\s*[+*/&<>=,-]', following):
                        ambiguous_continuation = True
                    break
                body.append(following)
            expression = [first.strip()]
            fenced = first.strip() == "```"
            complete = True
            if fenced:
                expression = []
                complete = False
                for item in body:
                    if item.strip() == "```":
                        complete = True
                        break
                    expression.append(item.strip())
            else:
                for item in body:
                    if re.match(r"^\s*(?:formatString|displayFolder|lineageTag|description|dataCategory|annotation|extendedProperty|isHidden|detailRowsDefinition|formatStringDefinition)\b", item):
                        break
                    expression.append(item.strip())
            expr = "\n".join(expression).strip()
            preceding = i - 1
            description = False
            while preceding >= 0 and lines[preceding].strip().startswith('///'):
                description = description or bool(lines[preceding].strip()[3:].strip())
                preceding -= 1
            measures.append({'description_status':'present' if description else 'not_observed','table':table,'table_declared':bool(tm),'name':name.strip().strip("'").replace("''","'"),'expression':expr,'expression_complete':bool(tm) and complete and not ambiguous_continuation and bool(expr) and minimize(expr)==expr,'source_path':f.relative_to(project).as_posix(),'source_line':i+1})
        for name,expr in COLUMN_RE.findall(text): columns.append({'table':table,'table_declared':bool(tm),'name':name.strip(),'calculated':bool(expr.strip()),'expression':expr.strip() or None,'source_path':f.relative_to(project).as_posix()})
    pages=[]; visuals=[]; json_parse_errors=0
    for f in jsons:
        try: obj=json.loads(f.read_text(encoding='utf-8'))
        except Exception:
            json_parse_errors+=1
            continue
        if not isinstance(obj, dict):
            json_parse_errors += 1
            continue
        if f.name=='page.json': pages.append({'path':str(f.relative_to(project)),'folder':f.parent.name,'id':obj.get('name') or obj.get('id'),'name':obj.get('displayName')})
        native = obj.get('visual')
        if f.name == 'visual.json' and isinstance(native, dict) and native.get('visualType'):
            page = f.parent.parent.parent.name if f.parent.parent.name == 'visuals' else f.parent.parent.name
            visuals.append({'path':str(f.relative_to(project)),'id':obj.get('name') or obj.get('id'),'page':page,'visualType':native['visualType'],'fields':[]})
        elif 'visualType' in obj: visuals.append({'path':str(f.relative_to(project)),'id':obj.get('name') or obj.get('id'),'page':f.parent.parent.name,'visualType':obj.get('visualType'),'fields':obj.get('queryFields',[])})
    findings=[]
    for r in relationships:
        if (r.get('crossFilteringBehavior') or '').lower() in ('bothdirections','both','bidirectional'):
            findings.append(candidate('REL-001',{'relationship':r},'high'))
        fc=(r.get('fromCardinality') or '').lower(); tc=(r.get('toCardinality') or '').lower()
        if fc=='many' and tc=='many': findings.append(candidate('REL-002',{'relationship':r},'high'))
    for m in measures:
        e=m['expression']
        # Remove quoted identifiers, strings and comments before token heuristics.
        tokens = re.sub(r'"(?:""|[^"])*"|\'(?:\'\'|[^\'])*\'|\[[^\]]*\]|/\*[\s\S]*?\*/|//[^\n]*|--[^\n]*', ' ', e)
        upper=tokens.upper()
        if '/' in tokens and 'DIVIDE(' not in upper: findings.append(candidate('DAX-003',{'measure':m['name'],'expression':e},'medium'))
        if 'HASONEVALUE(' in upper and 'VALUES(' in upper: findings.append(candidate('DAX-004',{'measure':m['name'],'expression':e},'high'))
        if re.search(r'\bCOUNT\s*\(',upper): findings.append(candidate('DAX-005',{'measure':m['name'],'expression':e},'medium'))
        if ('ISBLANK(' in upper and re.search(r'\b0\b',tokens)) or 'COALESCE(' in upper: findings.append(candidate('DAX-006',{'measure':m['name'],'expression':e},'medium'))
        if re.search(r'\b(SUMX|AVERAGEX|FILTER)\s*\(',upper): findings.append(candidate('DAX-007',{'measure':m['name'],'expression':e},'low'))
        if upper.count('IF(')>=3: findings.append(candidate('DAX-008',{'measure':m['name'],'expression':e},'high'))
    date_like=[t for t in tables if re.search(r'(^|[^a-zA-Z0-9])(date|calendar|datum|kalender)([^a-zA-Z0-9]|$)',t,re.I)]
    date_relationships = [r['name'] for r in relationships if any(
        (r.get(key) or '').split('.')[0].strip("'").casefold() in {t.casefold() for t in date_like}
        for key in ('fromColumn','toColumn'))]
    date_cols=[c for c in columns if re.search(r'date|datum',c['name'],re.I)]
    if date_cols and not date_like: findings.append(candidate('DMA-003',{'date_columns':[f"{c['table']}.{c['name']}" for c in date_cols],'date_dimension_detected':False},'medium'))
    dimdim=[]
    for r in relationships:
        a=(r.get('fromColumn') or '').split('.')[0]; b=(r.get('toColumn') or '').split('.')[0]
        if a.lower().startswith('dim') and b.lower().startswith('dim'): dimdim.append(r['name'])
    if dimdim: findings.append(candidate('DMA-004',{'dimension_to_dimension_relationships':dimdim},'medium'))
    counts={}
    for v in visuals: counts[v['page']]=counts.get(v['page'],0)+1
    for page,count in counts.items():
        if count>12: findings.append(candidate('PERF-001',{'page':page,'visual_count':count,'threshold_v1':12},'high'))
    bad_names=[]
    for m in measures:
        if re.search(r'copy|test|tmp|debug',m['name'],re.I): bad_names.append(m['name'])
    if bad_names: findings.append(candidate('GOV-001',{'suspicious_measure_names':bad_names},'medium'))
    undocumented = [m for m in measures if m['description_status'] != 'present']
    if undocumented:
        findings.append(candidate('GOV-003',{'measure_count':len(measures),'description_not_observed_count':len(undocumented),'description_metadata_detected':any(m['description_status']=='present' for m in measures)},'low'))
    for finding in findings:
        finding['structured_evidence_v2'] = build_records(finding, measures, relationships, columns, visuals, pages)
    summary={'project':project.name,'tables':len(tables),'columns':len(columns),'measures':len(measures),'relationships':len(relationships),'pages':len(pages),'visuals':len(visuals)}
    executions=execution_records(summary, counts, findings, json_parse_errors)
    return {'analyzer_version':'1.0.0','evidence_schema_version':'2.0','detector_executions':executions,'source_format':'PBIP/PBIR/TMDL','summary':summary,'metadata':{'tables':tables,'measures':measures,'relationships':relationships,'page_visual_counts':counts,'date_named_tables':date_like,'date_dimension_relationships':date_relationships},'candidate_findings':findings,
            'delivery_guardrail':'Candidate findings are NOT customer-facing confirmed findings. Hybrid/manual findings require expert validation before scoring/delivery.'}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('path'); ap.add_argument('-o','--output')
    a=ap.parse_args(); result=analyze(Path(a.path)); text=json.dumps(result,indent=2,ensure_ascii=False)
    if a.output: Path(a.output).write_text(text,encoding='utf-8')
    else: print(text)
if __name__=='__main__': main()
