import sys;sys.path.insert(0,'.')
import numpy as np, draw as D
from sea import *; from PIL import Image
z=np.load('../reefold/reef_sdf.npz'); RD,RO,RC=z['dist'].astype(np.float32),z['origin'].astype(float),float(z['cell'])
class B: pass
b=B();b.x,b.y,b.yaw,b.h,b.p,b.r,b.prop=40,7,1.36,0,0,0,0;b.mx,b.my=40,7
sea=Sea(wind=5.2);wk=Wake();ws=D.Wash(np.random.default_rng(0)); W,H=640,360
acc={}
for win,f in (('r','../ref/e_r.png'),('l','../ref/e_l.png')):
    w=D.WINS[win]; eye,ll,lr,ul=[D.cv(w[k]) for k in ('eye','ll','lr','ul')]
    K=D.rocks(W,H,eye,ll,lr,ul,RD,RO,RC,D.SUN); d=K[...,3]; o=np.asarray(Image.open(f).convert('RGB').resize((W,H),Image.BOX)).astype(float)
    Image.fromarray(np.uint8(np.hstack([o,np.repeat(np.clip(d*20,0,255)[...,None],3,2)]))).save('../haze_%s.png'%win)
    D.RD,D.RO,D.RC=RD,RO,RC; D._RC.clear(); img,Sh=D.draw(sea,wk,b,sea.maps(3.),3.,W,1,False,ws,win,raw=True)
    V=D.veils(W,H,eye,ll,lr,ul,D.SUN); T=np.exp(-D.SIG*np.minimum(d,60)[...,None]); black=D.tone(V*(1-T)+D.LUT['sun']*Sh).astype(float); noS=D.tone(V*(1-T)).astype(float); water=D.tone(V+D.LUT['sun']*Sh).astype(float)
    from scipy.ndimage import maximum_filter,minimum_filter
    flat=(maximum_filter(d,5)-minimum_filter(d,5))<0.4
    for a in np.arange(2,12,1.0):
        k=(d>=a)&(d<a+1)&flat&(np.arange(H)[:,None]<H*0.62)
        if k.sum()<150: continue
        g=o[k].sum(1); q=np.argsort(g)[:max(8,len(g)//40)]
        print(win,'%2d m n %5d  engine darkest'%(a,k.sum()),o[k][q].mean(0).astype(int),'black here',black[k][q].mean(0).astype(int),'(no shafts',noS[k][q].mean(0).astype(int),') water',water[k][q].mean(0).astype(int))
