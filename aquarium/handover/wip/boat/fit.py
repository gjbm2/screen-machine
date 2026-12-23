import sys;sys.path.insert(0,'.')
import numpy as np
from sea import *; import draw as D
from PIL import Image
class B: pass
b=B();b.x,b.y,b.yaw,b.h,b.p,b.r,b.prop=40,7,1.36,0,0,0,0;b.mx,b.my=40,7
sea=Sea(wind=5.2);wk=Wake();ws=D.Wash(np.random.default_rng(0)); rows=[]
for win,f,xs in (('r','../ref/e_r.png',(0.05,0.60)),('l','../ref/e_l.png',(0.42,0.60))):
    img,S=D.draw(sea,wk,b,sea.maps(3.),3.,320,1,False,ws,win,raw=True); H=img.shape[0]
    o=np.asarray(Image.open(f).convert('RGB').resize((320,H),Image.BOX)).astype(float); a,c=int(xs[0]*320),int(xs[1]*320)
    for y in range(0,int(H*0.2),6): rows.append((np.median(img[y:y+6,a:c],(0,1)),S[y:y+6,a:c].mean((0,1)),o[y:y+6,a:c].mean((0,1)),win,y/H))
V=np.array([r[0] for r in rows]);S=np.array([r[1] for r in rows]);O=np.array([r[2] for r in rows]); best=(1e9,)
for g in np.geomspace(1,30,50):
    for s in np.geomspace(0.05,30,50):
        D.LUT['gain']=g; e=np.abs(D.tone(V+s*S).astype(float)-O).mean()
        if e<best[0]: best=(e,g,s)
for s in (0.2,0.35,0.5,0.7,0.9,1.2,1.7):
    es=[]
    for g in np.geomspace(1,8,60):
        D.LUT['gain']=g; es.append((np.abs(D.tone(V+s*S).astype(float)-O).mean(),g))
    print('sun %.2f'%s,'err %.1f gain %.2f'%min(es), 'share of the light that is beams %.2f'%((s*S)[:,1].mean()/(V+s*S)[:,1].mean()))
print(best); D.LUT['gain']=best[1]; Q=D.tone(V+best[2]*S)
for r,q in zip(rows,Q): print(r[3],round(r[4],2),r[2].astype(int),q)
