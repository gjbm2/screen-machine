import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; tank={"floor":-1.665,"surface":3.35}
def go(rate,seed,air,secs,room,start=None):
    t=TS.SwimTurtle(start or [14.0,.1,-9.0],np.radians(90),1.0,-1.665,3.35,seed=seed); t.room=room; t.air=air; t.tired=0.; w=TS.Water([t],tank); w.reflex.rx[34]=rate; was=t.pos.copy(); best=(0,)
    for i in range(int(secs/DT)):
        if i==60: t.room=(-10.5,10.5,-15.0)
        t.step(DT); w.step(DT); d=np.linalg.norm(t.pos-was); was=t.pos.copy()
        if d>best[0]: best=(d,round(i*DT,1),t.do,t.stage,round(t.since,1),round(float(np.degrees(t.pitch))))
    return best
for rate in (1.0,1.1): print("rate",rate,*["seed %d %.2f cm %s"%(s,b[0]*100,b[1:]) for s in range(3,9) for b in [go(rate,s,.35,100,(-16.,16.,-19.))]],sep="\n   ",flush=True)
print("done",flush=True)
