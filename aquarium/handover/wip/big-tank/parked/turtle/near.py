import numpy as np, sys
from scipy.spatial import cKDTree
from aquarium.service.world import bigtank
w=bigtank.World(None,int(sys.argv[1]),propel=sys.argv[3] if len(sys.argv)>3 else "shark,turtle"); T=float(sys.argv[2])
t=next(a for a in w.animals if getattr(a,"kind","")=="turtle"); big=[(k["name"]+str(i),a) for i,(a,k) in enumerate(zip(w.animals,w.kind)) if a is not t and hasattr(a,"hull")]
last=0
while w.t<T:
    w.step()
    if w.t>8 and w.tick%30==0:
        for n,a in big:
            if np.linalg.norm(a.pos-t.pos)<5:
                d=cKDTree(a.hull()[:,:3]).query(t.hull()[:,:3])[0].min()
                if d<1.0:
                    k=w.ahead.kept[id(t)] if getattr(w,"ahead",None) else [0]*7
                    print("%6.1f turtle %s%d (%.1f %.1f %.1f) sp %.2f w %.2f cl %.2f wants %.2f %.2f | ahead: turn %+.2f climb %+.2f near %.2f wish %.2f | %s %s%s (%.1f %.1f %.1f) sp %.2f w %.2f pitch %.2f half %s ahead %s | skins %.2f"%(w.t,t.do,t.stage,*t.pos,t.speed,t.w,t.pitch,t.want["turn"],t.want["climb"],k[1],k[2],k[5],k[6],n,a.do,getattr(a,"stage",""),*a.pos,a.speed,a.w,a.pitch,np.round(getattr(a,"half",(0,0,0)),2),bool(getattr(a,"ahead",None)),d),flush=True)
