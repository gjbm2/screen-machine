"""the programme's own clocks over 200 days of daylight, with visits as long as seen.py found them"""
import numpy as np
from types import SimpleNamespace
from aquarium.service.world.programme import Programme,SIZES
from aquarium.service.world import EVENTS
LAST={'river':85,'far school':300,'fusiliers':75,'trevally':95,'shark':50,'eagle_ray':50,'surgeonfish':80}
class W:
    def __init__(s,seed): s.t=0.; s.rng=np.random.default_rng(seed); s.passes=[]; s.night=SimpleNamespace(level=0.,visits=dict.fromkeys(EVENTS,1))
class V:
    def __init__(s,e): s.e=e
    def going(s,w): return w.t>=s.e
log=[]; H=0
for seed in range(20):
    w=W(seed); p=Programme(w); p.ways.step=lambda:None; p._startle=lambda:True; w.brain=SimpleNamespace(call_client=lambda:True)
    def visit(kind,count=None,wait=False):
        log.append((kind,count or 0)); w.passes=[V(w.t+LAST[kind])]; return True
    p._visit=visit
    for s in range(24*3600*2):
        w.t=s*.5*1.0
        w.passes=[q for q in w.passes if q.e>w.t]; p.step()
    H+=24
k=np.array([a for a,_ in log]); n=np.array([b for _,b in log]); f=np.isin(k,['river','far school','fusiliers'])
print('an hour, of',H,': visits %.1f; fusiliers %.2f; more than 120 %.2f; 300 or more %.2f; 600 or more %.2f; as a far school %.2f'%(len(k)/H,f.sum()/H,(f&(n>120)).sum()/H,(f&(n>=300)).sum()/H,(f&(n>=600)).sum()/H,(k=='far school').sum()/H), {x:round((k==x).sum()/H,2) for x in set(k)})
