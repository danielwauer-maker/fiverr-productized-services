"""Reference-inspired artwork; no assessment data is embedded in the design."""
from PIL import Image, ImageDraw, ImageFilter
import textwrap
import math
import basic_image_report as b

NAVY = "#07152F"
GOLD = "#F5C400"
SLATE = "#53647B"

def _curve(points, steps=100):
    a,c,d,e = points
    return [tuple(round((1-t)**3*a[k]+3*(1-t)**2*t*c[k]+3*(1-t)*t*t*d[k]+t**3*e[k]) for k in (0,1)) for t in (i/steps for i in range(steps+1))]

def background(interior=False):
    w,h=b.W,b.H
    im=Image.new("RGB",(w,h),"#FCFDFE")
    d=ImageDraw.Draw(im)
    d.polygon(_curve([(int(w*.57),0),(int(w*.88),int(h*.12)),(int(w*.72),int(h*.36)),(w,int(h*.48))])+[(w,0)],fill="#EEF5FC")
    if interior:
        d.rectangle((0,0,w,h),fill="#FCFDFE")
        d.polygon(_curve([(int(w*.72),0),(int(w*.88),30),(int(w*.92),160),(w,220)])+[(w,0)],fill="#EEF5FC")
        d.rectangle((72,170,155,177),fill=GOLD)
        d.polygon(_curve([(int(w*.78),h),(int(w*.92),h-22),(int(w*.95),h-65),(w,h-100)])+[(w,h)],fill="#E7F1FB")
        d.polygon(_curve([(int(w*.91),h),(int(w*.96),h-12),(int(w*.98),h-35),(w,h-58)])+[(w,h)],fill=GOLD)
        return im
    for i,(x,top) in enumerate(((.70,.29),(.80,.21),(.90,.12))):
        x=int(w*x); top=int(h*top); bottom=int(h*.48)
        d.rounded_rectangle((x,top,x+85,bottom),14,fill="#DCE8F7")
        for y in range(top+15,bottom):
            t=(y-top)/(bottom-top)
            col=tuple(round(a+(z-a)*t) for a,z in zip((202,219,240),(248,251,254)))
            d.line((x+1,y,x+84,y),fill=col)
    for start,end,col in ((.36,.63,"#E7F1FB"),(.46,.69,"#D6E6F7"),(.61,.79,"#FFD64A"),(.73,.85,"#F5B900")):
        path=_curve([(int(w*start),h),(int(w*.88),int(h*.88)),(int(w*.72),int(h*(end+.12))),(w,int(h*end))])
        d.polygon(path+[(w,h)],fill=col)
    return im

def card(im, bounds, radius=22):
    shadow=Image.new("RGBA",im.size)
    x,y,r,z=bounds
    ImageDraw.Draw(shadow).rounded_rectangle((x,y+8,r,z+8),radius,fill=(32,60,95,24))
    blurred = shadow.filter(ImageFilter.GaussianBlur(12))
    im.paste(blurred, (0,0), blurred.getchannel('A'))
    ImageDraw.Draw(im).rounded_rectangle(bounds,radius,fill="#FFFFFF",outline="#E3EAF2",width=2)

def brand(draw,x,y):
    for i,height in enumerate((48,80,118)):
        draw.rounded_rectangle((x+i*42,y+118-height,x+i*42+35,y+118),7,fill=GOLD)

