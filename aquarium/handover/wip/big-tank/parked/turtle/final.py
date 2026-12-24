import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
import turn
DT=1/60; who=np.arange(1)
p,b,w,m=TS.alone(); m.speed[:]=TS.SwimTurtle.CRUISE; g=[]
for i in range(int(20/DT)):
    m.sense(w,who,DT); m.act(DT); w.step(DT,push=m.push()); g.append((np.degrees(m.pitch[0]),m.now[0]))
g=np.array(g); print("start: nose %.1f..%+.1f in 20 s, %.2f m/s at 9 s, %.2f at 20 s"%(g[:,0].min(),g[:,0].max(),g[int(9/DT),1],g[-1,1]),flush=True)
print("turn asked 35:",turn.go({}),flush=True)
print("turn asked 20:",turn.go({},20),flush=True)
