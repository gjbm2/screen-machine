import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; tank={"floor":-1.665,"surface":3.35}
def one(seed,at,yaw,secs,hz,frm,downs,front,lead):
    t=TS.SwimTurtle(at,np.radians(yaw),1.,-1.665,3.35,seed=seed); t.PLUNGE_S=secs; w=TS.Water([t],tank); w.reflex.rx[34:39]=hz,frm,downs,front,lead; g=[]
    for i in range(int(60/DT)):
        if i==300: t.tell("breathe")
        t.step(DT); w.step(DT); g.append((t.nose-3.35,t.pos[1]-3.35,np.degrees(t.pitch),t.stage if t.do=="breathe" else 9,t.speed))
    g=np.array(g); a=np.nonzero(g[:,3]==2)[0][0]; d=g[a:a+int(20/DT)]; low=np.nonzero(d[:,1]<-1.3)[0]
    global last; last=(low[0]*DT if len(low) else 99, d[:int(5/DT),2].min(), d[:,4].max())
    return "out %.1f s | nose each .5 s %s | then each 2 s %s | fastest %.2f mean %.2f | 1.3 m down %.1f s"%((g[:,0]>.02).sum()*DT," ".join("%+.0f"%v for v in d[::30,2][:10])," ".join("%+.0f/%.2f"%(q[2],q[4]) for q in d[300::120]),d[:,4].max(),d[:,4].mean(),low[0]*DT if len(low) else 99)
CASES=[(13,[-6,2,-3.],150),(17,[2,-1,-12.],20),(19,[7,.5,-6.],100),(7,[-3,1,-7.],180),(11,[5,.8,-4.],-60),(3,[0,.1,-5.],90),(1,[4,.5,-9.],0),(5,[2,-.5,-12.],270)]
if __name__=="__main__":
    for lead in (0.,.1):
        for hz,frm,downs in ((1.1,.5,.5),(1.25,.5,.5),(1.35,.5,.5),(1.1,.5,.3)):
            got=[]
            for c in CASES: one(*c,3.5,hz,frm,downs,4.,lead); got.append(last)
            g=np.array(got); print("lead %+.1f rate %.2f from %.1f downs %.2f | 1.3 m down after %s | nose by 5 s %s | fastest %.2f"%(lead,hz,frm,downs," ".join("%4.1f"%v for v in g[:,0])," ".join("%+3.0f"%v for v in g[:,1]),g[:,2].max()),flush=True)
    print("done",flush=True)
