"""Moments a to d, both TVs: how many of the drawn fish are in the picture, and at which level of triangles."""
import numpy as np
from aquarium.service import panes
from aquarium.tools import open_ocean_engine as E, scene_glb as G
f=panes.panes(**G.eye(G.scene_file("open-ocean"))); k=E.kept(); T=(221,48,14)
for m in "abcd":
    r=np.array([a["row"] for a in k[m] if E.FISH.search(a["mesh"])]); p=np.stack([r[:,1],r[:,2],-r[:,0]],1)/100
    for s,v in f.items():
        eye,mid=v["eye"],v["mid"]; g=eye[2]-mid[2]; d=p-eye; z=-d[:,2]; x=d[:,0]/z*g-(mid[0]-eye[0]); y=d[:,1]/z*g-(mid[1]-eye[1])
        see=(z>.1)&(abs(x)<v["width"]/2*1.05)&(abs(y)<v["height"]/2*1.05); far=np.linalg.norm(d,axis=1); L=[int((see&(far>=a)&(far<b)).sum()) for a,b in ((0,5),(5,9),(9,99))]
        print(m,s,"seen",int(see.sum()),"of",len(p),"near/middle/far",L,"-> triangles, five each: %.2f M; nearest %.1f, middle one %.1f m"%(5*sum(a*b for a,b in zip(L,T))/1e6,far[see].min() if see.any() else 0,np.median(far[see]) if see.any() else 0))