def cover(result):
    """Render a bilingual cover using only confirmed assessment data."""
    de = result.get("language") == "de"
    def tr(en, german):
        return german if de else en
    assessment = result.get("assessment", {})
    findings = [f for f in assessment.get("findings", []) if f.get("status", "confirmed") == "confirmed"]
    score = assessment.get("score")
    im = background()
    d = ImageDraw.Draw(im)
    brand(d,72,65)
    b._txt(d,(220,110),"Power BI",b._font(40,True),NAVY)
    titles = {
        "basic":tr("QUICK AUDIT","KURZPRÜFUNG"),
        "standard":tr("HEALTH AUDIT","QUALITÄTSPRÜFUNG"),
        "premium":tr("COMPLETE ASSESSMENT","UMFASSENDE PRÜFUNG"),
    }
    b._txt(d,(72,205),"POWER BI",b._font(100,True),NAVY)
    b._fit_title(d,titles[result["package"]],(72,310,1168,475),92,48,2,NAVY)
    b._txt(d,(76,490),tr("Dashboard & Model Quality Assessment","Dashboard- und Modellprüfung"),b._font(32),SLATE)
    d.rectangle((76,550,160,557),fill=GOLD)
    project = str(result.get("project_name") or tr("Power BI project","Power-BI-Projekt"))
    b._wrap(d," ".join(p for w in project.split() for p in textwrap.wrap(w,25)),(76,575,1160,655),b._font(30,True),NAVY,max_lines=2)
    b._wrap(d,tr("Assessment date: ","Prüfdatum: ")+str(result.get("report_date") or "—"),(76,665,1160,710),b.F["body"],SLATE,max_lines=1)
    b._txt(d,(76,716),tr("Static assessment · available project metadata","Statische Prüfung · verfügbare Projektmetadaten"),b._font(20),SLATE)
    card(im,(72,750,1168,1120))
    d=ImageDraw.Draw(im)
    b._txt(d,(112,790),tr("HEALTH SCORE WITHIN ASSESSED SCOPE","BEWERTUNG IM UNTERSUCHTEN PRÜFUMFANG"),b.F["label"],SLATE)
    valid = isinstance(score,(int,float)) and not isinstance(score,bool) and 0<=score<=100
    b._txt(d,(112,845),f"{score:g}" if valid else "—",b._font(125,True),NAVY)
    if valid:
        right = d.textbbox((112,845),f"{score:g}",font=b._font(125,True))[2]
        b._txt(d,(right+24,895),"/ 100",b._font(52,True),SLATE)
    # A proportional score gauge, not a coverage indicator.
    ring=(825,838,1065,1078)
    d.arc(ring,135,405,fill="#E3EAF2",width=24)
    if valid and score>0:
        d.arc(ring,135,135+270*score/100,fill="#245A91",width=24)
    b._txt(d,(945,948),f"{score:g}" if valid else "—",b._font(48,True),NAVY,anchor="mm")
    b._txt(d,(945,993),"/ 100",b.F["small"],SLATE,anchor="mm")
    b._wrap(d,tr("Rule-based score, not proof of complete coverage.","Regelbasierte Bewertung, kein Nachweis vollständiger Prüfabdeckung."),(112,1030,790,1105),b.F["small"],SLATE,max_lines=2)
    items=[
        (tr("Confirmed findings","Bestätigte Feststellungen"),str(len(findings)),"#EAF3FF"),
        (tr("Priority P1","Priorität P1"),str(sum(f.get("priority")=="P1" for f in findings)),"#FFF4C7"),
        (tr("Runtime validation","Laufzeitvalidierung"),tr("Not established","Nicht nachgewiesen"),"#EDF1F5"),
    ]
    for i,(label,value,tint) in enumerate(items):
        y=1145+i*150
        card(im,(72,y,1050,y+132),18)
        d=ImageDraw.Draw(im)
        d.ellipse((96,y+30,168,y+102),fill=tint)
        if i==0:
            for j in range(3):
                yy=y+49+j*15
                d.line((114,yy,120,yy+5,128,yy-5),fill=NAVY,width=3)
                d.line((135,yy,151,yy),fill=NAVY,width=3)
        elif i==1:
            d.polygon([(132,y+40),(153,y+84),(111,y+84)],outline=NAVY,width=3)
            d.line((132,y+54,132,y+69),fill=NAVY,width=4)
            d.ellipse((130,y+75,134,y+79),fill=NAVY)
        else:
            d.ellipse((113,y+47,151,y+85),outline=NAVY,width=3)
            d.line((132,y+53,132,y+66,142,y+72),fill=NAVY,width=3)
        b._fit_title(d,label,(190,y+16,1020,y+60),26,20,1,NAVY)
        b._fit_title(d,value,(190,y+62,1020,y+116),34,22,1,NAVY)
    from basic_customer_report_v3 import _footer
    _footer(d, "de" if de else "en")
    if result.get("review",{}).get("review_required_count",0):
        b._txt(d,(1168,65),tr("DRAFT","ENTWURF"),b._font(24,True),"#A32929",anchor="ra")
    return im

