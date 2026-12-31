import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; who=np.array([0])
for turn in (.1,.25):
    p,bo,w,m=TS.alone(); w.start(np.array([[0,0,-.4]])); m.rx[20]=0; print("turn",turn)
    for i in range(int(24/DT)):
        m.speed[:]=.46; m.turn[:]=turn; m.climb[:]=0; m.sense(w,who,DT); m.act(DT); w.step(DT,push=m.push()); R=w.R[0]
        if i%30==0: print("t %4.1f ph %.2f held %.1f u %.2f side %+.2f leanR %+5.1f yawR %+5.1f nose %+5.1f | look %+.2f %+.2f rud %+.2f eff %.2f %.2f | roll rate R %+5.1f"%(i*DT,bo.phase[0]%1,bo.held[0],m.now[0],w.xi[0,:3]@R[:,0],np.degrees(np.arcsin(-R[1,0])),np.degrees(-w.xi[0,4]),np.degrees(np.arcsin(-R[1,2])),bo.look[0,0],bo.look[0,1],bo.rudder[0],*bo.effort[0],np.degrees(-(w.xi[0,3:]@R[:,2]))))
print("done")
