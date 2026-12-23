import sys,numpy as np
from aquarium.service import config
from aquarium.service.world.sim import World
from aquarium.service.world import EVENTS
OLD=[{"eye": [-1.736, -0.558, 3.45], "ll": [-4.784, -0.964, 0.0], "lr": [-1.584, -0.964, 0.0], "ul": [-4.784, 0.836, 0.0]},{"eye": [1.448, -0.494, 3.45], "ll": [1.584, -0.836, 0.0], "lr": [4.784, -0.836, 0.0], "ul": [1.584, 0.964, 0.0]}]
w=World("/mnt/c/Users/Greg/sm-aquarium/scene",int(sys.argv[1]),OLD if len(sys.argv)<3 else None); events=list(EVENTS); a=w.animals
for n in range(12*3600):
    if events and n%1500==60:
        e=events.pop(0); ok=w.event(e); print(round(w.t),e,ok,flush=True)
        if not ok and e!='cleaning': events.append(e)
    if not events and n>1500*9 and not w.passes and not w.programme.cues: break
    w.step(); w.message(n,w.t)
    if n%6==0:
        for k in ('base','pos','yaw','v','pitch','rate_goal','pitch_goal','T','age'):
            q=getattr(a,k,None)
            if q is not None and not np.isfinite(q[a.active]).all(): j=np.flatnonzero(a.active&~np.isfinite(q).reshape(len(q),-1).all(1)); print('NAN',k,j,w.cast.sp[j],w.t); sys.exit()
print('clean')
