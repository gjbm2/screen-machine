import time, numpy as np
from aquarium.service.world import bigtank
w=bigtank.World(None,5,propel="shark,turtle"); t=next(a for a in w.animals if getattr(a,"kind","")=="turtle"); water=next(x for x in w.waters if type(x).__module__.endswith("turtle_swim"))
A,B=[],[]
def wrap(o,n,L):
    f=getattr(o,n)
    def g(*a,**k):
        c=time.perf_counter(); r=f(*a,**k); L.append(time.perf_counter()-c); return r
    setattr(o,n,g)
wrap(t,"step",A); wrap(water,"step",B)
for i in range(3600): w.step()
A,B=np.array(A[300:])*1e3,np.array(B[300:])*1e3; T=A+B[:len(A)]
print("room",t.room,"ahead",t.ahead is not None,"| wishes+look-ahead mean %.3f p50 %.3f p99 %.3f | water mean %.3f | together mean %.3f p50 %.3f p99 %.3f max %.2f ms"%(A.mean(),np.median(A),np.percentile(A,99),B.mean(),T.mean(),np.median(T),np.percentile(T,99),T.max()))
