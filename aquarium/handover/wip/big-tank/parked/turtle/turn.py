"""Asked for 35 degrees a second to the right for 12 s, from its cruise: what it makes of it, and which part turns it (yaw moment about the world's up, newton metres, + = to the right)."""
import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
from budget import loads, parts, DT, who
def go(rx,ask=35,parts_too=False):
    p,bo,w,m=TS.alone(); g=[]; Y=[]
    for k,v in rx.items(): m.rx[k]=v
    m.speed[:]=TS.SwimTurtle.CRUISE
    for i in range(int(42/DT)):
        m.turn[:]=np.radians(ask) if 20<=i*DT<32 else 0.0
        m.sense(w,who,DT); was=p.r.copy(); m.act(DT); own=(p.r-was)/DT; R=w.R[0]
        if parts_too and 25<=i*DT<32:
            F,*_=loads(p,w,own); r=p.r@R.T; M=-np.cross(r,F)[:,1]; Y.append([M[q].sum() for q in list(parts.values())[:2]]+[M[8:16].sum(),M[16:24].sum(),M[24:28].sum()])
        w.step(DT,push=m.push()); f=-w.R[0][:,2]
        g.append((np.degrees(-w.xi[0,4]),np.degrees(np.arcsin(np.clip(-R[1,0],-1,1))),np.linalg.norm(w.xi[0,:3]),w.xi[0,:3]@R[:,0],np.degrees(np.arcsin(-R[1,2])),w.X[0,1],bo.effort[0,0],bo.effort[0,1]))
    g=np.array(g); q=g[int(25/DT):int(32/DT)]; z=g[int(38/DT):]; first=np.nonzero(np.cumsum(g[int(20/DT):,0])*DT>90)[0]
    return "%5.1f deg/s, lean %+3.0f, %.2f m/s, sideways %+.2f (most %.2f), nose %+3.0f..%+3.0f, radius %.2f m, a quarter turn in %4.1f s, height %+.2f | after: %+.1f deg/s %.2f m/s"%(q[:,0].mean(),q[:,1].mean(),q[:,2].mean(),q[:,3].mean(),abs(q[:,3]).max(),q[:,4].min(),q[:,4].max(),q[:,2].mean()/max(np.radians(q[:,0].mean()),1e-3),first[0]*DT if len(first) else 99,q[-1,5]-g[int(20/DT),5],z[:,0].mean(),z[-1,2]),(np.mean(Y,0).round(2) if Y else "")
if __name__=="__main__":
    print("now",*go({},parts_too=True),"shell head left right hind",flush=True)
    for n,rx in [("bank .98 pull 3",{25:.98,28:3.}),("bank .98 pull 6",{25:.98,28:6.}),("bank .6",{25:.6}),("bank .3",{25:.3}),("bank .3 rudder 1.2",{25:.3,30:1.2}),("rudder 1.2",{30:1.2}),("inner 0",{29:0.}),("bank .3 inner 0 rudder 1.2",{25:.3,29:0.,30:1.2}),("bank 0 inner 0 rudder 1.2",{25:0.,29:0.,30:1.2}),("hurry 1",{15:1.}),("bank .3 inner 0 rudder 1.2 hurry 1 slip 0",{25:.3,29:0.,30:1.2,15:1.,6:0.}),("slip 0",{6:0.}),("across 0",{20:0.})]:
        print("%-44s"%n,*go(rx,parts_too=True),flush=True)
    print("done",flush=True)
