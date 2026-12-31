import numpy as np, itertools
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; who=np.array([0]); tank={"floor":-1.665,"surface":3.35}
def start(rx):
    p,bo,w,m=TS.alone(); a=[]
    for k,v in rx.items(): m.rx[k]=v
    m.speed[:]=TS.SwimTurtle.CRUISE
    for i in range(int(16/DT)):
        m.sense(w,who,DT); m.act(DT); w.step(DT,push=m.push()); a.append((np.degrees(np.arcsin(-w.R[0][1,2])),m.u[0],w.X[0,1]))
    a=np.array(a); n=int(9/DT); return "nose %+5.1f..%+5.1f then %+5.1f..%+5.1f  m/s at 3,6,9,15 s %s  height %+.2f"%(a[:n,0].min(),a[:n,0].max(),a[n:,0].min(),a[n:,0].max()," ".join("%.2f"%a[int(q/DT)-1,1] for q in (3,6,9,15)),a[-1,2])
def dive(seed,at,yaw,rx,k):
    t=TS.SwimTurtle(at,np.radians(yaw),1.,-1.665,3.35,seed=seed); t.WAY,t.UNDER,t.WEIGHT,t.DRIVE=k; w=TS.Water([t],tank); g=[]
    for q,v in rx.items(): w.reflex.rx[q]=v
    for i in range(int(65/DT)):
        if i==300: t.tell("breathe")
        t.step(DT); w.step(DT); g.append((t.nose-3.35,t.pos[1]-3.35,np.degrees(t.pitch),t.stage if t.do=="breathe" else 9,t.speed))
    g=np.array(g); o=g[:,0]>.02; a=np.nonzero(g[:,3]==2)[0]; a=a[0] if len(a) else 0; d=g[a:a+int(20/DT)]; low=np.nonzero(d[:,1]<-1.3)[0]
    return "out %.1f s | 20 s after: mean %.2f m/s, least %.2f, nose %+3.0f..%+3.0f, 1.3 m down in %4.1f s | %s"%(o.sum()*DT, d[:,4].mean(), d[:,4].min(), d[:,2].min(), d[:,2].max(), low[0]*DT if len(low) else 99, " ".join("%+.0f/%.2f"%(q[2],q[4]) for q in d[::120]))
if __name__=="__main__":
    for f,g,s in [(0,0,.5),(.2,0,.5),(.35,0,.5),(.5,0,.5),(.35,1,.5),(.6,1,.5),(.9,1,.5),(.35,0,.7),(.5,0,.7),(.6,1,.7),(.5,0,1.),(.9,1,1.)]: print("first %.2f gate %d soft %.1f: "%(f,g,s),start({32:f,33:g,11:s}),flush=True)
    for f,g in [(0,0),(.35,0),(.6,1)]:
        for k in [(.25,.2,.5,None),(0,.8,0.,False),(0,.8,.5,False)]:
            print("dive: first %.2f gate %d"%(f,g),"way %.2f under %.1f weight %.1f drive %s"%k,flush=True)
            for c in [(3,[0,.1,-5.],90),(1,[4,.5,-9.],0),(5,[2,-.5,-12.],270)]: print("   ",dive(*c,{32:f,33:g},k),flush=True)
    print("done",flush=True)
