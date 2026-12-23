"""spike.py ROOT SEED SECS events : where the long steps come from: garbage collection, context switches, page faults"""
import sys,time,gc,resource; R=sys.argv[1]; sys.path.insert(0,R)
import numpy as np
from aquarium.service import config
from aquarium.service.world.sim import World
t0=time.perf_counter(); w=World(config.built_scene(),int(sys.argv[2])); print('built',round(time.perf_counter()-t0,1),'objects',len(gc.get_objects()),'gc',gc.get_threshold(),gc.get_count())
if 'freeze' in sys.argv: gc.collect(); gc.freeze()
log=[]; T=[0]
def cb(ph,info):
    if ph=='start': T[0]=time.perf_counter()
    else: log.append((info['generation'],1e3*(time.perf_counter()-T[0])))
gc.callbacks.append(cb)
for _ in range(120): w.step()
for e in [e for e in sys.argv[4].split(',') if e and e!='freeze']: w.event(e)
log.clear(); rows=[]
for i in range(int(float(sys.argv[3])*60)):
    n=len(log); r=resource.getrusage(resource.RUSAGE_THREAD); a,b=time.thread_time(),time.perf_counter()
    w.step(); w.message(i,w.t)
    c,d=1e3*(time.thread_time()-a),1e3*(time.perf_counter()-b); q=resource.getrusage(resource.RUSAGE_THREAD)
    rows.append((d,c,sum(x[1] for x in log[n:]),q.ru_nivcsw-r.ru_nivcsw,q.ru_minflt-r.ru_minflt,i%2))
    time.sleep(max(0,1/60-d/1e3))
r=np.array(rows); print('wall p50 %.2f p99 %.2f  cpu p50 %.2f p99 %.2f'%(*np.percentile(r[:,0],[50,99]),*np.percentile(r[:,1],[50,99])))
for g in (0,1,2):
    x=[t for G,t in log if G==g]; print('gc gen',g,len(x),'worst %.1f mean %.2f ms'%((max(x),np.mean(x)) if x else (0,0)))
print('longest: wall cpu gc switches faults odd'); print(r[np.argsort(-r[:,0])[:14]].round(1))
for p in (0,1): print('odd' if p else 'even', np.percentile(r[r[:,5]==p,1],[50,90,99]).round(2))
