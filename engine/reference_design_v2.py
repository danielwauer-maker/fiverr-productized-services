"""Reference-inspired artwork; no assessment data is embedded in the design."""
from PIL import Image, ImageDraw, ImageFilter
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
    im.paste(shadow.filter(ImageFilter.GaussianBlur(12)),(0,0),shadow.filter(ImageFilter.GaussianBlur(12)))
    ImageDraw.Draw(im).rounded_rectangle(bounds,radius,fill="#FFFFFF",outline="#E3EAF2",width=2)

def brand(draw,x,y):
    for i,height in enumerate((48,80,118)):
        draw.rounded_rectangle((x+i*42,y+118-height,x+i*42+35,y+118),7,fill=GOLD)
