import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; tank={"floor":-1.665,"surface":3.35}
def one(seed,at,yaw,k):
    t=TS.SwimTurtle(at,np.radians(yaw),1.,-1.665,3.35,seed=seed); t.WAY,t.UNDER,t.WEIGHT,t.DRIVE=k; w=TS.Water([t],tank); g=[]
    for i in range(int(65/DT)):
        if i==300: t.tell("breathe")
        t.step(DT); w.step(DT)
        g.append((t.nose-3.35,t.pos[1]-3.35,np.degrees(t.pitch),t.stage if t.do=="breathe" else 9,t.speed))
    g=np.array(g); o=g[:,0]>.02; a=np.nonzero(g[:,3]==2)[0]; a=a[0] if len(a) else 0; d=g[a:a+int(20/DT)]; low=np.nonzero(d[:,1]<-1.3)[0]
    return o.sum()*DT, d[:,4].mean(), d[:,4].min(), d[:,2].max(), 100*(d[:,2]>8).mean(), low[0]*DT if len(low) else 99, " ".join("%+.0f/%.2f"%(q[2],q[4]) for q in d[::120])
for k in [(.25,.2,.5,None),(.25,.5,.5,None),(0,.5,.5,None),(0,.8,.5,False),(0,.8,.9,False),(.12,.8,.9,False),(0,.5,0.,False),(0,.8,0.,False)]:
    print("way %.2f under %.1f weight %.1f drive %s"%k,flush=True)
    for c in [(3,[0,.1,-5.],90),(1,[4,.5,-9.],0),(5,[2,-.5,-12.],270)]: print("   out %.1f s | 20 s after: mean %.2f m/s, least %.2f, nose highest %+3.0f, above +8 %2.0f%%, 1.3 m down in %4.1f s | %s"%one(*c,k),flush=True)
print("done",flush=True)
