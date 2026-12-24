import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; tank={"floor":-1.665,"surface":3.35}; room=(-13.,13.,-30.)
seed=1; r=np.random.default_rng([seed,9]); t=TS.SwimTurtle([r.uniform(-11,11),r.uniform(-.8,1.5),r.uniform(-28,-2)],r.uniform(-np.pi,np.pi),seed=seed); t.room=room; w=TS.Water([t],tank); trail=[]; hold=0
for i in range(int(900/DT)):
    t.step(DT); w.step(DT); x,y,z=t.pos
    o=max(room[0]-x,x-room[1],room[2]-z)
    if i%60==0:
        s="%.0f %s%d pos %.1f %.1f %.1f yaw %.0f v %.2f turn %+.2f way %+.0f air %.2f out %.1f"%(i*DT,t.do,t.stage,x,y,z,np.degrees(t.yaw)%360,t.speed,t.want["turn"],t.way,t.air,o); trail.append(s)
        if o>.3 and hold==0: print("\n".join(trail[-16:]),flush=True); hold=14
        elif hold>0: print(s,flush=True); hold=max(hold-1,0) if o<.3 else hold
print("done",flush=True)
