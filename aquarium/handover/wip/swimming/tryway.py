import sys,time; R=sys.argv[1]; sys.path.insert(0,R)
import numpy as np
from aquarium.tools.common import workspace
from aquarium.service.world.terrain import Terrain
from aquarium.service.world.window import Windows
from aquarium.service.world import way as Y
T=Terrain.load(workspace()/"scene"); W=Windows(None)
t=time.time(); Y.now(Y.way(T,[-12,1.2,-6],[12,1.2,-6],.55,1.4,-1.5)); print('compiled in %.0f s'%(time.time()-t),flush=True)
for surf in (3.0,2.0):
    for clear in (.75,.55,.4):
        for z in (4,6,8):
            top=surf-.15-.3; ts=[]; g=Y.way(T,[-12,1.0,-z],[12,1.0,-z],clear,top,-1.5); r=None
            while True:
                a=time.thread_time()
                try: next(g)
                except StopIteration as e: r=e.value; ts.append(time.thread_time()-a); break
                ts.append(time.thread_time()-a)
            ts=np.array(ts)*1e3
            if r:
                p,k=r; v=np.gradient(p,axis=0); h=np.unwrap(np.arctan2(v[:,0],-v[:,2])); s=np.linalg.norm(v,axis=1)
                print(surf,clear,z,'kept %.2f'%k,'n',len(p),'length %.0f'%(s.sum()),'z %.1f..%.1f y %.2f..%.2f'%(p[:,2].min(),p[:,2].max(),p[:,1].min(),p[:,1].max()),'tightest radius %.1f'%(1/np.abs(np.gradient(h)/s).max()),'| yields %d worst %.1f ms total %.0f'%(len(ts),ts.max(),ts.sum()))
            else: print(surf,clear,z,'NONE yields',len(ts),'worst %.1f'%ts.max(),'total %.0f'%ts.sum())
