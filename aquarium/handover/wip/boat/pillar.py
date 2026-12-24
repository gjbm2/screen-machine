import sys;sys.path.insert(0,'.')
import numpy as np, draw as D
from sea import *; from PIL import Image
z=np.load('../reefold/reef_sdf.npz'); D.RD,D.RO,D.RC=z['dist'].astype(np.float32),z['origin'].astype(float),float(z['cell'])
class B: pass
b=B();b.x,b.y,b.yaw,b.h,b.p,b.r,b.prop=40,7,1.36,0,0,0,0;b.mx,b.my=40,7
sea=Sea(wind=5.2);wk=Wake();ws=D.Wash(np.random.default_rng(0)); W,H=1280,720
o=Image.open('../ref/e_r.png').convert('RGB'); print(o.size); o.crop((760,260,1240,760)).resize((960,1000)).save('../pillar.png')
o=np.asarray(o.resize((W,H),Image.BOX)).astype(float)
img,Sh=D.draw(sea,wk,b,sea.maps(3.),3.,W,1,False,ws,'r',raw=True); K=D._RC['r']; d=K[...,3]
w=D.WINS['r']; eye,ll,lr,ul=[D.cv(w[k]) for k in ('eye','ll','lr','ul')]; V=D.veils(W,H,eye,ll,lr,ul,D.SUN)
T=np.exp(-D.SIG*np.minimum(d,60)[...,None]); bl=D.tone(V*(1-T)+D.LUT['sun']*Sh).astype(int); mine=D.tone(img+D.LUT['sun']*Sh).astype(int)
for y in (190,205,220,240,260,280,300):
    x0,x1=420,480; r=o[y-4:y+4,x0:x1].mean(0); i=int(np.argmin(gaussian:=np.convolve(r.sum(1),np.ones(5)/5,'same')[3:-3]))+3
    print(y,'dark at x',x0+i,'engine',r[i].astype(int),'d %.1f'%d[y,x0+i],'black, mine',bl[y,x0+i],'| water at 390: engine',o[y-4:y+4,385:395].mean((0,1)).astype(int),'mine',mine[y-4:y+4,385:395].mean((0,1)).astype(int))
