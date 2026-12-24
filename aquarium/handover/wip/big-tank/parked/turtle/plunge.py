import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; tank={"floor":-1.665,"surface":3.35}
def one(seed,at,yaw,secs,hz,frm,downs,front):
    t=TS.SwimTurtle(at,np.radians(yaw),1.,-1.665,3.35,seed=seed); t.PLUNGE_S=secs; w=TS.Water([t],tank); w.reflex.rx[34:38]=hz,frm,downs,front; g=[]
    for i in range(int(60/DT)):
        if i==300: t.tell("breathe")
        t.step(DT); w.step(DT); g.append((t.nose-3.35,t.pos[1]-3.35,np.degrees(t.pitch),t.stage if t.do=="breathe" else 9,t.speed))
    g=np.array(g); a=np.nonzero(g[:,3]==2)[0][0]; d=g[a:a+int(20/DT)]; low=np.nonzero(d[:,1]<-1.3)[0]
    return "out %.1f s | nose each .5 s %s | then each 2 s %s | fastest %.2f mean %.2f | 1.3 m down %.1f s"%((g[:,0]>.02).sum()*DT," ".join("%+.0f"%v for v in d[::30,2][:10])," ".join("%+.0f/%.2f"%(q[2],q[4]) for q in d[300::120]),d[:,4].max(),d[:,4].mean(),low[0]*DT if len(low) else 99)
for k in [(3.5,1.35,.5,.5,4.),(3.5,1.35,.5,.3,4.),(3.5,1.2,.5,.5,4.)]:
    print("plunge %.1f s at %.2f/s from %.2f, down strokes %.1f, front %.0f"%k,flush=True)
    for c in [(13,[-6,2,-3.],150),(17,[2,-1,-12.],20),(19,[7,.5,-6.],100),(7,[-3,1,-7.],180),(11,[5,.8,-4.],-60),(3,[0,.1,-5.],90),(1,[4,.5,-9.],0),(5,[2,-.5,-12.],270)]: print("   ",one(*c,*k),flush=True)
print("done",flush=True)
