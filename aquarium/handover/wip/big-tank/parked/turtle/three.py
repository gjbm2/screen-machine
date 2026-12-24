import numpy as np, sys
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60
def breath():
    tank={"floor":-1.665,"surface":3.35}; t=TS.SwimTurtle([0,.1,-5.],np.radians(90),1.,-1.665,3.35,seed=3); w=TS.Water([t],tank)
    for i in range(int(90/DT)):
        if i==300: t.tell("breathe")
        t.step(DT); w.step(DT); R=w.swim.R[0]; b=w.body
        if i%90==0 and i>=300 and t.do=="breathe": print("%5.1f st%d y %+5.2f z %+5.1f v %.2f air %.2f lean %+4.0f nose %+4.0f | want turn %+.2f climb %+.2f | look %+.2f %+.2f held %.1f eff %.2f nostrils %+.2f room %.2f"%(i*DT,t.stage,t.pos[1],t.pos[2],t.speed,t.air,np.degrees(np.arcsin(-R[1,0])),np.degrees(np.arcsin(-R[1,2])),t.want["turn"],t.want["climb"],*b.look[0],b.held[0],b.effort[0].max(),t.nose-t.surface,t.want["room"]))
def sand():
    from aquarium.service.world import bigtank as B
    from pathlib import Path
    w=B.World(Path("/tmp/claude-1000/s/509632751876/scratchpad/turtle/scene/big-tank.json"),3) if True else None
    t=[a for a in w.animals if isinstance(a,TS.SwimTurtle)][0]; w.event("turtle_rest"); P=TS.T.shape(.16)["points"]; low=9
    for i in range(int(150/DT)):
        w.step()
        if i%15==0:
            Q=t.body(P); k=Q[:,1].argmin(); y=Q[k,1]-t.floor
            if y<low: low=y; print("%5.1f %s%d lowest %.1f mm part %d at rest place %s fold %s look %s pitch %.0f pos y %.3f"%(i*DT,t.do,t.stage,y*1000,P[k,3],np.round(P[k,:3],2),np.round(w.waters[-1].body.fold[0] if hasattr(w.waters[-1],"body") else 0,2),np.round(w.waters[-1].body.look[0],2) if hasattr(w.waters[-1],"body") else 0,np.degrees(t.pitch),t.pos[1]-t.floor),flush=True)
def rest():
    import rest as Q
    for rx in ({11:.4},{11:.3},{11:.4,12:1.1},{11:.4,16:1.05},{11:.3,16:1.05}): print(rx,Q.go(rx),flush=True)
breath(); print("--",flush=True)
rest(); print("--",flush=True)
try: sand()
except Exception as e: import traceback; traceback.print_exc()
print("done")
