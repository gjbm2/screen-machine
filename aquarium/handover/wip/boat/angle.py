"""The ride and the jet's angle at the blades, old and new, on the engine's sea (wind 7). angle.py [starts...]: seconds of the sea at which the screw starts."""
import sys,numpy as np
from sea import *; import hull; from bil import bil
import wash as N_, wash_R as O_
ss,rr=np.meshgrid(np.linspace(-2.7,2.7,28),np.linspace(-0.85,0.85,10),indexing='ij'); k=hull.bottoms(ss,rr)>0; ss,rr=ss[k],rr[k]
sea=Sea(wind=float(__import__('os').environ.get('WIND',7))); DT=1/60; YAW=np.radians(84); C,S_=np.cos(YAW),np.sin(YAW); AL=np.linspace(-9,-9+28.672,64)
RPS=lambda up:4*up(0,1)+5*up(1.5,4)
def at(m,x,y,t,g0=1,g1=1):
    o=0;g=1
    for i in range(2):
        X=TX[i]; u=((x*X[0]+y*X[1])/TILE[i]*sea.n)%sea.n; v=((-x*X[1]+y*X[0])/TILE[i]*sea.n)%sea.n; a=bil(m[i],u.ravel(),v.ravel()).reshape(x.shape+(2,)); g=g*a[...,1]
        o=o+a[...,0]*(1 if i==0 else g)*(g0,g1)[i]
    return o+sea.swell(x,y,t)[0]
def ride(t0,til=8,pre=8):
    """time from the screw's start, boat along, v, rps, old and new (heave,pitch), the sea along the trail"""
    x=6.1;y=5.75;v=0.03; out=[]; o=np.zeros(4); n=None; t=t0-pre; on=-pre
    while on<til:
        m=sea.heights(t); go=max(on,0); up=lambda a,b:min(max((go-a)/b,0),1); rps=(RPS(up) if on>0 else 0)
        v+=((1.8*up(1,3) if on>0 else 0.03)-v)*DT/(2.6 if on>0 else 3); x+=v*C*DT;y+=v*S_*DT
        X=x+ss*C-rr*S_;Y=y+ss*S_+rr*C; e=at(m,X,Y,t); W=np.array((e.mean(),(e*ss).sum()/(ss*ss).sum()))
        for j,(T,z) in enumerate(((1.7,.28),(1.6,.30))):
            w=2*np.pi/T; o[2*j+1]+=(w*w*(W[j]-o[2*j])-2*z*w*o[2*j+1])*DT; o[2*j]+=o[2*j+1]*DT
        e=at(m,X,Y,t,.8,.5); W2=np.array((e.mean(),(e*ss).sum()/(ss*ss).sum())); MU=np.array((.71,.69))
        if n is None: n=np.array((W2*(1-MU),(0,0))); was=W2
        for j,(T,z) in enumerate(((1.75,.28),(1.65,.30))):
            w=2*np.pi/T; n[1,j]+=(w*w*((1-MU[j])*W2[j]-n[0,j])+2*z*w*((1-MU[j])*(W2[j]-was[j])/DT-n[1,j]))*DT; n[0,j]+=n[1,j]*DT
        was=W2; q=n[0]+MU*W2
        if on<=0: x0,y0=x,y
        out.append((on,(x-x0)*C+(y-y0)*S_,v,rps,o[0],o[2],q[0],q[1],at(m,np.array([x-2.68*C]),np.array([y-2.68*S_]),t)[0])+tuple(at(m,x0+AL*C,y0+AL*S_,t))); t+=DT;on+=DT
    return np.array(out)
def jet(R,w,mod,h,p,lift,til=6):
    turn=0;res=[]
    for r in R[R[:,0]>0]:
        if r[0]>til: break
        turn+=2*np.pi*r[3]*DT
        if lift: w.H=r[9:]
        z=r[h]-2.68*r[p]; w.emit(r[1],r[3],turn,r[2],z,r[0],DT,*((r[p],) if lift else ())); w.step(DT)
        if int(r[0]/DT)%6==0 and r[0]>.6:
            P=w.P[w.P[:,3]>0]; b=r[1]-2.68-0.05-P[:,0]; q=np.clip((w.stern[0]-P[:,0])/mod.LETS,0,1) if lift else 0; q=q*q*(3-2*q); H=(1-q)*w.stern[1]+q*np.interp(P[:,0],AL,r[9:])*np.exp(1.1*np.minimum(P[:,2],0)) if lift else 0; Z=P[:,2]+H-(z-0.37); k=(b>0.05)&(b<2)&(P[:,8]<3)
            if k.sum()>50: a=np.polyfit(b[k],Z[k],1)[0]; res.append((r[0],np.degrees(np.arctan(a)),np.degrees(np.arctan((b[k]*Z[k]).sum()/(b[k]**2).sum())),b[k].max(),np.degrees(r[p])))
    return np.array(res)
if __name__=='__main__':
    for t0 in [float(a) for a in sys.argv[1:]] or (40,90,150):
        R=ride(t0); a=R[:,0]>-4
        for n,h,p in (('old',4,5),('new',6,7)):
            z=R[a,h]-2.68*R[a,p]; print('sea %3.0f  ride %s: shaft sd %.3f m, %.2f to %.2f; pitch sd %.2f deg; against the water at the stern sd %.3f'%(t0,n,z.std(),z.min(),z.max(),np.degrees(R[a,p]).std(),(z-R[a,8]*np.exp(-.4)).std()))
        for n,mod,h,p,l in (('old',O_,4,5,0),('new ride',O_,6,7,0),('all new',N_,6,7,1)):
            w=mod.Wash(); J=jet(R,w,mod,h,p,l); print('   jet, %-8s: angle up from level: mean %.1f sd %.1f, %.0f to %.0f;  share within 10 of its mean %.2f; from the shaft %.0f to %.0f'%(n,J[:,1].mean(),J[:,1].std(),J[:,1].min(),J[:,1].max(),(abs(J[:,1]-J[:,1].mean())<10).mean(),J[:,2].min(),J[:,2].max())); print('     ',*('%.0f'%q for q in J[::2,2]),flush=True)
