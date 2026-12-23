"""Trailing fin as an inextensible strip in still water (plan view). Quadratic normal drag,
weak tangential drag, bending stiffness falling to the tip, added mass. Root = tail root of a
fish that swims, turns 90 deg in 0.7 s, then stops. CPU only."""
import os; os.environ["OMP_NUM_THREADS"]="1"
import numpy as np
from PIL import Image, ImageDraw
rho=1000.
def run(L,EI0,N=14,T=9.,f=1.6,dt=1/6000,out=1/60,w=0.05,seed=0):
    ds=L/N; pose=[]; 
    U=lambda t: 0.06*(1 if t<3.8 else np.exp(-(t-3.8)/0.5)) if t<5.5 else 0.05*(1-np.exp(-(t-5.5)/.6))
    def yaw(t):
        s=np.clip((t-2.2)/1.6,0,1); a=np.pi/2*(3*s*s-2*s**3)
        s=np.clip((t-6.5)/1.2,0,1); return a-1.2*(3*s*s-2*s**3)
    amp=lambda t: 1.0 if (t<3.8 or t>5.5) else .12
    com=np.zeros(2); 
    s_m=(np.arange(N)+.5)/N
    ma=rho*np.pi/4*w*w*0.35+0.02      # kg/m, reduced added mass (free edge)
    m=ma*ds
    EI=EI0*(1-0.9*np.linspace(0,1,N+1)[1:-1])**2
    def root(t,com):
        h=yaw(t); wob=amp(t)*np.sin(2*np.pi*f*t)
        body=h+0.0; d=np.array([np.cos(body),np.sin(body)]); n=np.array([-d[1],d[0]])
        r=com-0.045*d+n*0.006*wob; a=body+np.pi+0.35*amp(t)*np.sin(2*np.pi*f*t-1.2)
        return r,a,h
    r,a,h=root(0,com); e=np.array([np.cos(a),np.sin(a)])
    P=r+np.outer(np.arange(N+1)*ds,e); V=np.zeros_like(P); t=0; res=[];k=0
    nout=int(round(out/dt))
    for step in range(int(T/dt)):
        t=step*dt; h=yaw(t); com=com+U(t)*dt*np.array([np.cos(h),np.sin(h)])
        r,a,h=root(t,com); e0=np.array([np.cos(a),np.sin(a)])
        # tangents, drag
        D=np.diff(P,axis=0); l=np.linalg.norm(D,axis=1)[:,None]; tt=D/l; nn=np.stack([-tt[:,1],tt[:,0]],1)
        vm=.5*(V[1:]+V[:-1]); un=(vm*nn).sum(1); ut=(vm*tt).sum(1)
        F=np.zeros_like(P); fd=-(.5*rho*1.6*w*np.abs(un)*un+0.02*un*rho*w*0.1)[:,None]*nn*ds-(.5*rho*0.03*w*2*np.abs(ut)*ut+0.05*ut*w)[:,None]*tt*ds
        F[1:]+=fd/2; F[:-1]+=fd/2
        # bending incl. clamp to root direction
        ang=np.unwrap(np.r_[a,np.arctan2(D[:,1],D[:,0])]); kap=np.diff(ang)
        M=np.r_[EI0,EI]*kap/ds   # moment at joints 0..N-1
        q=np.zeros((N,2)); # torque on segment i = M[i+1]-M[i] -> couple
        tq=np.r_[M[1:],0]-M; q=(tq/ds)[:,None]*nn
        F[1:]+=q; F[:-1]-=q
        V=V+dt*F/m; V*=0.99995; Pn=P+dt*V; Pn[0]=r
        for it in range(12):
            for odd in (0,1):
                i=np.arange(odd,N); i=i[(i%2)==odd]
                D=Pn[i+1]-Pn[i]; L_=np.linalg.norm(D,axis=1)[:,None]; c=(L_-ds)/L_*D
                wi=np.where(i==0,0.,.5)[:,None]; Pn[i]+=c*wi; Pn[i+1]-=c*(1-wi)
        V=(Pn-P)/dt; P=Pn
        if step%nout==0:
            D=np.diff(P,axis=0); res.append((t,h,np.unwrap(np.r_[h+np.pi,np.arctan2(D[:,1],D[:,0])])[1:]-h-np.pi,com.copy(),P.copy()))
    return res
