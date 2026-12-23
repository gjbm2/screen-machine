"""crash.py seed old|new: every event twice, anything not finite or out of an array stops it"""
import sys,json,time,numpy as np
if sys.argv[2]=='new': import nextreef
from aquarium.service import config
from aquarium.service.world.sim import World
from aquarium.service.world import EVENTS
from plans import TWO
OLD=[{"eye": [-1.736, -0.558, 3.45], "ll": [-4.784, -0.964, 0.0], "lr": [-1.584, -0.964, 0.0], "ul": [-4.784, 0.836, 0.0]},{"eye": [1.448, -0.494, 3.45], "ll": [1.584, -0.836, 0.0], "lr": [4.784, -0.836, 0.0], "ul": [1.584, 0.964, 0.0]}]
w=World("/mnt/c/Users/Greg/sm-aquarium/scene" if sys.argv[2]=='old' else config.built_scene(),int(sys.argv[1]),OLD if sys.argv[2]=='old' else TWO); a=w.animals
events=list(EVENTS)*2; far=0
for n in range(3600*20):
    if events and n%1500==60:
        e=events.pop(0); ok=w.event(e); print(round(w.t),e,ok,'on',[(p.kind,len(p.i)) for p in w.passes],flush=True)
        if not ok and e!='cleaning': events.append(e)
    if not events and n>1500*20: break
    w.step(); w.message(n,w.t)
    if n%6==0:
        on=a.active
        for k in ('base','pos','yaw','v','pitch','rate_goal','pitch_goal'):
            q=getattr(a,k)
            assert np.isfinite(q[on]).all(),(k,w.t)
        far=max(far,np.abs(a.pos[on]).max()); vm=(a.v[on]/a.L[on]*a.flown[on]).max(); assert a.v[on].max()<4
        assert far<40 and vm<8,(far,vm,w.t)
print('clean, furthest',far,'history',len(w.programme.history),'no way',w.programme.ways.missing())
