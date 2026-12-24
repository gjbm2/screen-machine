import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; seed=4; r=np.random.default_rng([seed,9]); x0,x1,back=-10.5,10.5,-15.
t=TS.SwimTurtle([r.uniform(x0+2,x1-2),r.uniform(-.8,1.5),r.uniform(back+2,-2)],r.uniform(-np.pi,np.pi),seed=seed); t.room=(x0,x1,back); w=TS.Water([t],{"floor":t.floor,"surface":t.surface})
for i in range(int(420/DT)):
    t.step(DT); w.step(DT); b=w.body; R=w.swim.R[0]
    if i%60==0 and t.do=="breathe": print("%5.0f st%d since %4.1f pos %+5.1f %+5.2f %+5.1f v %.2f air %.2f leanR %+4.0f nose %+4.0f | want turn %+.2f climb %+.2f | look %+.2f %+.2f held %.1f eff %.2f nose out %+.2f"%(i*DT,t.stage,t.since,*t.pos,t.speed,t.air,np.degrees(np.arcsin(-R[1,0])),np.degrees(np.arcsin(-R[1,2])),t.want["turn"],t.want["climb"],*b.look[0],b.held[0],b.effort[0].max(),t.nose-t.surface))
print("done")
