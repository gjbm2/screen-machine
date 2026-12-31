"""Does the boat cost the world's step more with a big school about it? python schooltime.py SCENE [EVENT] [ROUNDS]     (SCENE holds boat.json)
One world, one big school. Blocks of 2.5 s in turns, each round in an order of its own: none (no boat), far (it lies 9 m from the school), near (it lies at the school's edge).
Processor time a tick, ms: the whole step, boat.py's own part (live), and what the school's own step takes."""
import sys,time,random
from pathlib import Path
import numpy as np
from aquarium.service import views
from aquarium.service.world import boat as B
from aquarium.service.world.shoal import Shoal
from aquarium.service.world.sim import World
scene,ev,rounds=sys.argv[1],(sys.argv[2:] or ['big_school'])[0],int((sys.argv[3:] or [8])[0]); v=views.windows(); w=World(Path(scene),3,[v['devtest-l'],v['devtest-r']]); w.warm()
C=time.process_time_ns; T=dict(boat=0,school=0); clock=lambda key,f:lambda *a:(lambda t,r:(T.__setitem__(key,T[key]+C()-t),r)[1])(C(),f(*a))
B.Boat.live=clock('boat',B.Boat.live); Shoal.step=clock('school',Shoal.step); a,b=w.animals,w.boat
print('event',ev,w.event(ev)); dice=random.Random(4); R={k:[] for k in ('none','far','near')}; N={k:[] for k in R}
def school():
    s=[p for p in w.passes if isinstance(p,Shoal) and len(p.live)]; s=max(s,key=lambda p:len(p.live),default=None); return None if s is None else a.pos[s.i[s.live]]
for i in range(60*150):
    q=school(); w.step()
    if q is not None and len(q)>40 and np.abs(q.mean(0)[0])<9: break
print('after %.0f s: school of %d about'%(i/60,0 if q is None else len(q)),np.round(q.mean(0),1) if q is not None else '',flush=True)
for r in range(rounds):
    o=list(R); dice.shuffle(o)
    for how in o:
        q=school()
        if q is None: print('the school has gone, round',r); break
        m=q.mean(0); b.state=B.AWAY if how=='none' else B.LYING; b.until=1e9; b.side,b.yaw,b.v,b.rps=1.0,B.HEAD,0.0,0.0
        if how!='none': near=q[np.argmin(((q-[m[0],b.surface_y,m[2]])**2).sum(1))]; b.pos[:]=(near[0] if how=='near' else m[0]+(9 if m[0]<0 else -9)),b.surface_y,near[2]
        for i in range(150):
            T['boat']=T['school']=0; t=C(); w.step(); w.message(i,w.t); t=C()-t
            if i>=20: R[how].append((t/1e6,T['boat']/1e6,T['school']/1e6)); N[how].append(int((((a.pos[a.active]-b.pos)**2).sum(1)<9).sum()))
for k,x in R.items():
    x=np.array(x).reshape(-1,3); print('%-5s ticks %d  whole: middle %.2f, 99%% %.2f, worst %.1f | boat.py: middle %.3f, 99%% %.3f, worst %.2f | the schools: middle %.2f, 99%% %.2f | fish within 3 m: middle %d, most %d'%(k,len(x),*(f(x[:,0]) for f in (np.median,lambda y:np.percentile(y,99),np.max)),*(f(x[:,1]) for f in (np.median,lambda y:np.percentile(y,99),np.max)),np.median(x[:,2]),np.percentile(x[:,2],99),np.median(N[k]),max(N[k])))
