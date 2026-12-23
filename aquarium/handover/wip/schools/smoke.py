import sys,time,numpy as np
from aquarium.service import config
from aquarium.service.world import sim
from aquarium.service.world.sim import World
w=World(config.built_scene(),1)
w.programme.next={k:np.inf for k in w.programme.next}
ms=[]
for n in range(60*40):
    if n==300: print('fus',w.event('fusiliers'))
    if n==1300: print('st',w.event('startle'))
    t=time.thread_time(); w.step(); ms.append(1e3*(time.thread_time()-t))
print(np.percentile(ms,[50,99]),np.mean(ms)); print(w.report())
