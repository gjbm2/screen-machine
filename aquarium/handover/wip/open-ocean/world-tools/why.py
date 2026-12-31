import time,json,numpy as np
from aquarium.service.world import open_ocean_school as M
T={}
def wrap(n):
    f=getattr(M,n)
    def g(*a):
        t=time.thread_time();r=f(*a);T.setdefault(n,[]).append(time.thread_time()-t);return r
    setattr(M,n,g)
wrap('_think'); wrap('_sort')
row={"count":16000,"apart":0.95,"near":0.68,"skin":0.5,"depth":[0.5,3.4],"water":[-4.4,4.4,-8.0,-2.8]}
s=M.School(row,1)
H=np.array([[0,-.5,-5.5,1,0,0,1.05,.23,1.,1.]])
for k in range(30):
    T.clear(); s.settle(.5) if k%2 else [s.step(1/60,H) for _ in range(30)]
    if k%3==0: print(k, {a:(round(1e3*np.median(v),2),round(1e3*np.max(v),1)) for a,v in T.items()}, "cell %.3f dim %s calm %.2f near %.3f met? fear %.2f maxbox %d"%(s.cell,s.dim,s.calm_in.mean(),np.median(s.near),s.fear.mean(),np.diff(s.start[:s.dim.prod()+1]).max()),flush=True)
