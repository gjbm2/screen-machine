import time,numpy as np,sys,json
from aquarium.service.world import open_ocean as O, open_ocean_school as M
T={}
def wrap(o,n):
    f=getattr(o,n)
    def g(*a,**k):
        t=time.thread_time();r=f(*a,**k);T.setdefault(n,[]).append(time.thread_time()-t);return r
    setattr(o,n,g)
w=O.World(None,int(sys.argv[1]))
for _ in range(int(float(sys.argv[2])*60)): w.step()
for n in('_sort','_crowd','_think','_spread','_move','_touch','_write'): wrap(M,n)
wrap(O,'overhead'); wrap(w.sharks,'step'); wrap(w.school,'step') if 0 else None
tick=[];msg=[]
for i in range(900):
    t=time.thread_time(); w.step(); a=time.thread_time(); m=w.message(i,i/60); b=time.thread_time(); tick.append(a-t); msg.append(b-a)
print({k:(round(1e3*np.percentile(v,20),2),round(1e3*np.median(v),2)) for k,v in T.items()})
t=np.array(tick)+msg
print("n",w.school.n,"tick %.2f message %.2f together median %.2f p95 %.2f p99 %.2f"%(1e3*np.median(tick),1e3*np.median(msg),1e3*np.median(t),1e3*np.percentile(t,95),1e3*np.percentile(t,99)),"low third %.2f"%(1e3*np.percentile(t,20)),"calm",w.school.calm_in.mean().round(2), w.report()['school'])
