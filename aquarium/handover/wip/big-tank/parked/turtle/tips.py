"""Which part turns its nose up, at a start from rest and in the dive after a breath: newton metres, nose up +, mean over each half second."""
import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
from budget import loads, parts, DT, who
from aquarium.service.world import swim as W
def moments(p,sw,own,push):
    F,*_=loads(p,sw,own); R=sw.R[0]; r=p.r@R.T; x=R[:,0]
    M=np.cross(r,F)@x; out=[M[q].sum() for q in parts.values()]
    out.append((np.cross(r,push)@x).sum() if push is not None else 0.0)
    return out,F
def table(rows,every=30):
    print("   t   do  nose   m/s  phase effort lookup hind |  "+"  ".join("%9s"%k for k in list(parts)+["lungs+top"])+" | front up N, fwd N",flush=True)
    g=np.array(rows,float)
    for i in range(0,len(g)-every+1,every):
        q=g[i:i+every].mean(0); print("%5.1f %3.0f %+5.1f %5.2f   %.2f  %.2f  %+.2f  %+.2f |  "%tuple(q[:8])+"  ".join("%+9.2f"%v for v in q[8:14])+" | %+6.1f %+6.1f"%(q[14],q[15]),flush=True)
def start():
    p,bo,w,m=TS.alone(); rows=[]
    m.speed[:]=TS.SwimTurtle.CRUISE
    for i in range(int(12/DT)):
        m.sense(w,who,DT); was=p.r.copy(); m.act(DT); own=(p.r-was)/DT; push=m.push(); mo,F=moments(p,w,own,push); R=w.R[0]
        rows.append([i*DT,0,np.degrees(np.arcsin(-R[1,2])),m.now[0],bo.phase[0]%1,bo.effort[0].mean(),bo.look[0,1],bo.rudder[0],*mo,F[8:24,1].sum(),(F[8:24]@-R[:,2]).sum()])
        w.step(DT,push=push)
    I=0
    print("start from rest; mass %.0f kg, righting %.2f Nm for each degree"%(bo.mass[0],bo.mass[0]*W.G*TS.METACENTRE*np.radians(1))); table(rows)
def dive(seed=1,at=(4,.5,-9.),yaw=0):
    t=TS.SwimTurtle(at,np.radians(yaw),1.,-1.665,3.35,seed=seed); w=TS.Water([t],{"floor":-1.665,"surface":3.35}); rows=[]; p,sw,bo,m=w.body.p,w.swim,w.body,w.reflex; t2=None
    for i in range(int(75/DT)):
        if i==300: t.tell("breathe")
        t.step(DT); was=p.r.copy(); w.step(DT); own=(p.r-was)/DT
        if t2 is None and t.do=="breathe" and t.stage==2: t2=i
        if t2 is not None and i<t2+24/DT:
            mo,F=moments(p,sw,own,m.push(-1.665,3.35,-.1)); R=sw.R[0]
            rows.append([i*DT,t.stage if t.do=="breathe" else 9,np.degrees(np.arcsin(-R[1,2])),m.now[0],bo.phase[0]%1,bo.effort[0].mean(),bo.look[0,1],m.climb[0],*mo,F[8:24,1].sum(),(F[8:24]@-R[:,2]).sum()])
    print("the dive, seed %d (column hind = the climb it wants)"%seed); table(rows,60)
start(); dive(); print("done")
