import sys,numpy as np
from aquarium.service.views import windows
from aquarium.service.world.sim import World
from aquarium.service.world.brain import DIVE,HIDE
v=windows(); w=World(sys.argv[1],int(sys.argv[2]),[v['devtest-l'],v['devtest-r']]); f,b,a=w.features,w.brain,w.animals
ev,at,secs=sys.argv[3],float(sys.argv[4]),int(sys.argv[5]); nm=np.array([s['name'] for s in w.cast.species])[w.cast.sp]
for n in range(secs*60):
    if n==int(at*60): print(ev,w.event(ev))
    w.step()
    if n%120==0:
        row=[]
        for g in f.head_of:
            i=b.groups[g]; h=np.isin(b.mode[i],(DIVE,HIDE)); 
            if h.any(): row.append(f"{nm[i[0]][:4]}{g}@{f.side[f.head_of[g][0]]} in {h.sum()}/{len(i)}")
        s=[ (nm[k],np.round(a.pos[k],1).tolist(),bool(w.windows.shows(a.pos[k:k+1],w.terrain)[0])) for k in np.flatnonzero(a.active&np.isin(nm,['reef_shark'])) ]
        if f.outside.any(): s.append(('grouper out',np.round(a.pos[np.flatnonzero(f.outside)[0]],1).tolist()))
        if row or s: print(round(w.t),row,s,int((f.trail>=0).sum()))
