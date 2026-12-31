import time,sys,numpy as np
from aquarium.service.world import open_ocean_school as M
rec={}
def wrap(n):
    f=getattr(M,n)
    def g(*a):
        rec[n]=(f,a); return f(*a)
    setattr(M,n,g)
wrap('_think'); wrap('_move')
s=M.School({"count":16000},1); 
t0=time.time()
for k in range(3):
    s.settle(.3)
    f,a=rec['_think']
    v=[]
    for r in range(12):
        t=time.perf_counter(); f(*a); v.append(1e3*(time.perf_counter()-t))
    print(k,"think",np.round(v,1),"calm",s.calm_in.mean().round(2),"cell",round(s.cell,3))
print("wall",time.time()-t0)
