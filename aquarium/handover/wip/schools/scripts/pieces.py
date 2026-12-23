"""which piece of the planner's work is long: ms (best of 3) by the line it stopped at"""
import collections,time,numpy as np
from plans import *
T=Terrain.load(config.built_scene()); w=World('',1,TWO,terrain=T)
import inspect
def at(g):
    s=[]
    while g is not None and getattr(g,'gi_frame',None) is not None:
        s.append('%s:%d'%(g.gi_code.co_name,g.gi_frame.f_lineno)); g=g.gi_yieldfrom
    return ' > '.join(s)
ways=w.programme.ways; best=None
def run():
    out=[]
    for key in ways.STANDING:
        ways.rng=np.random.default_rng(5); g=ways._best((ways.STANDING[key],KINDS[ways.STANDING[key]].get('pause',(None,))[0],None,None,False),2,6)
        prev='start'
        while True:
            t=time.thread_time()
            try: next(g); a=at(g)
            except StopIteration: a='end'
            out.append((prev+' -> '+a.split(' > ')[-1],1e3*(time.thread_time()-t))); prev=a.split(' > ')[-1]
            if a=='end': break
    return out
R=[run() for _ in range(4)]; ms=np.min([[x[1] for x in r] for r in R],0); names=[x[0].split(' ',1)[1] if 0 else x[0] for x in R[0]]
D=collections.defaultdict(list)
for n,m in zip(names,ms): D[n].append(m)
print('pieces',len(ms),'p50 %.2f p99 %.2f max %.2f'%(*np.percentile(ms,[50,99]),ms.max()))
for k,v in sorted(D.items(),key=lambda kv:-max(kv[1]))[:14]: print('%-40s n %4d p50 %.2f max %.2f'%(k,len(v),np.median(v),max(v)))
