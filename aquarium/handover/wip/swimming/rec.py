import sys; sys.path.insert(0,sys.argv[1])
import numpy as np
from aquarium.service import protocol as P
from aquarium.service.world.compiled import records
from aquarium.service.world.sim import World
from aquarium.service.world.terrain import stand_in
w=World("",3,terrain=stand_in()); w.event("fusiliers")
for _ in range(300): w.step()
a=w.animals; r=records(a); q=P.records(a.pos,a.yaw,a.pitch,a.roll,a.phase,a.pect,a.amp,a.pamp,a.bend,a.bends.K,np.where(a.active,0,1)|np.where(a.teleported,2,0))
k=a.active
for f in P.REC.names: print(f, np.abs(r[f][k].astype(float)-q[f][k].astype(float)).max(), end='; ')
print((r['flags']==q['flags']).all(), len(w.message(0,1.0)))
