import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; tank={"floor":-1.665,"surface":3.35}; rows=[]
for seed in (1,2,3,4):
    r=np.random.default_rng([seed,9]); t=TS.SwimTurtle([r.uniform(-8.5,8.5),r.uniform(-.8,1.5),r.uniform(-13,-2)],r.uniform(-np.pi,np.pi),seed=seed); w=TS.Water([t],tank)
    for i in range(int(600/DT)):
        t.step(DT); w.step(DT)
        if i%6==0: rows.append(({"cruise":0,"glass":1,"breathe":2,"rest":3}.get(t.do,0),t.speed,np.degrees(t.pitch),w.body.held[0]>.5,-t.pos[2],w.body.phase[0],seed))
g=np.array(rows,float); print("glides: share of time, four lives of 10 min, held > .5")
for n,k in (("wandering",0),("glass",1),("breath",2)):
    q=g[g[:,0]==k]; print("  %-10s %.2f m/s nose %+.1f gliding %2.0f%%"%(n,q[:,1].mean(),q[:,2].mean(),100*q[:,3].mean()))
q=g[(g[:,0]==1)&(g[:,4]<2)]; print("  near glass %.2f m/s nose %+.1f gliding %2.0f%%"%(q[:,1].mean(),q[:,2].mean(),100*q[:,3].mean()) if len(q) else "none")
q=g[g[:,0]!=3]; print("  all but rest gliding %2.0f%%"%(100*q[:,3].mean()),flush=True)
