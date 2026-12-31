"""After the breath: a quick strong up stroke first, as the real one does. Driven from outside, to see what it gives."""
import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
from budget import loads, DT
def go(up,eff,look,down,beats,seed=1,at=(4,.5,-9.),yaw=0,aim=-.6,show=True):
    t=TS.SwimTurtle(at,np.radians(yaw),1.,-1.665,3.35,seed=seed); w=TS.Water([t],{"floor":-1.665,"surface":3.35}); bo,m,sw=w.body,w.reflex,w.swim; g=[]; T0=None; n=0
    sense,act=m.sense,m.act
    def act2(dt):
        act(dt)
    real=bo.shape
    st={"on":False,"ph":.5}
    def shape(*a):
        if st["on"]:
            f=st["ph"]%1; r=up if .45<=f<.95 else down
            st["ph"]+=r*DT; bo.phase[0]=st["ph"]; bo.held[0]=max(bo.held[0]-DT/.25,0); bo.effort[0]+=(np.array([eff,eff])*(1 if .45<=f<.95 else .5)-bo.effort[0])*min(DT/.2,1); bo.look[0,1]+=(look-bo.look[0,1])*min(DT/.25,1); bo.look[0,0]*=.98
        return real(*a)
    bo.shape=shape
    for i in range(int(60/DT)):
        if i==300: t.tell("breathe")
        t.step(DT)
        if T0 is None and t.do=="breathe" and t.stage==2: T0=i; st["on"]=beats>0
        if st["on"] and (t.pitch<aim or st["ph"]>.5+beats): st["on"]=False
        was=bo.p.r.copy(); w.step(DT)
        if T0 is not None and i<T0+14/DT:
            g.append((np.degrees(t.pitch),t.speed,t.pos[1]-3.35,bo.phase[0]%1,bo.effort[0,0]))
    g=np.array(g); return "nose each .5 s: "+" ".join("%+.0f"%v for v in g[::30,0][:12])+" | later "+" ".join("%+.0f/%.2f"%(a[0],a[1]) for a in g[360::90])+" | 1.3 m down at %.1f s"%(np.nonzero(g[:,2]<-1.3)[0][0]*DT if (g[:,2]<-1.3).any() else 99)
print("as it is        ",go(1,1,-.5,1,0),flush=True)
for up,eff,look,down,beats in [(1.,1.,-.5,.6,1),(1.,1.,0.,.6,1),(1.,1.,.4,.6,1),(1.5,1.,-.5,.6,1),(1.5,1.,0.,.6,1),(1.5,1.,.4,.6,1),(1.2,1.,-.5,1.5,2),(1.2,1.,.2,1.5,2)]:
    print("up %.1f/s size %.1f look %+.1f down %.1f/s beats %d"%(up,eff,look,down,beats),go(up,eff,look,down,beats),flush=True)
print("done",flush=True)
