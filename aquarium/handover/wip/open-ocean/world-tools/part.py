"""part.py [seed] [secs]: the parts of a tick, each called many times on the same moment: the shortest is the work, the rest is the machine's."""
import time,sys,copy,numpy as np
from aquarium.service.world import open_ocean as O, open_ocean_school as M
w=O.World(None,int(sys.argv[1]))
while w.t<float(sys.argv[2]): w.step()
T={}
def wrap(o,n):
    f=getattr(o,n)
    def g(*a,**k):
        t=time.thread_time_ns();r=f(*a,**k);T.setdefault(n,[]).append((time.thread_time_ns()-t)/1e6);return r
    setattr(o,n,g)
for n in('_sort','_copy','_crowd','_think','_spread','_move','_touch','_write'): wrap(M,n)
wrap(O,'overhead'); wrap(w.sharks,'step')
tick=[];msg=[];calm=[];wary=[]
for i in range(1200):
    t=time.thread_time_ns(); w.step(); a=time.thread_time_ns(); w.message(i,i/60); b=time.thread_time_ns(); tick.append((a-t)/1e6); msg.append((b-a)/1e6)
    if i%60==0: calm.append((w.school.calm_in==2).mean()); wary.append((w.school.fear>.3).mean())
often={'_sort':.5,'_copy':.5,'_crowd':1/6,'overhead':1/12}
s=0
for k,v in T.items():
    q=np.percentile(v,[5,25,50]).round(2); print("%-9s p5 %.2f p25 %.2f p50 %.2f  a tick %.2f"%(k,*q,q[1]*often.get(k,1))); s+=q[1]*often.get(k,1)
t=np.array(tick)+msg
print("n",w.school.n,"sum of parts at p25 %.2f"%s,"tick p5 %.2f p25 %.2f p50 %.2f | message p5 %.2f p25 %.2f p50 %.2f | together p25 %.2f p50 %.2f p95 %.2f"%(*np.percentile(tick,[5,25,50]),*np.percentile(msg,[5,25,50]),*np.percentile(t,[25,50,95])),"calm %.2f fear %.2f"%(np.mean(calm),np.mean(wary)),flush=True)
