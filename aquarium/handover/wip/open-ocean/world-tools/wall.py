"""How much water shows through the thick of a school, by one rule for a photograph and for ours: the water's colour is a smooth surface fitted to what lies
outside the school; a point inside is water if it is within twice the outside's own scatter of it. python wall.py IMG 'polygon x,y;..' [exclude 'x0,y0,x1,y1;..'] OUT"""
import sys,numpy as np
from PIL import Image,ImageDraw
def measure(im,poly,excl=(),shrink=.72,out=None):
    a=np.asarray(im.convert("RGB"),float); H,W=a.shape[:2]
    def mask(pts):
        m=Image.new("L",(W,H)); ImageDraw.Draw(m).polygon([tuple(p) for p in pts],fill=1); return np.asarray(m)>0
    poly=np.array(poly,float); c=poly.mean(0)
    big,core=mask(c+(poly-c)*1.06),mask(c+(poly-c)*shrink)
    ok=np.ones((H,W),bool)
    for x0,y0,x1,y1 in excl: ok[int(y0):int(y1),int(x0):int(x1)]=False
    y,x=np.mgrid[0:H,0:W]; u,v=x/W*2-1,y/H*2-1
    B=np.stack([u**i*v**j for i in range(4) for j in range(4-i)],-1)
    o=~big&ok
    fit=[np.linalg.lstsq(B[o],a[...,k][o],rcond=None)[0] for k in range(3)]
    bg=np.stack([B@f for f in fit],-1)
    d=np.abs(a-bg); s=np.maximum(np.percentile(d[o],80,axis=0),6)
    w=(d<2*s).all(-1)&core&ok
    if out:
        b=a.copy(); b[w]=[255,60,60]; b[~(core&ok)]*=.5
        Image.fromarray(np.concatenate([a,b,bg.clip(0,255)],1).astype(np.uint8)).save(out)
    return w.sum()/(core&ok).sum(), s
if __name__=="__main__":
    im=Image.open(sys.argv[1]); P=[tuple(map(float,q.split(","))) for q in sys.argv[2].split(";")]
    E=[tuple(map(float,q.split(","))) for q in sys.argv[3].split(";") if q]
    print(measure(im,P,E,out=sys.argv[4]))
