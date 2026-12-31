import numpy as np, time, pathlib
from aquarium.service.world.sim import World
w=World('/mnt/c/Users/Greg/sm-aquarium/unreal/Aquarium/scene',5); a=w.animals; t0=time.time(); ms=[]; top=-9; hop=0
for k in range(1500):
    p=a.pos.copy(); on=a.active.copy(); t=time.thread_time(); w.step(); ms.append((time.thread_time()-t)*1e3)
    both=on&a.active; top=max(top,a.pos[a.active][:,1].max()); hop=max(hop,np.linalg.norm(a.pos[both]-p[both],axis=1).max())
    if time.time()-t0>50: break
print('ticks',k+1,'highest y %.2f'%top,'largest hop %.3f'%hop,'ms p50 %.1f p99 %.1f'%tuple(np.percentile(ms,[50,99])),'active',int(a.active.sum()))
