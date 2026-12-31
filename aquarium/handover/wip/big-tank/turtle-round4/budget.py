"""Where the turtle's push goes, over whole steady beats in free water: newtons along its way (+ forward) and up, by part; and how the front flipper meets the water, by phase."""
import numpy as np, sys
from aquarium.tools import bigtank_turtle_swim as TS, bigtank_turtle as T
from aquarium.service.world import swim as W
DT=1/60; who=np.array([0]); S=len(TS.SHELL); N=TS.STRIPS
parts={"shell":slice(0,S),"head":slice(S,S+1),"front in":slice(S+1,S+1+N//2),"front out":slice(S+1+N//2,S+1+N),"hind":slice(S+1+2*N,S+1+2*N+4)}
def loads(p,sw,own):
    R=sw.R[0]; x=sw.xi[0]; r=p.r@R.T; v=x[:3]+np.cross(x[3:],r)+own@R.T
    t,n,b=p.t@R.T,p.n@R.T,p.b@R.T; vt,vn,vb=(v*t).sum(1),(v*n).sum(1),(v*b).sum(1); sl=np.maximum(-vt,0)
    cn=p.kn*abs(vn)+p.ln*abs(vt)+p.sn*sl; cb=p.kb*abs(vb)+p.lb*abs(vt)+p.sb*sl; ct=p.kt*np.linalg.norm(v,axis=1)
    F=-(cn*vn)[:,None]*n-(cb*vb)[:,None]*b-(ct*vt)[:,None]*t; prof=-(ct*vt)[:,None]*t
    return F,prof,np.degrees(np.arctan2(vn,-vt)),np.linalg.norm(v,axis=1)
def run(speed,beat=True,secs=60,**rx):
    p,bo,w,m=TS.alone(); 
    for k,v in rx.items(): m.rx[int(k[1:])]=v
    m.speed[:]=speed; m.burst=1.0; w.start(np.array([[0,0,-speed]])); G={k:np.zeros(3) for k in parts}; P=0; n=0; ph=[]; z0=None; y0=None; pit=[]
    for i in range(int(secs/DT)):
        if beat: m.beating[:]=True
        m.climb[:]=min(max(-.4*w.X[0,1],-.2),.2); m.sense(w,who,DT); was=p.r.copy(); m.act(DT); own=(p.r-was)/DT
        if i*DT>secs/2:
            F,prof,a,s=loads(p,w,own); f=-w.R[0][:,2]; h=np.array([f[0],0,f[2]]); h/=np.linalg.norm(h)
            for k,q in parts.items(): G[k]+=[(F[q]@h).sum(),(F[q][:,1]).sum(),(prof[q]@h).sum()]
            n+=1; pit.append(np.degrees(np.arcsin(-w.R[0][1,2]))); e=S+1+5; ph.append((bo.phase[0]%1,a[e],s[e],(F[S+1:S+1+N]@h).sum()*2,F[S+1:S+1+N,1].sum()*2))
            if z0 is None: z0=w.X[0].copy(); p0=bo.phase[0]
        w.step(DT,push=m.push())
    d=np.linalg.norm((w.X[0]-z0)[[0,2]]); return G,n,d/(n*DT),d/max(bo.phase[0]-p0,1e-9),np.array(ph),np.array(pit),bo.mass[0]
if __name__=="__main__":
    G,n,v,l,ph,pit,mass=run(.45)
    print("mass %.0f kg; %.2f m/s, %.2f lengths a beat, nose %.1f..%.1f mean %.1f"%(mass,v,l,pit.min(),pit.max(),pit.mean()))
    for k,g in G.items(): print("  %-9s forward %+6.2f N  up %+6.2f N  (friction along itself %+.2f)"%(k,*(g/n)))
    print("phase: angle to its path (+ from behind/face), speed of the strip, both front flippers forward N, up N")
    for a in np.arange(0,1,.1):
        q=ph[(ph[:,0]>=a)&(ph[:,0]<a+.1)]
        if len(q): print("  %.1f  %+5.0f deg  %.2f m/s  %+6.1f  %+6.1f"%(a,*q[:,1:].mean(0)))
    p,bo,w,m=TS.alone(); w.start(np.array([[0,0,-.6]])); x=[]
    for i in range(int(12/DT)):
        m.speed[:]=0; m.sense(w,who,DT); was=p.r.copy(); m.act(DT); own=(p.r-was)/DT
        if i==60: F,prof,a,s=loads(p,w,own); f=-w.R[0][:,2]; print("glide at %.2f m/s:"%np.linalg.norm(w.xi[0,:3]),"  ".join("%s %+.2f (fr %+.2f)"%(k,(F[q]@f).sum(),(prof[q]@f).sum()) for k,q in parts.items()),"| flipper angle %+.0f"%a[S+6], "pitch %.1f"%np.degrees(np.arcsin(-w.R[0][1,2])))
        w.step(DT,push=m.push()); x.append((-w.X[0,2],np.linalg.norm(w.xi[0,:3])))
    x=np.array(x); print("glide: speed lost per metre %.3f (notes: 0.12)"%(np.log(x[120,1]/x[-1,1])/(x[-1,0]-x[120,0])))
