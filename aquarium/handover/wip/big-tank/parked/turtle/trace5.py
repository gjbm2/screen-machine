"""What the two bad dives do, twice a second from the way up."""
import sys, numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; tank={"floor":-1.665,"surface":3.35}
for seed,at,yaw in [(11,[5,.8,-4.],-60),(7,[-3,1,-7.],180)]:
    t=TS.SwimTurtle(at,np.radians(yaw),1.,-1.665,3.35,seed=seed); w=TS.Water([t],tank); m,b=w.reflex,w.body; print("seed",seed,flush=True); n=0; T2=None
    for i in range(int(45/DT)):
        if i==300: t.tell("breathe")
        t.step(DT); w.step(DT)
        if T2 is None and t.do=="breathe" and t.stage==2: T2=i
        if t.do=="breathe" and (T2 is None and i%60==0 or T2 is not None and i<T2+6/DT and i%15==0):
            print("%5.2f st%d pos %s yaw %+4.0f pitch %+3.0f lean %+3.0f v %.2f | ph %.2f held %.2f eff %.2f %.2f look %+.2f %+.2f fold %.2f room %.2f plunge %d | asks turn %+.2f climb %+.2f | pressed %.0f air %.2f"%(i*DT,t.stage,np.round(t.pos,2),np.degrees(t.yaw)%360,np.degrees(t.pitch),np.degrees(m.roll[0]),t.speed,b.phase[0]%1,b.held[0],b.effort[0,0],b.effort[0,1],b.look[0,0],b.look[0,1],b.fold[0,0],m.room[0],m.plunge[0],t.want["turn"],t.want["climb"],w.pressed,t.air),flush=True)
