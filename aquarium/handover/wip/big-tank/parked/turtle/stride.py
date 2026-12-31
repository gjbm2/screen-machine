"""One physical change at a time: lengths a beat, speed and nose at a steady beat, neutral in the water."""
import numpy as np, sys
from aquarium.tools import bigtank_turtle_swim as TS, bigtank_turtle as T
DT=1/60; who=np.array([0]); S=len(TS.SHELL); N=TS.STRIPS; FL=slice(S+1,S+1+2*N); HI=slice(S+1+2*N,None)
def go(hz=.238,shell=1.,skin=1.,slope=1.,plate=1.,mb=1.,look=None,clock=None,secs=50,effort=1.):
    p,bo,w,m=TS.alone(); p.kt[:S]*=shell; p.kt[FL]*=skin; p.kt[HI]*=skin; bo._ln0[FL]*=slope; bo.ln0[:,FL]*=slope; bo._slope[FL]*=slope; p.kn[FL]*=plate; p.mb[:S]*=mb
    m.rx[21]=0; w.start(np.array([[0,0,-.45]])); X=[];ph=[];pit=[];lu=[]
    for i in range(int(secs/DT)):
        m.beating[:]=True; m.speed[:]=1.0; m.quick=hz/m.hz0; m.slow=hz/m.hz0; m.room[:]=effort
        m.climb[:]=min(max(-.4*w.X[0,1]-.8*w.xi[0,1],-.2),.2)
        m.sense(w,who,DT)
        if clock: b0=bo.phase[0]%1; m.hz[:]=hz*clock(b0)
        m.act(DT); w.step(DT,push=m.push()); X.append(w.X[0].copy()); ph.append(bo.phase[0]); pit.append(np.degrees(np.arcsin(-w.R[0][1,2]))); lu.append(bo.look[0,1])
    k=len(X)//2; X=np.array(X); d=np.linalg.norm((X[-1]-X[k])[[0,2]]); return d/((len(X)-k)*DT), d/(ph[-1]-ph[k]), np.mean(pit[k:]), np.std(pit[k:]), np.mean(lu[k:]), X[-1,1]-X[k,1]
def glide(shell=1.,skin=1.):
    p,bo,w,m=TS.alone(); p.kt[:S]*=shell; p.kt[S:]*=skin; m.rx[21]=0; w.start(np.array([[0,0,-.6]])); x=[]
    for i in range(int(10/DT)):
        m.speed[:]=0; m.sense(w,who,DT); m.act(DT); w.step(DT,push=m.push()); x.append((-w.X[0,2],np.linalg.norm(w.xi[0,:3])))
    x=np.array(x); return np.log(x[90,1]/x[-1,1])/(x[-1,0]-x[90,0])
if __name__=="__main__":
    fast=lambda a,b,f: (lambda p: f if a<=p<b else 1.0)
    print("glide loss per metre: as is %.3f | shell x.5 %.3f | shell x.5, skin x.35 %.3f | shell .3 skin .35 %.3f"%(glide(),glide(.5),glide(.5,.35),glide(.3,.35)),flush=True)
    V={"as is":{},"shell x.5":dict(shell=.5),"skin x.35":dict(skin=.35),"both":dict(shell=.5,skin=.35),"both slope 1.25":dict(shell=.5,skin=.35,slope=1.25),"both plate 1.5":dict(shell=.5,skin=.35,plate=1.5),"both .30 Hz":dict(shell=.5,skin=.35,hz=.30),"both .18 Hz":dict(shell=.5,skin=.35,hz=.18),
       "both, half strokes":dict(shell=.5,skin=.35,effort=.6)}
    for a in np.arange(0,1,.2): V["both, x2 clock from %.1f"%a]=dict(shell=.5,skin=.35,clock=fast(a,a+.2,2.0))
    for k,v in V.items(): print("%-26s %.2f m/s  %.2f lengths a beat  nose %+.1f (sd %.1f)  look up %+.2f  height %+.2f"%((k,)+go(**v)),flush=True)