def executive(result, category_points):
    """Render weighted points, not inferred category quality ratings."""
    de = result.get("language") == "de"
    tr = lambda en, german: german if de else en
    assessment = result.get("assessment", {})
    im = background(interior=True)
    d = ImageDraw.Draw(im)
    brand(d,72,48)
    b._txt(d,(220,95),"Power BI",b.F["h3"],NAVY)
    b._fit_title(d,tr("EXECUTIVE SUMMARY","ZUSAMMENFASSUNG"),(72,200,1168,310),60,38,2,NAVY)
    card(im,(72,335,1168,570))
    d=ImageDraw.Draw(im)
    b._txt(d,(105,360),tr("SCORE WITHIN ASSESSED SCOPE","BEWERTUNG IM UNTERSUCHTEN PRÜFUMFANG"),b.F["label"],SLATE)
    score=assessment.get("score")
    valid=isinstance(score,(int,float)) and not isinstance(score,bool) and 0<=score<=100
    b._txt(d,(105,400),f"{score}/100" if valid else "—",b._font(80,True),NAVY)
    d.line((540,410,540,540),fill="#E3EAF2",width=2)
    b._txt(d,(575,405),tr("ASSESSMENT BASIS","BEWERTUNGSGRUNDLAGE"),b._font(21,True),NAVY)
    b._wrap(d,tr("Rule-based points; not proof of complete coverage.","Regelbasierte Punkte; kein Nachweis vollständiger Prüfabdeckung."),(575,440,1135,545),b.F["body"],SLATE,max_lines=3)
    b._txt(d,(72,610),tr("CATEGORY SCORE POINTS","KATEGORIEPUNKTE"),b.F["label"],NAVY)
    ranked=[]
    for i,(label,points,maximum) in enumerate(category_points):
        y=650+i*100
        card(im,(72,y,1168,y+88),16)
        d=ImageDraw.Draw(im)
        d.ellipse((98,y+19,148,y+69),fill="#EAF3FF")
        cx,cy=123,y+44
        if i==0:
            for dx,dy in [(-12,-10),(12,-10),(0,12)]:
                d.rectangle((cx+dx-5,cy+dy-5,cx+dx+5,cy+dy+5),outline=NAVY,width=2)
            d.line((cx-12,cy-5,cx,cy+7,cx+12,cy-5),fill=NAVY,width=2)
        elif i==1:
            b._txt(d,(cx,cy),"fx",b._font(23,True),NAVY,anchor="mm")
        elif i==2:
            d.arc((cx-14,cy-14,cx+14,cy+14),35,320,fill=NAVY,width=3)
            d.polygon([(cx+12,cy-12),(cx+15,cy),(cx+3,cy-4)],fill=NAVY)
        elif i==3:
            d.arc((cx-15,cy-12,cx+15,cy+18),180,360,fill=NAVY,width=3)
            d.line((cx,cy+3,cx+10,cy-8),fill=NAVY,width=3)
        elif i==4:
            d.rectangle((cx-15,cy-12,cx+15,cy+12),outline=NAVY,width=2)
            d.line((cx-15,cy-4,cx+15,cy-4),fill=NAVY,width=2)
            d.line((cx,cy-4,cx,cy+12),fill=NAVY,width=2)
        else:
            d.ellipse((cx-14,cy-14,cx+14,cy+14),outline=NAVY,width=2)
            d.line((cx-7,cy,cx-2,cy+6,cx+9,cy-7),fill=NAVY,width=3)
        b._fit_title(d,label,(162,y+12,570,y+78),26,20,2,NAVY)
        if isinstance(points,str):
            try:
                points=float(points)
            except ValueError:
                points=None
        valid=isinstance(points,(int,float)) and not isinstance(points,bool) and isinstance(maximum,(int,float)) and maximum>0 and 0<=points<=maximum
        d.rounded_rectangle((600,y+38,980,y+53),7,fill="#E3EAF2")
        if valid:
            ranked.append((points/maximum,label))
        if valid and points>0:
            d.rounded_rectangle((600,y+38,600+max(1,int(380*points/maximum)),y+53),7,fill="#245A91")
        b._txt(d,(1135,y+44),f"{points:g}/{maximum}" if valid else "—",b.F["body_b"],NAVY,anchor="rm")
    y=650+len(category_points)*100+20
    findings=[f for f in assessment.get("findings",[]) if f.get("status","confirmed")=="confirmed"]
    p1=sum(f.get("priority")=="P1" for f in findings)
    card(im,(72,y,1168,y+305))
    d=ImageDraw.Draw(im)
    b._txt(d,(105,y+18),tr("KEY INSIGHTS","ZENTRALE ERKENNTNISSE"),b.F["label"],NAVY)
    for i,(label,value) in enumerate([
        (tr("Confirmed findings","Bestätigte Feststellungen"),str(len(findings))),
        (tr("Priority P1","Priorität P1"),str(p1)),
        (tr("Runtime evidence","Laufzeitnachweis"),tr("Not established","Nicht nachgewiesen"))]):
        x=105+i*345
        d.rounded_rectangle((x,y+62,x+325,y+172),12,fill="#EEF5FC" if i!=1 else "#FFF4D5")
        b._fit_title(d,label,(x+12,y+72,x+313,y+112),23,18,2,SLATE)
        b._fit_title(d,value,(x+12,y+115,x+313,y+164),32,19,2,NAVY)
    if ranked:
        best=max(v for v,_ in ranked)
        labels=[label for v,label in ranked if v==best]
        label=labels[0] if len(labels)==1 else tr(f"{len(labels)} categories tied",f"{len(labels)} Kategorien gleichauf")
        label+=f" ({best:.0%})"
        b._fit_title(d,tr("Highest share of possible points: ","Höchster Anteil möglicher Punkte: ")+label,(105,y+182,1135,y+225),23,17,1,NAVY)
    b._wrap(d,tr("Category points do not measure coverage. Validate semantics and runtime before changes.","Kategoriepunkte messen keine Prüfabdeckung. Semantik und Laufzeit vor Änderungen validieren."),(105,y+232,1135,y+295),b.F["small"],SLATE,max_lines=2)
    from basic_customer_report_v3 import _footer
    _footer(d,"de" if de else "en")
    b._txt(d,(1168,1706),"02",b.F["small"],NAVY,anchor="rs")
    return im

