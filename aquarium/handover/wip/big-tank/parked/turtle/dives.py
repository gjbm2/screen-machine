"""Slower dive strokes: how much softer, and how much longer the way down."""
import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
from sweep7 import CASES
DT=1/60; tank={"floor":-1.665,"surface":3.35}; h=len(TS.SHELL)+1; S=TS.STRIPS
for hz in (1.0,.9,.8,.7):
    got=[]
    for seed,at,yaw,secs in [(*c,3.5)[:4] for c in CASES]:
        t=TS.SwimTurtle(at,np.radians(yaw),1.,-1.665,3.35,seed=seed); t.PLUNGE_S=secs; w=TS.Water([t],tank); w.reflex.rx[34]=hz; g=[];F=[];P=[]
        for i in range(int(60/DT)):
            if i==300: t.tell("breathe")
            t.step(DT); w.step(DT); p=w.p; g.append((t.stage if t.do=="breathe" else 9,t.pos[1]-3.35,np.degrees(t.pitch),t.speed)); P.append(w.swim.xi[0,3:]@w.swim.R[0][:,0])
            F.append([(v:=p.r[h+s*S+S-1]-p.r[h+s*S])/np.linalg.norm(v) for s in (0,1)])
        g=np.array(g);F=np.array(F); a=np.nonzero(g[:,0]==2)[0][0]; d=g[a:a+int(20/DT)]; one=np.nonzero(d[:,1]<d[0,1]-1)[0]; low=np.nonzero(d[:,1]<-1.3)[0]
        f=F[a:a+300]; q=np.degrees(np.linalg.norm(f[2:]-2*f[1:-1]+f[:-2],axis=2)*3600)
        got.append((q.max(),np.percentile(q,90),np.degrees(abs(np.diff(P[a:a+300]))*60).max(),d[:300,2].min(),one[0]*DT if len(one) else 99,low[0]*DT if len(low) else 99))
    g=np.array(got); print("rate %.1f: flipper most %5.0f (90%% %4.0f) deg/s2, pitch %4.0f | nose by 5 s, worst %.0f | 1 m further down after"%(hz,g[:,0].mean(),g[:,1].mean(),g[:,2].mean(),g[:,3].max())," ".join("%4.1f"%v for v in g[:,4]),"| below -1.3 m after"," ".join("%4.1f"%v for v in g[:,5]),flush=True)
