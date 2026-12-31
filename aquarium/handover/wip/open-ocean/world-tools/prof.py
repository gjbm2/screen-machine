import time,numpy as np,sys,json
import os
if os.environ.get("OLD"): import old_school as M
else: from aquarium.service.world import open_ocean_school as M
T={}
def wrap(n):
    f=getattr(M,n)
    def g(*a):
        t=time.thread_time();r=f(*a);T.setdefault(n,[]).append(time.thread_time()-t);return r
    setattr(M,n,g)
s=M.School(json.loads(sys.argv[1]),3); s.settle(float(sys.argv[2]))
for n in('_sort','_crowd','_think','_spread','_move'): wrap(n)
s.settle(5)
print(s.report()); print({k:(round(1e3*np.median(v),2),len(v)) for k,v in T.items()}, 'ms by clock',np.median(s.ms))
