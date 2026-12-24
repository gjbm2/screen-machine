"""How fast and how late it answers a turn asked for: from a cruise and from slow."""
import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; who=np.array([0])
for speed in (.46,.2):
    for turn in (.1,.2,.3,.6):
        p,bo,w,m=TS.alone(); w.start(np.array([[0,0,-speed]])); a=[]
        for i in range(int(32/DT)):
            t=i*DT; m.speed[:]=speed; m.turn[:]=turn if 8<t<22 else 0; m.climb[:]=0; m.sense(w,who,DT); m.act(DT); w.step(DT,push=m.push()); v=w.xi[0,:3]; a.append((np.degrees(-w.xi[0,4]),np.degrees(np.arcsin(-w.R[0][1,0])),m.now[0],w.X[0,1],np.degrees(np.arctan2(v[0],-v[2]))))
        a=np.array(a); path=np.unwrap(np.radians(a[:,4])); pr=np.degrees(np.gradient(path,DT)); at=lambda s:pr[int(s/DT)-30:int(s/DT)+30].mean()
        print("speed %.2f turn %.2f: path turns, deg/s at +1..+13 s:"%(speed,turn)," ".join("%5.1f"%at(8+k) for k in range(1,14)),"| after:"," ".join("%5.1f"%at(22+k) for k in (1,2,3,4,6)),"| lean max %.0f u end %.2f height %+.2f"%(a[:,1].max(),a[int(21.5/DT),2],a[int(22/DT),3]-a[int(8/DT),3]),flush=True)
print("done")
