import numpy as np
from PIL import Image
from aquarium.tools import bigtank_shark as S
D='/tmp/claude-1000/s/509632751876/scratchpad/shape/'
a,b=(np.asarray(Image.open(D+f),int) for f in ('v4.png_sandtiger.png','v5_sandtiger.png')); print('pixels differing',(abs(a-b).max(2)>0).sum())
f,h=S.EDGES['sandtiger']['pectoral']
for side in (1,-1):
    for fr in (0,.15):
        at,_,u,v=S._fin(f,h,np.random.default_rng([S.KINDS['sandtiger'].seed if hasattr(S.KINDS['sandtiger'],'seed') else 5,18,side+1]),90,40,.13,.08,fr); e=at[:,-1]
        print(side,fr,np.round(e[50:90:3],4).tolist())
m=S.shape('sandtiger'); P=m['points']; F=m['faces']; fl=m['flat']; sk=m['skin']
from PIL import ImageDraw
pel=(sk<0)&(fl[:,0]>=1)&(P[:,0]>.03)&(P[:,2]+S.PIVOT>.5); pec=(sk<0)&(fl[:,0]>=1)&(P[:,0]>.05)&(P[:,2]+S.PIVOT<.5)
im=Image.new('RGB',(1500,900),'white'); d=ImageDraw.Draw(im)
for j,w in enumerate((pec,pel)):
    f=F[w[F].all(1)]; q=P[:,[2,0]].copy(); lo=q[w].min(0); q=(q-lo)*(5000 if j==0 else 6500)+[30+j*750,30]
    for t in f: d.polygon([tuple(p) for p in q[t]],fill=(150,120,90),outline=(90,70,50))
im.save(D+'dent.png')
