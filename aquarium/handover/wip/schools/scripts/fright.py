import numpy as np,sys
from aquarium.service.world.sim import World
from aquarium.service.world.school import ESCAPE
from aquarium.service.world.terrain import stand_in
for seed in map(int,sys.argv[1:]):
    w=World("",seed,terrain=stand_in())
    for _ in range(300): w.step()
    before=w.terrain.sample(w.animals.pos)[0]; ok=w.event("startle"); hit=np.zeros(w.cast.n,bool)
    for n in range(90): w.step(); hit|=w.animals.state==ESCAPE
    k=np.flatnonzero(hit); high=[]
    for n in range(60*62):
        w.step()
        if n%60==59: high.append(w.terrain.sample(w.animals.pos[k])[0].mean()/before[k].mean())
    print(seed,ok,len(k),'min4 %.2f h4 %.2f late45 %.2f late60 %.2f'%(min(high[:4]),high[4],max(high[25:45]),max(high[25:60])),np.round(high[::5],2),[p.kind for p in w.passes],flush=True)
