"""Free water: a steady turn asked for, how far it slides sideways, with the head's lead and the pull varied."""
import numpy as np, sys
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; who=np.array([0])
print("lead pull asked | turn speed slip skid bank pitch rise | half-turn s")
for lead,pull in ((.55,0),(1.1,0),(1.1,1.5),(2.2,0),(2.2,1.5),(2.2,3)):
    for deg in (6,10,15,21):
        p,b,w,m=TS.alone(); m.rx[20]=lead; m.rx[21]=pull; L=[]
        for i in range(int(40/DT)):
            m.turn[:]=np.radians(deg)*min(max((i*DT-8)/2,0),1)
            m.sense(w,who,DT); m.act(DT); w.step(DT,push=m.push())
            R=w.R[0]; v=w.xi[0,:3]; L.append((np.degrees(-w.xi[0,4]),m.u[0],v@R[:,0],np.degrees(m.roll[0]),np.degrees(m.pitch[0]),v[1]))
        q=np.array(L)[int(18/DT):]; a=q.mean(0)
        print("%.2f %.1f %3d | %5.1f %.2f %.3f (max %.3f) %3.0f %4.0f %4.0f %.3f"%(lead,pull,deg,a[0],a[1],np.abs(q[:,2]).mean(),np.abs(q[:,2]).max(),np.degrees(np.arctan2(np.abs(q[:,2]).mean(),a[1])),a[3],a[4],a[5]),flush=True)
