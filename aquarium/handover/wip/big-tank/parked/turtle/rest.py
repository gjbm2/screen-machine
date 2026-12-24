import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; who=np.array([0])
def go(rx,want=.46):
    p,bo,w,m=TS.alone(); a=[]
    for k,v in rx.items(): m.rx[k]=v
    for i in range(int(20/DT)):
        m.speed[:]=want; m.climb[:]=0; m.sense(w,who,DT); m.act(DT); w.step(DT,push=m.push()); a.append((np.degrees(np.arcsin(-w.R[0][1,2])),m.now[0],bo.look[0,1],m.nod[0],bo.effort[0,0]))
    a=np.array(a); n=int(9/DT); return "9 s: nose %.1f at %.1fs .. %.1f at %.1fs | 9-20 s: %.1f..%.1f | speed at 3,6,9,15 s %s | look %s"%(a[:n,0].min(),a[:n,0].argmin()*DT,a[:n,0].max(),a[:n,0].argmax()*DT,a[n:,0].min(),a[n:,0].max()," ".join("%.2f"%a[int(t/DT),1] for t in (3,6,9,15))," ".join("%+.2f"%a[int(t/DT),2] for t in range(1,10)))
print("now",go({}))
