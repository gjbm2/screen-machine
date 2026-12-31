"""fright.py ROOT ROVE|- SEEDS..: the fright test's numbers, seed by seed"""
import sys,logging; sys.path.insert(0,sys.argv[1]); logging.disable(logging.CRITICAL)
import numpy as np
from aquarium.service.world import animals
if sys.argv[2]!="-": animals.ROVE=float(sys.argv[2])
from aquarium.service.world.sim import World
from aquarium.service.world.school import ESCAPE
from aquarium.service.world.terrain import stand_in
flat=stand_in()
for s in map(int,sys.argv[3:]):
    w=World("",s,terrain=flat)
    for _ in range(300): w.step()
    before=w.terrain.sample(w.animals.pos)[0]; assert w.event("startle"); hit=np.zeros(w.cast.n,bool)
    for n in range(90): w.step(); hit|=w.animals.state==ESCAPE
    k=np.flatnonzero(hit); high=[]
    for n in range(2700):
        w.step()
        if n%60==59: high.append(w.terrain.sample(w.animals.pos[k])[0].mean()/before[k].mean())
    print(sys.argv[1][-4:],sys.argv[2],"seed",s,"fled",len(k),"lowest %.2f, at 5 s %.2f, highest after 25 s %.2f"%(min(high[:4]),high[4],max(high[25:])),flush=True)
