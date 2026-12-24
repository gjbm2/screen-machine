"""python trial.py '{"row":..., "count":10000}' minutes seeds sharks [tag]: what the school does over time, in one line a seed."""
import sys, json, time, math
import numpy as np
from numba import njit
import os
if os.environ.get("OLD"): import old_school as M
else: from aquarium.service.world import open_ocean_school as M
from aquarium.tools.open_ocean_sharks import Sharks
EYE=np.array([-1.5,-.3,1.1])
@njit(cache=True, fastmath=True)
def clear(eye, d, p, h, L):
    """for each ray (unit d): does it miss every fish (a spindle .17 deep, .095 wide: mean .13)"""
    out=np.ones(len(d))
    for k in range(len(d)):
        for i in range(len(p)):
            wx,wy,wz=p[i,0]-eye[0],p[i,1]-eye[1],p[i,2]-eye[2]
            a=wx*d[k,0]+wy*d[k,1]+wz*d[k,2]
            qx,qy,qz=wx-a*d[k,0],wy-a*d[k,1],wz-a*d[k,2]
            if qx*qx+qy*qy+qz*qz>.25*L[i]*L[i]: continue
            hd=h[i,0]*d[k,0]+h[i,1]*d[k,1]+h[i,2]*d[k,2]
            nx,ny,nz=h[i,0]-hd*d[k,0],h[i,1]-hd*d[k,1],h[i,2]-hd*d[k,2]
            n2=nx*nx+ny*ny+nz*nz+1e-9
            s=(qx*nx+qy*ny+qz*nz)/n2
            s=min(max(s,-.42*L[i]),.38*L[i])
            ex,ey,ez=qx-s*nx,qy-s*ny,qz-s*nz
            u=s/(.45*L[i])
            r=.066*L[i]*math.sqrt(max(1-u*u,0.02))
            if ex*ex+ey*ey+ez*ez<r*r: out[k]=0; break
    return out
def through(p,h,L,eye=EYE,rng=np.random.default_rng(0)):
    v=p-eye; v/=np.linalg.norm(v,axis=1)[:,None]
    m=np.median(v,0); m/=np.linalg.norm(m)
    a=np.linalg.norm(v-m,axis=1); near=np.flatnonzero(a<np.percentile(a,45))
    d=v[rng.choice(near,300)]+rng.normal(0,.01,(300,3)); d/=np.linalg.norm(d,axis=1)[:,None]
    return clear(eye,d.astype(float),p.astype(float),h.astype(float),L.astype(float)).mean()
def state(s):
    p=s.p-np.median(s.p,0); flat=np.hypot(p[:,0],p[:,2])+1e-6
    turning=float(np.mean((s.h[:,0]*p[:,2]-s.h[:,2]*p[:,0])/flat))
    return float(np.linalg.norm(s.h.mean(0))),turning
def run(cfg,minutes,seed,sharks,warm=40):
    s=M.School(cfg,seed)
    hunt=Sharks(sharks,seed+100,2.2,s.row["water"],seed=seed) if sharks else None
    out=[];ms=[];thr=[];sz=[];mid=[];al=[]
    for n in range(int((warm+minutes*60)*60)):
        if hunt: hunt.step(1/60,s)
        t=time.thread_time(); s.step(1/60,hunt.hunters() if hunt else None)
        if n<warm*60: continue
        ms.append(time.thread_time()-t)
        if n%30==0:
            out.append(state(s)); mid.append(np.median(s.p,0))
        if n%600==0:
            r=s.report(); thr.append(through(s.p,s.h,s.L)); sz.append(r["size"]+[r["nearest"],r["closest_1pc"],r["farthest"]])
            from scipy.spatial import cKDTree
            T=cKDTree(s.p); _,j=T.query(s.p[::10],8); al.append(np.median((s.h[j[:,1:]]*s.h[::10][:,None]).sum(2)))
    o=np.array(out);P,T=o[:,0],np.abs(o[:,1])
    mill=(T>.6)&(P<.4); pol=(P>.65)&(T<.4); loose=(P<.4)&(T<.4)
    # longest mill
    best=run_=0
    k=np.convolve(T,np.ones(9)/9,'same')>.55
    runs=[]
    for x in k:
        if x: run_+=1
        else:
            if run_>10: runs.append(run_/2)
            run_=0
    if run_>10: runs.append(run_/2)
    mid=np.array(mid)
    print("seed %d mill %2.0f%% pol %2.0f%% loose %2.0f%% | order %.2f/%.2f/%.2f turn %.2f/%.2f/%.2f mills %s | through %.3f alike %.2f size %s near %.2f closest %.2f far %.1f | mid x %.1f..%.1f z %.1f..%.1f y %.1f | ms p20 %.2f p50 %.1f touched %d"%(seed,100*mill.mean(),100*pol.mean(),100*loose.mean(),*np.percentile(P,[5,50,95]),*np.percentile(T,[5,50,95]),[int(r) for r in runs],np.mean(thr),np.mean(al),np.mean(sz,0)[:3].round(1).tolist(),*np.mean(sz,0)[3:],*np.percentile(mid[:,0],[5,95]),*np.percentile(mid[:,2],[5,95]),mid[:,1].mean(),1e3*np.percentile(ms,20),1e3*np.median(ms),s.touched),flush=True)
    return s
if __name__=="__main__":
    cfgs=json.loads(sys.argv[1]); cfgs=cfgs if isinstance(cfgs,list) else [cfgs]
    for c in cfgs:
        print("#",json.dumps(c),flush=True)
        for sd in sys.argv[3].split(","): run(dict(c),float(sys.argv[2]),int(sd),int(sys.argv[4]))