def findings_page(result, findings):
    """Five bounded Basic finding cards; full recommendations remain in PDF."""
    from customer_findings_v2 import customer_finding
    from basic_customer_report_v3 import _footer, _break_long_words
    de = result.get("language") == "de"
    tr = lambda en, german: german if de else en
    im = background(interior=True)
    d = ImageDraw.Draw(im)
    brand(d,72,48)
    b._txt(d,(220,95),"Power BI",b.F["h3"],NAVY)
    b._fit_title(d,tr("DETAILED FINDINGS","DETAILLIERTE FESTSTELLUNGEN"),(72,200,1168,310),60,38,2,NAVY)
    confirmed = [f for f in findings if f.get("status", "confirmed") == "confirmed"][:5]
    total = sum(f.get("status", "confirmed") == "confirmed" for f in result.get("assessment",{}).get("findings",[]))
    b._txt(d,(72,325),tr(f"{len(confirmed)} of {total} confirmed findings",f"{len(confirmed)} von {total} bestätigten Feststellungen"),b.F["small"],SLATE)
    colors = {"P1":("#FCE4E4","#A32929"),"P2":("#FFF0D5","#965A00"),"P3":("#EAF3FF","#245A91"),"P4":("#EDF1F5","#53647B")}
    if not confirmed:
        card(im,(72,385,1168,590))
        d=ImageDraw.Draw(im)
        b._fit_title(d,tr("No confirmed findings","Keine bestätigten Feststellungen"),(100,405,1140,470),32,24,2,NAVY)
        b._wrap(d,tr("This does not establish that the project is free of issues.","Dies belegt keine Fehlerfreiheit des Projekts."),(100,480,1140,565),b.F["body"],SLATE,max_lines=2)
    for i,f in enumerate(confirmed):
        y=385+i*235
        card(im,(72,y,1168,y+220))
        d=ImageDraw.Draw(im)
        priority=f.get("priority")
        tint,ink=colors.get(priority,("#EDF1F5",SLATE))
        d.rounded_rectangle((73,y+10,84,y+210),5,fill=ink)
        d.rounded_rectangle((96,y+18,190,y+68),14,fill=tint)
        b._txt(d,(143,y+43),priority if priority in colors else "—",b.F["body_b"],ink,anchor="mm")
        title,action=customer_finding(f,"de" if de else "en")
        b._fit_title(d,tr("Observation: ","Beobachtung: ")+_break_long_words(title),(210,y+15,1138,y+85),29,20,2,NAVY)
        levels={"critical":tr("Critical","Kritisch"),"high":tr("High","Hoch"),"medium":tr("Medium","Mittel"),"low":tr("Low","Niedrig")}
        severity=levels.get(f.get("severity"),"—")
        effort=levels.get(f.get("effort"),"—")
        for j,(label,value) in enumerate([(tr("Potential impact","Mögliche Auswirkung"),levels.get(f.get("impact"),"—")),(tr("Indicative effort","Geschätzter Aufwand"),effort)]):
            xx=100+j*510
            d.rounded_rectangle((xx,y+88,xx+490,y+119),8,fill="#EEF3F8")
            b._fit_title(d,label+": "+value,(xx+10,y+89,xx+480,y+118),20,16,1,SLATE)
        b._txt(d,(100,y+128),tr("RECOMMENDED VALIDATION","EMPFOHLENE VALIDIERUNG"),b._font(17,True),NAVY)
        b._wrap(d,_break_long_words(action),(100,y+150,1138,y+211),b._font(23),SLATE,spacing=2,max_lines=2)
    _footer(d,"de" if de else "en")
    b._txt(d,(1168,1706),"03",b.F["small"],NAVY,anchor="rs")
    return im

