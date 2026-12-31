"""grid.py: a photograph's part enlarged with a body-length grid. s aft of the snout, y up from it; (snout px, tail px, facing) in the 1024 picture."""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
REF={'st015':('realref/sandtiger/015.jpg',(956,350),(42,238)),'bt000':('realref/blacktip/000.jpg',(848,491),(90,422)),
     'st055':('realref/sandtiger/055.jpg',(369,467),(977,345)),'bt011':('realref/blacktip/011.jpg',(775,349),(115,272))}
def view(key,s0,s1,y0,y1,out,W=1500,curves=()):
    f,a,b=REF[key]; im=Image.open(f).convert('RGB'); L=abs(b[0]-a[0]); d=np.sign(b[0]-a[0])
    k=W/(s1-s0); H=int((y1-y0)*k)
    # tail always to the left in the view
    def src(px,py): s=s1-px/k; y=y1-py/k; return a[0]+d*s*L, a[1]-y*L
    x0,yy0=src(0,0); x1,yy1=src(W,H)
    m=im.transform((W,H),Image.AFFINE,((x1-x0)/W,0,x0,0,(yy1-yy0)/H,yy0),Image.BICUBIC); g=ImageDraw.Draw(m)
    fo=ImageFont.load_default()
    for v in np.arange(np.ceil(s0*50),s1*50+.01)/50:
        x=(s1-v)*k; big=round(v*50)%5==0; g.line((x,0,x,H),fill=(255,255,0) if big else (190,190,190),width=1); g.text((x+2,2),'%.2f'%v,fill=(255,255,255))
    for v in np.arange(np.ceil(y0*50),y1*50+.01)/50:
        y=(y1-v)*k; big=round(v*50)%5==0; g.line((0,y,W,y),fill=(255,255,0) if big else (190,190,190),width=1); g.text((2,y+1),'%.2f'%v,fill=(255,255,255))
    for c,col in curves:
        g.line([((s1-p[0])*k,(y1-p[1])*k) for p in c],fill=col,width=3)
    m.save(out); return m
if __name__=='__main__':
    view('st015',.66,1.01,-.11,.14,'shape/g_st_tail.png'); view('st015',.40,.75,-.10,.16,'shape/g_st_mid.png'); view('st015',0,.42,-.11,.10,'shape/g_st_front.png')
    view('bt000',.64,1.01,-.16,.12,'shape/g_bt_tail.png'); view('bt000',.24,.68,-.10,.18,'shape/g_bt_mid.png'); view('bt000',0,.44,-.20,.12,'shape/g_bt_front.png')
