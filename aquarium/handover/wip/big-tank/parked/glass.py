"""The test's own run (test_bigtank.run) on a scene and a seed, but it says who is past the glass or in another, when, and what they were doing."""
import sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from aquarium.service.world import bigtank as B
from aquarium.service.tests.test_bigtank import VIEWS
seed=int(sys.argv[1]); w=B.World(None,seed,VIEWS,scene=Path(sys.argv[2]) if len(sys.argv)>2 else B.SCENE)
ask=list(w.events); most={}; trail={}; touch=(9,None); said={}
for n in range(9*3600):
    w.step()
    if n>3600 and n%60==0:
        w.next={k:1e9 for k in w.next}
        was=list(ask); ask=[e for e in ask if not w.event(e)]
        for e in was:
            if e not in ask: print(f"  {w.t:6.1f} s asked {e}",flush=True)
        if not ask and not any(a.busy() for a in w.animals): break
    if n%15==0:
        hs=[a.hull()[:,:3] for a in w.animals]
        for i,(a,h) in enumerate(zip(w.animals,hs)):
            z=float(h[:,2].max()); name=w.kind[i]["name"]+str(i)
            trail.setdefault(i,[]).append((round(w.t,2),a.do,round(z,2),[round(float(x),2) for x in a.pos],round(float(np.linalg.norm(getattr(a,"vel",np.zeros(3)))),2)))
            if z>most.get(name,(-9,))[0]: most[name]=(round(z,3),a.do,round(w.t,1))
            if z>-.02 and w.t>said.get(i,-9)+5:
                said[i]=w.t; print(f"PAST THE GLASS {name} {z:.3f} at {w.t:.1f} s doing {a.do}; before:",*trail[i][-16::3],sep="\n     ",flush=True)
        for i in range(len(hs)):
            for j in range(i+1,len(hs)):
                if np.linalg.norm(w.animals[i].pos-w.animals[j].pos)<4.5:
                    d=float(cKDTree(hs[i]).query(hs[j])[0].min())
                    if d<touch[0]: touch=(round(d,3),w.kind[i]["name"],w.animals[i].do,w.kind[j]["name"],w.animals[j].do,round(w.t,1))
print("seed",seed,"ended",round(w.t),"s; nearest glass by animal:",most,"\n nearest two:",touch,"never begun:",ask,flush=True)