def analyse(name,res,L):
    A=np.array([x[2] for x in res])[30:]; N=A.shape[1]
    if not np.isfinite(A).all(): print(name,"BLEW UP");return
    ds=L/N
    B=A; u,s,vt=np.linalg.svd(B,full_matrices=False)
    def shp(A): return np.cumsum(np.stack([np.cos(A),np.sin(A)],-1)*ds,1)
    line=[]
    for k in (1,2,3,4,5):
        R=(u[:,:k]*s[:k])@vt[:k]; e=np.linalg.norm(shp(R)-shp(A),axis=-1)[:,-1]*1000; line.append("%d:%.1f/%.1f"%(k,np.sqrt((e**2).mean()),e.max()))
    # quadratic-in-s station fit (values at 3,4 stations, linear interpolation)
    for k in (2,3,4):
        st=np.linspace(0,N-1,k); R=np.array([np.interp(np.arange(N),st,np.interp(st,np.arange(N),a)) for a in A]); e=np.linalg.norm(shp(R)-shp(A),axis=-1)[:,-1]*1000; line.append("st%d:%.1f/%.1f"%(k,np.sqrt((e**2).mean()),e.max()))
    # driven lag chain: theta_i'=(theta_{i-1}-theta_i)/tau
    h=np.array([x[1] for x in res]); best=None
    AW=np.array([x[2]+x[1] for x in res]); root=AW[:,0]
    for tau in np.geomspace(.02,2,40):
        for g in (0,):
            y=np.zeros_like(AW); y[0]=AW[0]
            y[:,0]=root
            for n in range(1,len(y)):
                for i in range(1,N): y[n,i]=y[n-1,i]+(1/60)/(tau+1/60)*(y[n,i-1]-y[n-1,i])
            e=np.linalg.norm(shp(y[30:])-shp(AW[30:]),axis=-1)[:,-1]*1000
            rm=np.sqrt((e**2).mean())
            if best is None or rm<best[0]: best=(rm,e.max(),tau*(N-1))
    tip=np.degrees(A[:,-1]); T=np.array([x[0] for x in res])[30:]
    # settle after the turn
    after=(T>3.2)&(T<5.5); ts=T[after]; tp=np.abs(tip[after]); big=ts[tp>10]
    print(name,"tip-vs-body angle max %.0f deg; >10deg until %.2f s after the turn ends"%(np.abs(tip).max(),(big.max()-3.2) if len(big) else 0),"| tip err mm rms/max:"," ".join(line),"| lag chain best rms %.1f max %.1f mm total lag %.2f s"%best)
    return A
def strip(res,L,fn,t0=2.3,t1=5.2,n=10):
    W=190; im=Image.new("RGB",(W*n,200),"white"); d=ImageDraw.Draw(im)
    for j,t in enumerate(np.linspace(t0,t1,n)):
        r=min(res,key=lambda x:abs(x[0]-t)); c=r[3]; k=620
        f=lambda p:(W*j+W/2+(p[0]-c[0])*k,100-(p[1]-c[1])*k)
        h=r[1]; e=np.array([np.cos(h),np.sin(h)]); d.line([f(c+.05*e),f(c-.045*e)],fill=(230,110,30),width=16); d.line([f(p) for p in r[4]],fill=(20,60,160),width=3); d.text((W*j+4,4),"%.2fs"%t,fill="black")
    im.save(fn)
if __name__=="__main__":
    for nm,L,EI in (("common/fantail 35 mm stiff",.035,3e-6),("ryukin 60 mm",.06,1e-6),("veiltail 100 mm soft",.10,3e-7),("veiltail 100 mm very soft",.10,5e-8)):
        r=run(L,EI); analyse(nm,r,L); strip(r,L,nm.replace(" ","_").replace("/","_")+".png")