def observed_edges(metadata):
    """Only explicit endpoints matching observed table names; no inferred edges."""
    import re
    tables=set()
    for item in metadata.get("tables") or []:
        name=item if isinstance(item,str) else item.get("name") if isinstance(item,dict) else None
        if isinstance(name,str) and name.strip():
            tables.add(name)
    def endpoint(rel,side):
        value=rel.get(side+"Table")
        if value is not None:
            return value if isinstance(value,str) and value in tables else None
        value=rel.get(side+"Column")
        if not isinstance(value,str):
            return None
        match=re.fullmatch(r"'((?:[^']|'')+)'[.].+",value)
        name=match.group(1).replace("''","'") if match else value.split(".",1)[0] if "." in value else None
        return name if name in tables else None
    edges=set()
    for rel in metadata.get("relationships") or []:
        if isinstance(rel,dict):
            left,right=endpoint(rel,"from"),endpoint(rel,"to")
            if left and right:
                edges.add(tuple(sorted((left,right))))
    return sorted(edges)

def model_page(result):
    """Display observed model inventory and explicit assessment boundaries."""
    from basic_customer_report_v3 import _footer
    de=result.get("language")=="de"
    tr=lambda en,german:german if de else en
    im=background(interior=True)
    d=ImageDraw.Draw(im)
    brand(d,72,48)
    b._txt(d,(220,95),"Power BI",b.F["h3"],NAVY)
    b._fit_title(d,tr("DASHBOARD & MODEL ASSESSMENT","DASHBOARD- UND MODELLPRÜFUNG"),(72,200,1168,340),56,34,2,NAVY)
    analysis=result.get("analysis") or {}
    summary=analysis.get("summary") or {}
    metadata=analysis.get("metadata") or {}
    for i,(label,key) in enumerate([(tr("Tables","Tabellen"),"tables"),(tr("Measures","Kennzahlen"),"measures"),(tr("Relationships","Beziehungen"),"relationships"),("Visuals","visuals")]):
        x=72+(i%2)*555
        y=365+(i//2)*160
        card(im,(x,y,x+541,y+145))
        d=ImageDraw.Draw(im)
        value=summary.get(key)
        if not (isinstance(value,int) and not isinstance(value,bool) and value>=0):
            value=len(metadata[key]) if isinstance(metadata.get(key),list) else "—"
        b._txt(d,(x+25,y+18),label,b.F["label"],SLATE)
        if value == "—":
            b._fit_title(d,tr("Not available","Nicht verfügbar"),(x+25,y+52,x+516,y+125),32,22,2,NAVY)
        else:
            b._txt(d,(x+25,y+52),str(value),b._font(54,True),NAVY)
    card(im,(72,710,1168,1110))
    d=ImageDraw.Draw(im)
    b._txt(d,(100,730),tr("OBSERVED TABLE RELATIONSHIPS","BEOBACHTETE TABELLENBEZIEHUNGEN"),b.F["label"],NAVY)
    edges=observed_edges(metadata)
    if edges:
        for i,(left,right) in enumerate(edges[:3]):
            yy=785+i*85 if len(edges)>1 else 865
            for xx,name in [(100,left),(720,right)]:
                d.rounded_rectangle((xx,yy,xx+410,yy+(64 if len(edges)>1 else 105)),10,fill="#EEF5FC",outline="#C7D6E6",width=2)
                b._fit_title(d,name,(xx+12,yy+6,xx+398,yy+(58 if len(edges)>1 else 99)),25,17,2,NAVY)
            mid=yy+(32 if len(edges)>1 else 52)
            d.line((510,mid,720,mid),fill="#245A91",width=4)
            d.ellipse((609,mid-6,621,mid+6),fill=GOLD)
        note=tr(f"Showing {min(3,len(edges))} of {len(edges)} observed table pairs; no filter direction inferred.",f"{min(3,len(edges))} von {len(edges)} beobachteten Tabellenpaaren; keine Filterrichtung abgeleitet.")
    else:
        note=tr("No verified table pairs available for visualization.","Keine verifizierbaren Tabellenpaare zur Visualisierung verfügbar.")
    b._wrap(d,note,(100,1050 if edges else 800,1138,1098 if edges else 1000),b.F["small"],SLATE,max_lines=2)
    sections=[
        (tr("STATIC MODEL REVIEW","STATISCHE MODELLPRÜFUNG"),tr("Available metadata and selected static indicators; completeness is not established.","Verfügbare Metadaten und ausgewählte statische Hinweise; Vollständigkeit nicht nachgewiesen.")),
        (tr("VALIDATION BOUNDARY","VALIDIERUNGSGRENZEN"),tr("Runtime, KPI semantics, accessibility and user acceptance require further evidence.","Laufzeit, KPI-Semantik, Barrierefreiheit und Anwenderakzeptanz erfordern weitere Nachweise."))]
    for i,(label,body) in enumerate(sections):
        y=1140+i*220
        card(im,(72,y,1168,y+200))
        d=ImageDraw.Draw(im)
        d.rounded_rectangle((96,y+25,110,y+175),6,fill=GOLD if i==1 else "#245A91")
        b._fit_title(d,label,(135,y+20,1138,y+75),30,22,2,NAVY)
        b._wrap(d,body,(135,y+85,1138,y+180),b.F["body"],SLATE,max_lines=3)
    _footer(d,"de" if de else "en")
    b._txt(d,(1168,1706),"04",b.F["small"],NAVY,anchor="rs")
    return im

def action_page(result, findings):
    """Prioritized actions derived from confirmed findings, followed by validation."""
    from customer_findings_v2 import customer_finding
    from basic_customer_report_v3 import _footer, _break_long_words
    de=result.get("language")=="de"
    tr=lambda en,german:german if de else en
    im=background(interior=True)
    d=ImageDraw.Draw(im)
    brand(d,72,48)
    b._txt(d,(220,95),"Power BI",b.F["h3"],NAVY)
    b._fit_title(d,tr("PRIORITIZED ACTION PLAN","PRIORISIERTER MASSNAHMENPLAN"),(72,200,1168,340),56,34,2,NAVY)
    confirmed=[f for f in findings if f.get("status", "confirmed")=="confirmed"]
    confirmed.sort(key=lambda f: {"P1":1,"P2":2,"P3":3,"P4":4}.get(f.get("priority"),9))
    b._txt(d,(72,345),tr("Recommended sequence · validate before implementation","Empfohlene Reihenfolge · vor Umsetzung validieren"),b.F["small"],SLATE)
    for i,f in enumerate(confirmed[:5]):
        y=400+i*175
        card(im,(72,y,1168,y+165))
        d=ImageDraw.Draw(im)
        d.ellipse((96,y+20,154,y+78),fill="#FFF0C0")
        b._txt(d,(125,y+49),str(i+1),b.F["h3"],NAVY,anchor="mm")
        title,action=customer_finding(f,"de" if de else "en")
        priority=f.get("priority")
        prefix=priority+" · " if priority in ("P1","P2","P3","P4") else ""
        b._fit_title(d,prefix+_break_long_words(title),(175,y+15,1138,y+78),27,20,2,NAVY)
        levels={"critical":tr("Critical","Kritisch"),"high":tr("High","Hoch"),"medium":tr("Medium","Mittel"),"low":tr("Low","Niedrig")}
        impact=levels.get(f.get("impact"),"—")
        effort=levels.get(f.get("effort"),"—")
        b._fit_title(d,tr("Impact","Auswirkung")+": "+impact+"    ·    "+tr("Indicative effort","Geschätzter Aufwand")+": "+effort,(175,y+78,1138,y+108),20,16,1,SLATE)
        b._wrap(d,_break_long_words(action),(175,y+112,1138,y+158),b._font(20),SLATE,spacing=2,max_lines=2)
    y=400+min(len(confirmed),5)*175
    card(im,(72,y,1168,y+290))
    d=ImageDraw.Draw(im)
    b._fit_title(d,tr("VALIDATE & REASSESS","VALIDIEREN UND ERNEUT PRÜFEN"),(100,y+15,1138,y+65),28,22,2,NAVY)
    for i,label in enumerate([tr("Validate","Validieren"),tr("Agree scope","Umfang klären"),tr("Test changes","Änderungen testen"),tr("Reassess","Erneut prüfen")]):
        xx=100+i*260
        d.rounded_rectangle((xx,y+75,xx+240,y+215),12,fill="#EEF5FC")
        b._fit_title(d,f"{i+1} · "+label,(xx+8,y+82,xx+232,y+205),23,17,2,NAVY)
        if i<3:
            d.line((xx+241,y+145,xx+259,y+145),fill="#245A91",width=3)
    b._wrap(d,tr("No implementation deadline is implied.","Keine verbindliche Umsetzungsfrist."),(100,y+230,1138,y+270),b.F["small"],SLATE,max_lines=1)
    _footer(d,"de" if de else "en")
    b._txt(d,(1168,1706),"05",b.F["small"],NAVY,anchor="rs")
    return im
