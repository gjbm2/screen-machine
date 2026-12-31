"""fright2.py ROOT SEEDS..: the fright test with the shoal and the fright's own chances the same whatever the tree: shoal number seed % shoals"""
import sys,logging; sys.path.insert(0,sys.argv[1]); logging.disable(logging.CRITICAL)
import numpy as np
from aquarium.service.world.sim import World
from aquarium.service.world.school import ESCAPE
from aquarium.service.world.terrain import stand_in
flat=stand_in()
for s in map(int,sys.argv[2:]):
    w=World("",s,terrain=flat); a=w.animals
    for _ in range(300): w.step()
    alt=lambda: w.terrain.sample(a.pos)[0]
    before=alt(); big=[(n,g) for n in ("anthias","chromis") for g in np.unique(w.cast.group[w.cast.slots(n)])]
    name,g=big[s%len(big)]; r=np.random.default_rng(1000+s); k=w.brain.groups[g]; k=k[r.random(len(k))<0.9]; k=k[a.active[k]&~w.night.abed[k]]
    off=a.base[k]-a.base[r.choice(k)]
    w.school.fright(k,np.linalg.norm(off,axis=1)/3.5+r.uniform(0.02,0.22,len(k)),np.arctan2(off[:,0],-off[:,2]))
    hit=np.zeros(w.cast.n,bool)
    for n in range(90): w.step(); hit|=a.state==ESCAPE
    h=np.flatnonzero(hit); high=[]; hold=[]
    for n in range(2700):
        w.step()
        if n%60==59: high.append(alt()[h].mean()/before[h].mean())
        if n>=1500 and n%30==0: hold.append((~a.go[h]&~a.steered[h]&(a.roam[h]<=0)&~a.keep[h]&~a.asleep[h]).mean())
    print(sys.argv[1][-4:],"seed",s,name,int(g),"asked",len(k),"fled",len(h),"lowest %.2f, at 5 s %.2f, highest after 25 s %.2f mean after 25 s %.2f holding still %.3f before %.3f"%(min(high[:4]),high[4],max(high[25:]),np.mean(high[25:]),np.mean(hold),before[h].mean()),flush=True)
