"""stops.py A B HOURS : B against A in stops of scene light (the engine's curve taken back on grey), by place."""
import sys,os; sys.path.insert(0,'/home/gjbm2/dev/screen-machine')
import numpy as np
from PIL import Image
from aquarium.tools import look_tone_sweep as T
D='/mnt/c/Users/Greg/sm-aquarium/renders/private/look/'
x=np.geomspace(1e-5,40,4096).astype(np.float32); T.set_film(); s,_,_=T.G.Grade()(np.ascontiguousarray(np.tile(x,(3,1)).reshape(3,1,-1))); y=np.asarray(s).reshape(-1,3).mean(1) if np.asarray(s).shape[-1]==3 else np.asarray(s).reshape(3,-1).mean(0)
lin=lambda c: np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
yl=np.maximum.accumulate(lin(y))+np.arange(len(y))*1e-12
def load(n):
    a=lin(np.asarray(Image.open(D+n).convert('RGB').resize((1280,720),Image.BOX),float)/255); return np.interp(a@[.2126,.7152,.0722],yl,x)
BOX=dict(l=dict(surface=(.02,.0,.98,.09),water=(.55,.22,.95,.40),big=(.17,.36,.46,.62),near=(.08,.72,.42,.92),right=(.70,.62,.99,.92),sand=(.48,.76,.66,.96)),
         r=dict(surface=(.02,.0,.98,.09),water=(.08,.22,.55,.42),big=(.70,.38,.98,.70),near=(.02,.62,.32,.86),dark=(.55,.82,.80,.97),sand=(.05,.90,.45,.98)))
if __name__=='__main__':
    A,B=sys.argv[1:3]
    for h in sys.argv[3].split(','):
        for w in 'lr':
            a,b=(load('%s_%05.2f_%s.png'%(n,float(h),w)) for n in (A,B)); out=[]
            for k,(x0,y0,x1,y1) in BOX[w].items():
                c=np.s_[int(y0*720):int(y1*720),int(x0*1280):int(x1*1280)]; p,q=a[c],b[c]
                m=lambda v:float(np.exp(np.log(v+2e-4).mean())); out.append('%s %+.2f (dark %+.2f)'%(k,np.log2(q.mean()/p.mean()),np.log2((np.percentile(q,15)+2e-4)/(np.percentile(p,15)+2e-4))))
            print('%5.2f %s '%(float(h),w),'; '.join(out))
