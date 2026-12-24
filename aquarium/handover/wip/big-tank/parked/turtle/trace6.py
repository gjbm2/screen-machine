import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
from sweep5 import CASES
DT=1/60; tank={"floor":-1.665,"surface":3.35}
for seed,at,yaw in [CASES[4],CASES[3],CASES[5],CASES[0]]:
    t=TS.SwimTurtle(at,np.radians(yaw),1.,-1.665,3.35,seed=seed); w=TS.Water([t],tank); m,b=w.reflex,w.body; print("seed",seed,flush=True); T2=None
    for i in range(int(60/DT)):
        if i==300: t.tell("breathe")
        t.step(DT); w.step(DT)
        if T2 is None and t.do=="breathe" and t.stage==2: T2=i
        if T2 is not None and i<T2+4.5/DT and i%12==0 or T2 is None and t.do=="breathe" and i%120==0:
            h=t.hull()[:,1].max()-3.35
            print("%5.1f st%d y %+.2f z %.1f top %+.2f pitch %+3.0f lean %+3.0f v %.2f climbing %+.2f | ph %.2f held %.2f eff %.2f %.2f look %+.2f %+.2f fold %.2f room %.2f pl %d | turn %+.2f climb %+.2f | pressed %.0f sink %.0f"%(i*DT,t.stage,t.pos[1]-3.35,t.pos[2],h,np.degrees(t.pitch),np.degrees(m.roll[0]),t.speed,w.swim.xi[0,3:]@w.swim.R[0][1] if w.swim.xi.shape[1]>5 else 0,b.phase[0]%1,b.held[0],b.effort[0,0],b.effort[0,1],b.look[0,0],b.look[0,1],b.fold[0,0],m.room[0],m.plunge[0],t.want["turn"],t.want["climb"],w.pressed,w.swim.sink[0]),flush=True)
