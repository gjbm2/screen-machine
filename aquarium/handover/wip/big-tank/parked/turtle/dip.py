import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60; tank={"floor":-1.665,"surface":3.35}
def one(seed,at,yaw,tip,show=False):
    tip,tuck,look=tip
    t=TS.SwimTurtle(at,np.radians(yaw),1.,-1.665,3.35,seed=seed); t.TIP,t.TUCK=tip,tuck; t.LK=look; w=TS.Water([t],tank); g=[]
    for i in range(int(75/DT)):
        if i==300: t.tell("breathe")
        t.step(DT); w.step(DT)
        g.append((t.nose-3.35,t.pos[1]-3.35,np.degrees(t.pitch),t.stage if t.do=="breathe" else 9,t.speed))
    g=np.array(g); o=g[:,0]>.02; a=np.nonzero((g[:,3]==2))[0]; a=a[0] if len(a) else 0; d=g[a:a+int(20/DT)]
    print("   out %.1f s, away %4.1f s | then nose highest %+3.0f lowest %+3.0f, share above +8: %2.0f%%, 1.3 m down after %s s"%(o.sum()*DT,a*DT,d[:,2].max(),d[:,2].min(),100*(d[:,2]>8).mean(),(np.nonzero(d[:,1]<-1.3)[0]*DT)[:1].round(1)), "" if not show else " ".join("%+.0f/%.2f"%(q[2],q[4]) for q in d[::90]),flush=True)
for tip in ((.0,.4,0),(-.1,.8,0),(-.1,1.,0),(-.2,.8,0)):
    print("tip",tip,flush=True)
    for c in [(3,[0,.1,-5.],90),(1,[4,.5,-9.],0),(2,[-5,1.,-4.],200),(5,[2,-.5,-12.],270)]: one(*c,tip,True)
print("done",flush=True)
