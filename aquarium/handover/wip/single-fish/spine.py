"""model.md section 6 in numpy: the pulse table, and ``midline``, the spine as the new shader (6.5, not built) is to draw it. Run it for its checks."""
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq
t=[0,.15,.28,.41,.51,.64,.82,1]
TAB=np.array([[0,0,0],[.364,.196,-.581],[.721,.782,-.052],[.771,1,.484],[.465,.875,.889],[.123,.501,.862],[.006,.228,.527],[0,0,0]])
u=np.linspace(0,1,65); P=PchipInterpolator(t,TAB)(u)
F=np.maximum(P[:,0]+P[:,1],0); Y=np.r_[0,np.cumsum((F[1:]+F[:-1])/2)]*(1/64); AREA=Y[-1]; Y/=AREA
def bump(s,K):
    x=np.clip((s[...,None]-np.array([.3,.55,.8]))*4,-1,1); return (K*.25*(.5*x+.5+np.sin(np.pi*x)/(2*np.pi))).sum(-1)
def midline(s,K,n=4,clamp=.22):
    K=np.asarray(K,float); a0=np.clip(K@[.0183,-.0552,-.0107],-clamp,clamp)-bump(np.array(.38),K); c=np.stack([0*s,0*s+K@[-.0071,-.0046,-.0005]],-1)
    ds=(s-.38)/n
    for i in range(n):
        a=bump(.38+ds*(i+.5),K)+a0; c=c+ds[...,None]*np.stack([np.cos(a),np.sin(a)],-1)
    return c,bump(s,K)+a0
def turn_K(deg,flex=1.,top=6.5):
    b=np.where(deg>=60,1.223*deg+31.1,1.74*deg); return np.minimum(6.27*b/202,top*flex)
if __name__=='__main__':
    s=np.linspace(0,1,49)
    print('table area K1+K2',AREA,'peak of yaw rate at u',u[F.argmax()],'peak/mean',F.max()/AREA)
    for deg in (10,20,45,70,120,156): print(deg,'deg: peak K %.2f'%turn_K(deg), 'capped for 24 vertebrae %.2f'%turn_K(deg,23/30))
    w=0;L=[]
    for q in P[::4]*6.27:
        a,_=midline(s,q); b,_=midline(s,q,400); w=max(w,np.abs(a-b).max()); L.append(np.hypot(*np.diff(b,axis=0).T).sum())
    print('4 steps against 400, worst %.4f L; length %.4f..%.4f'%(w,min(L),max(L)))
    x=.38-s
    for name,K in (('pulse at 6.5',6.5*P),('pulse at 5.0 (24 vertebrae)',5*P),('pulse at 3',3*P),('ring K=2.7',[[2.7]*3]),('S brake',[[0,1.5,-1.5]])):
        m=max(np.hypot(midline(s,k)[0][:,0]-(s-.38),midline(s,k)[0][:,1]).max() for k in K); print(name,'most a point of the spine moves %.2f L'%m)
    # legacy Bend of the same total bend
    for deg in (20,60,156):
        k=turn_K(deg,.77)*P; print(deg,'legacy Bend peak %.2f'%np.abs(.357*k.sum(1)).max(), 'slope of head into the turn at u .15 .28 .41 (deg):',[round(float(np.degrees(midline(np.array([0.]),k[int(v*64)])[1][0])),1) for v in (.15,.28,.41)],
          'share of first quarter with tail against:',(k[1:17,2]*k[1:17,0]<0).mean())
    # hover path: tail tip
    # kick-and-glide: distance in a cycle D (BL) against x = peak*T, one beat of 0.7 BL stride, glide v/(1+.5 v t)
    X=np.linspace(.7,40,400); D=.35*(1+1/(1+.5*(X-.7)))+2*np.log(1+.5*(X-.7))
    for L,v,T in ((.058,2.8,.5),(.03,4.7/2,.5),(.068,2.4,.53),(.23,1.5,1.0),(.45,1.1,1.37)):
        x=np.interp(v*T,D,X); pk=x/T; print(f'L {L} mean {v} BL/s T {T}: D {v*T:.2f} BL peak {pk:.2f} BL/s kick {0.7/pk:.3f} s beat {pk/.7:.1f} Hz end {pk/(1+.5*pk*(T-.7/pk)):.2f}')
