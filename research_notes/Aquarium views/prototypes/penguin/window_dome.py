"""Final window, traced in 3D. Pane centre = origin, z into water. TV plane z=-rec. Eye at (ex,ey,-(2.75+rec))."""
import numpy as np
from scipy.optimize import minimize
N=1.333;TV=2.75;REC=.45;D=TV+REC;K=TV/D;PX=1.65/3840;W,H=1.65,.93
def trace(E,p,a,s):
    d=p-E; d/=np.linalg.norm(d,axis=-1,keepdims=True)
    if s==0: h=p.copy(); n=np.broadcast_to([0,0,1.],p.shape)
    else:
        R=(a*a+s*s)/(2*s); c=np.array([0,0,s-R]); oc=p-c; b=(oc*d).sum(-1); q=(oc*oc).sum(-1)-R*R
        t=-b+np.sqrt(b*b-q); h=p+t[...,None]*d; n=(h-c)/R
    ci=(d*n).sum(-1); ct=np.sqrt(1-(1-ci**2)/N**2)
    return h, d/N+(ct-ci/N)[...,None]*n
def at(h,w,z): return h+w*((z-h[...,2])/w[...,2])[...,None]
def fit(a,s,ex,ey,ring,ycr,edge=.95,zs=(.8,1,1.5,2,3,5,8)):
    E=np.array([ex,ey,-D]); g=np.linspace(-a,a,61); X,Y=np.meshgrid(g,g,indexing='xy'); m=np.hypot(X,Y)<edge*a
    P=np.stack([X,Y,0*X],-1); 
    # TV crop: screen y of pane point (TV coords, ring centre at ycr)
    yt=ycr+ey+(Y-ey)*K; m&=(yt>-H/2)
    h,w=trace(E,P[m],a,s); A=np.stack([at(h,w,z) for z in zs],0) # depth,pt,3
    pp=P[m]
    def q(v):
        e=np.array([v[0],v[1],-v[2]]); return e[:2]+(A[...,:2]-e[:2])*(v[2]/(v[2]+A[...,2]))[...,None]
    # local jacobian mean q wrt p by linear fit of radial derivative on grid
    def resid(v,full=False):
        Q=q(v); qb=Q.mean(0); G=np.full(X.shape+(2,),np.nan); G[m]=qb
        dx=np.gradient(G,g,axis=1)[m]; dy=np.gradient(G,g,axis=0)[m]
        J=np.stack([dx,dy],-1); ok=np.isfinite(J).all((-1,-2)); Ji=np.linalg.inv(J[ok])
        e=np.einsum('nij,dnj->dni',Ji,(Q-qb)[:,ok]); r=np.linalg.norm(e,axis=-1)*K/PX
        bare=np.linalg.norm(Q-pp[:,:2],axis=-1)*K/PX
        return (r,bare,J[ok],pp[ok]) if full else np.sqrt((r**2).mean())+.15*r.max()
    best=min((minimize(resid,[ex*c,ey*c,v0],method='Nelder-Mead',options=dict(xatol=1e-4,fatol=1e-3,maxiter=900)) for c in (0,.3) for v0 in (.8,1.3)),key=lambda r:r.fun)
    r,b,J,p2=resid(best.x,True)
    c=np.argmin(np.hypot(*p2[:,:2].T)); 
    print(f' a {a:.3f} s {s:.3f} eye({ex},{ey}): moved eye {best.x.round(3)}; no warp worst {b.max():.0f}px; 2D warp: worst {r.max():.0f}px, 95% {np.percentile(r,95):.1f}, by depth worst {[round(x) for x in r.max(1)]} for {zs}; centre stretch {1/np.sqrt(abs(np.linalg.det(J[c]))):.2f}')
    # radial-only lookup about best centre: residual if warp forced radial about pane centre
    return best.x
print('reproduce window.md D: ring 1.20 on axis'); fit(.56,.37,0,0,1.2,-.165)
for nm,rat in (('0.66',.66),('hemi',1.),('0.4',.4)):
    print('FINAL ring 1.10 bulge',nm); a=.55*.933; s=rat*a
    for e in ((0,0),(0,.2),(.3,.2)): fit(a,s,*e,1.1,-.115)
