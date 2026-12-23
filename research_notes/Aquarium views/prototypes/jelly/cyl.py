# Horizontal cross-section of a water-filled acrylic cylinder seen from outside. Eye at (0,-D) in air, axis at 0. Metres.
import numpy as np
NA,NP,NW=1.0,1.49,1.34
def refr(d,n,r):
    c=-(d@n)
    if c<0: n=-n; c=-c
    k=1-r*r*(1-c*c)
    return None if k<0 else r*d+(r*c-np.sqrt(k))*n
def ray(D,a,R,t):
    """air angle a -> entry point in water, direction in water"""
    e=np.array([0.,-D]); d=np.array([np.sin(a),np.cos(a)])
    b=e@d; q=b*b-(e@e-(R+t)**2)
    if q<0: return None
    p=e+d*(-b-np.sqrt(q)); d=refr(d,p/(R+t),NA/NP)
    b=p@d; q=b*b-(p@p-R*R)
    if q<0: return None
    p2=p+d*(-b-np.sqrt(q)); d2=refr(d,p2/R,NP/NW)
    return p2,d2
if __name__=='__main__':
    for R,t,D in ((.45,.03,2.9),(.60,.04,2.95),(1.2,.06,3.5),(.45,.03,1.5)):
        amax=np.arcsin((R+t)/D); A=np.linspace(-amax*.999999,amax*.999999,40001)
        X=[];F=[]
        good=[ray(D,a,R,t) for a in A]
        ok=[g is not None for g in good]; A2=A[ok]; G=[g for g in good if g is not None]
        P=np.array([g[0] for g in G]); V=np.array([g[1] for g in G])
        print(f'\nR={R} wall={t} eye {D}: silhouette half angle {np.degrees(amax):.1f}, water seen out to {np.degrees(A2.max()):.2f} deg = {np.sin(A2.max())/np.sin(amax):.3f} of it')
        print(' plane  screen-frac: mapping of apparent position on the axis plane (fraction of R) -> true x at depth z; mag=apparent/true')
        for z in (-.8*R,-.5*R,0,.5*R,.8*R,.95*R):
            s=(z-P[:,1])/V[:,1]; x=P[:,0]+s*V[:,0]; valid=(s>0)&(x*x+z*z<R*R)
            app=np.tan(A2)*(D+z)      # where it would seem to be at that depth with no refraction
            if valid.sum()<10: continue
            xi,ai=x[valid],app[valid]; m=np.gradient(ai)/np.gradient(xi)
            mid=np.argmin(abs(xi)); half=np.argmin(abs(ai-.5*ai.max()))
            folds=(np.diff(np.sign(np.gradient(xi)))!=0).sum()
            print(f'  z={z/R:+.2f}R  mag centre {m[mid]:.2f}  half-way {m[half]:.2f}  x covers {xi.min()/R:+.2f}..{xi.max()/R:+.2f}R  folds {folds}')
