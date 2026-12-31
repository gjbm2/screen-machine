import numpy as np, sys
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; tank={"floor":-1.665,"surface":3.35}
def one(seed,at,yaw,aff,st,rx):
    t=TS.SwimTurtle(at,np.radians(yaw),1.,-1.665,3.35,seed=seed); t.AFLOAT,t.STEADY=aff,st; w=TS.Water([t],tank)
    m=[m for m in vars(w).values() if hasattr(m,"rx")][0]
    for k,v in rx.items(): m.rx[k]=v
    log=[]; done=None
    for i in range(int(75/DT)):
        if i==300: t.tell("breathe")
        t.step(DT); w.step(DT)
        log.append((t.nose-3.35,t.pos[1]-3.35,np.degrees(t.pitch),t.stage if t.do=="breathe" else 9))
        if done is None and i>400 and t.stage==2 and t.do=="breathe": done=i*DT
    g=np.array(log); o=g[:,0]>.02
    tr=int((np.diff((g[:,3]==3).astype(int))>0).sum())
    return o.sum()*DT, g[:,0].max(), g[o,2].mean() if o.any() else 0, g[:,1].max(), done or 0, tr, g[-1,0], np.abs(g[2400:,2]).max()
CASES=[(3,[0,.1,-5.],90),(1,[4,.5,-9.],0),(2,[-5,1.,-4.],200),(5,[2,-.5,-12.],270)]
for aff,st,rx in [(.2,.62,{}),(.2,.15,{}),(.5,.62,{}),(.5,.15,{}),(.5,.15,{9:.10}),(.8,.15,{}),(.5,.15,{11:.4,12:.5}),(.8,.15,{9:.10,11:.4,12:.5})]:
    print("room %.1f turn %.2f %s"%(aff,st,rx),flush=True)
    for c in CASES: print("     out %.1f s, highest %+.2f, pitch out %+3.0f, middle %+.2f, away at %4.1f s, tries again %d, end %+.2f, steepest after 40 s %2.0f"%one(*c,aff,st,rx),flush=True)
import rest as Q
for rx in ({11:.4,12:.5},{11:.4,12:.6},{11:.45},{11:.45,12:.6},{11:.35,12:.5}): print(rx,Q.go(rx),flush=True)
print("done",flush=True)
