import sys,time; R=sys.argv[1]; sys.path.insert(0,R)
import numpy as np, numba
from aquarium.service import config
from aquarium.service.world.sim import World
from aquarium.service.world import kicks
w=World(config.built_scene(),1); a=w.animals
for _ in range(60): w.step()
@numba.njit
def none(r): return 0
r=a._rows(); none(r); nobody=np.zeros(0,int)
def best(f,n=400):
    q=[]
    for _ in range(n):
        t=time.perf_counter(); f(); q.append(time.perf_counter()-t)
    return 'best %.0f median %.0f us'%(1e6*min(q),1e6*np.median(q))
print('rows',best(a._rows),'fields',len(r)); print('unbox',best(lambda:none(r)))
z=np.zeros((a.n,3)); print('kicks nobody',best(lambda:kicks.start(r,a.rng,nobody,z,z,w.terrain.arrays)))
