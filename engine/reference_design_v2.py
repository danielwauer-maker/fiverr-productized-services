"""Reference-inspired artwork; no assessment data is embedded in the design."""
from PIL import Image, ImageDraw, ImageFilter
import textwrap
import basic_image_report as b

NAVY = "#07152F"
GOLD = "#F5C400"
SLATE = "#53647B"

def _curve(points, steps=100):
    a,c,d,e = points
    return [tuple(round((1-t)**3*a[k]+3*(1-t)**2*t*c[k]+3*(1-t)*t*t*d[k]+t**3*e[k]) for k in (0,1)) for t in (i/steps for i in range(steps+1))]

def background():
    w,h=b.W,b.H
    im=Image.new("RGB",(w,h),"#FCFDFE")
    d=ImageDraw.Draw(im)
    d.polygon(_curve([(int(w*.57),0),(int(w*.88),int(h*.12)),(int(w*.72),int(h*.36)),(w,int(h*.48))])+[(w,0)],fill="#EEF5FC")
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
    findings = [f for f in assessment.get("findings", []) if f.get("status") == "confirmed"]
    score = assessment.get("score")
    im = background()
    d = ImageDraw.Draw(im)
    brand(d,72,65)
    b._txt(d,(220,110),"Power BI",b._font(40,True),NAVY)
    titles = {
        "basic":tr("QUICK AUDIT","KURZPRÜFUNG"),
        "standard":tr("HEALTH AUDIT","HEALTH AUDIT"),
        "premium":tr("COMPLETE ASSESSMENT","UMFASSENDE PRÜFUNG"),
    }
    b._txt(d,(72,230),"POWER BI",b._font(100,True),NAVY)
    b._fit_title(d,titles[result["package"]],(72,345,1168,510),92,48,2,NAVY)
    b._txt(d,(76,530),tr("Dashboard & Model Quality Assessment","Dashboard- und Modellprüfung"),b._font(32),SLATE)
    d.rectangle((76,590,160,597),fill=GOLD)
    project = str(result.get("project_name") or tr("Power BI project","Power-BI-Projekt"))
    b._wrap(d," ".join(p for w in project.split() for p in textwrap.wrap(w,25)),(76,620,1160,700),b._font(30,True),NAVY,max_lines=2)
    b._wrap(d,str(result.get("report_date") or ""),(76,710,1160,755),b.F["body"],SLATE,max_lines=1)
    card(im,(72,795,1168,1120))
    d=ImageDraw.Draw(im)
    b._txt(d,(112,825),tr("HEALTH SCORE WITHIN ASSESSED SCOPE","BEWERTUNG IM UNTERSUCHTEN PRÜFUMFANG"),b.F["label"],SLATE)
    valid = isinstance(score,(int,float)) and not isinstance(score,bool) and 0<=score<=100
    b._txt(d,(112,875),str(score) if valid else "—",b._font(125,True),NAVY)
    if valid:
        right = d.textbbox((112,875),str(score),font=b._font(125,True))[2]
        b._txt(d,(right+24,925),"/ 100",b._font(52,True),SLATE)
    b._wrap(d,tr("Rule-based score, not proof of complete coverage.","Regelbasierte Bewertung, kein Nachweis vollständiger Prüfabdeckung."),(112,1040,1128,1100),b.F["small"],SLATE,max_lines=2)
    items=[
        (tr("Confirmed findings","Bestätigte Feststellungen"),str(len(findings)),"#EAF3FF"),
        (tr("Priority P1","Priorität P1"),str(sum(f.get("priority")=="P1" for f in findings)),"#FFF4C7"),
        (tr("Runtime validation","Laufzeitvalidierung"),tr("Not established","Nicht nachgewiesen"),"#E6F7EA"),
    ]
    for i,(label,value,tint) in enumerate(items):
        x=72+i*370
        card(im,(x,1160,x+356,1430))
        d=ImageDraw.Draw(im)
        d.ellipse((x+24,1184,x+84,1244),fill=tint)
        b._txt(d,(x+54,1214),str(i+1),b.F["h3"],NAVY,anchor="mm")
        b._fit_title(d,label,(x+24,1260,x+332,1335),26,20,2,NAVY)
        b._fit_title(d,value,(x+24,1340,x+332,1410),36,21,2,NAVY)
    from basic_customer_report_v3 import _footer
    _footer(d, "de" if de else "en")
    return im
