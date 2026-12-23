"""Prototype of a guided sardine mill: numba grid neighbours, one struct of arrays. World metres, y up."""
import numpy as np, math, time, sys
from numba import njit, prange, set_num_threads
BL=0.19
@njit(cache=True)
def grid(p,cell,org,nx,ny,nz,start,order,key):
    n=len(p); start[:]=0
    for i in range(n):
        a=min(max(int((p[i,0]-org[0])/cell),0),nx-1); b=min(max(int((p[i,1]-org[1])/cell),0),ny-1); c=min(max(int((p[i,2]-org[2])/cell),0),nz-1)
        k=(a*ny+b)*nz+c; key[i]=k; start[k+1]+=1
    for k in range(nx*ny*nz): start[k+1]+=start[k]
    fill=start[:-1].copy()
    for i in range(n): order[fill[key[i]]]=i; fill[key[i]]+=1
@njit(parallel=True,cache=True,fastmath=True)
def think(p,h,v,want,pace,alarm,off,every,cell,org,nx,ny,nz,start,order,mill,spacing,shark,sh_h,R,noise,seedang):
    n=len(p); m=(n-off+every-1)//every
    for q in prange(m):
        i=off+q*every
        a=min(max(int((p[i,0]-org[0])/cell),0),nx-1); b=min(max(int((p[i,1]-org[1])/cell),0),ny-1); c=min(max(int((p[i,2]-org[2])/cell),0),nz-1)
        sx=sy=sz=ax=ay=az=cx=cy=cz=0.0; k=0; al=0.0
        for x in range(max(a-1,0),min(a+2,nx)):
            for y in range(max(b-1,0),min(b+2,ny)):
                for z in range(max(c-1,0),min(c+2,nz)):
                    kk=(x*ny+y)*nz+z
                    for t in range(start[kk],start[kk+1]):
                        j=order[t]
                        if j==i: continue
                        dx=p[j,0]-p[i,0]; dy=p[j,1]-p[i,1]; dz=p[j,2]-p[i,2]; d2=dx*dx+dy*dy+dz*dz
                        if d2>cell*cell or d2<1e-10: continue
                        d=math.sqrt(d2); k+=1
                        w=max(0.0,1-d/spacing); w=w*w*6/d
                        sx-=dx*w; sy-=dy*w*1.0; sz-=dz*w
                        ax+=h[j,0]; ay+=h[j,1]; az+=h[j,2]; cx+=dx; cy+=dy; cz+=dz
                        if d<1.7*spacing and alarm[j]>al: al=alarm[j]
        # the mill: a ring of radius Rm, half width rm, half height hm about a centre
        X=p[i,0]-mill[0]; Y=p[i,1]-mill[1]; Z=p[i,2]-mill[2]; r=math.hypot(X,Z)+1e-6
        tx=-Z/r*mill[6]; tz=X/r*mill[6]
        er=(r-mill[3])/mill[4]; ey=Y/mill[5]; e=math.sqrt(er*er+ey*ey)
        g=0.0 if e<0.75 else min((e-0.75)*1.6,2.0)
        fx=tx-g*er/(e+1e-6)*X/r-0.35*X/r*mill[4]/mill[3]; fz=tz-g*er/(e+1e-6)*Z/r-0.35*Z/r*mill[4]/mill[3]; fy=-g*ey/(e+1e-6)*0.8
        inv=1.0/max(k,1)
        ux=1.0*fx+1.3*ax*inv+sx+0.25*cx*inv/spacing; uy=1.0*fy+1.0*ay*inv+sy+0.25*cy*inv/spacing; uz=1.0*fz+1.3*az*inv+sz+0.25*cz*inv/spacing
        pc=mill[7]*(1+0.10*math.sin(seedang[i]))
        Dx=p[i,0]-shark[0]; Dy=p[i,1]-shark[1]; Dz=p[i,2]-shark[2]
        s=min(max(Dx*sh_h[0]+Dy*sh_h[1]+Dz*sh_h[2],-0.7),0.7); Dx-=s*sh_h[0]; Dy-=s*sh_h[1]; Dz-=s*sh_h[2]
        ds=math.sqrt(Dx*Dx+Dy*Dy+Dz*Dz)+1e-6
        if ds<R:
            f=1-ds/R; w=min(1.0,2*f); 
            ux=ux*(1-w)+w*(Dx/ds*1.0-0.55*sh_h[0]); uy=uy*(1-w)+w*(Dy/ds*1.0-0.55*sh_h[1]); uz=uz*(1-w)+w*(Dz/ds*1.0-0.55*sh_h[2]); pc*=1+2.6*f
            if f>0.45: al=1.0
        ux+=noise*math.sin(seedang[i]*3.1+p[i,0]*2); uy+=0.4*noise*math.sin(seedang[i]*2.3+p[i,2]*2); uz+=noise*math.cos(seedang[i]*1.7+p[i,1]*3)
        uy=max(min(uy,0.45*math.hypot(ux,uz)),-0.45*math.hypot(ux,uz))
        l=math.sqrt(ux*ux+uy*uy+uz*uz)+1e-9
        want[i,0]=ux/l; want[i,1]=uy/l; want[i,2]=uz/l; pace[i]=pc
        if al>0.25 and alarm[i]<0.05: alarm[i]=-al*0.93 if al*0.93>0.25 else 0.0   # heard: fires after the latency
@njit(parallel=True,cache=True,fastmath=True)
def move(p,h,v,want,pace,alarm,wait,roll,phase,seedang,turn,dt):
    for i in prange(len(p)):
        d=h[i,0]*want[i,0]+h[i,1]*want[i,1]+h[i,2]*want[i,2]; ang=math.acos(min(max(d,-1.0),1.0))
        f=min(1.0,turn*dt/(ang+1e-6)); f=min(f,dt/0.12)
        ox,oz=h[i,0],h[i,2]
        x=h[i,0]+(want[i,0]-h[i,0])*f; y=h[i,1]+(want[i,1]-h[i,1])*f; z=h[i,2]+(want[i,2]-h[i,2])*f
        l=math.sqrt(x*x+y*y+z*z)+1e-9; h[i,0]=x/l; h[i,1]=y/l; h[i,2]=z/l
        yawrate=(ox*z-oz*x)/dt
        if alarm[i]<0:
            wait[i]+=dt
            if wait[i]>0.084: alarm[i]=-alarm[i]; wait[i]=0
        elif alarm[i]>0: alarm[i]=alarm[i]-dt/0.35 if alarm[i]>dt/0.35 else 0.0
        bank=0.35*math.tanh(yawrate/1.5)+0.05*math.sin(seedang[i]*5)+ (1.0 if alarm[i]>0 else 0.0)*0.9
        roll[i]+=(bank-roll[i])*dt/0.09
        v[i]+=(pace[i]*(1.6 if alarm[i]>0 else 1.0)-v[i])*dt/0.25
        seedang[i]+=dt*0.5
        for a in range(3): p[i,a]+=h[i,a]*v[i]*dt
        phase[i]=(phase[i]+dt*v[i]/(0.65*0.19))%1.0
class School:
    def __init__(s,N,spacing=1.3,seed=0,ball=False,threads=1):
        set_num_threads(threads); rng=np.random.default_rng(seed); s.N=N; s.sp=spacing*BL
        V=N*s.sp**3*0.8
        if ball: Rm,rm,hm=0.45*(V*.75/math.pi)**(1/3),0,0; R0=(V*.75/math.pi)**(1/3); s.mill=np.array([0,0,0,0.5*R0,0.55*R0,0.95*R0,1.0,0.75])
        else: r=(V/(2*math.pi**2*1.9))**(1/3); s.mill=np.array([0,0,0,1.9*r,r,r,1.0,0.30])
        m=s.mill; a=rng.uniform(0,2*math.pi,N); q=np.sqrt(rng.random(N)); b=rng.uniform(0,2*math.pi,N)
        rr=m[3]+m[4]*q*np.cos(b); s.p=np.c_[rr*np.cos(a),m[5]*q*np.sin(b),rr*np.sin(a)]
        s.h=np.c_[-np.sin(a),0*a,np.cos(a)]; s.v=np.full(N,m[7]); s.want=s.h.copy(); s.pace=s.v.copy()
        s.al=np.zeros(N); s.wait=np.zeros(N); s.roll=np.zeros(N); s.ph=rng.random(N); s.sa=rng.uniform(0,6.28,N)
        s.cell=1.7*s.sp; s.org=np.array([-7.,-4.,-7.]); s.dim=tuple(int(math.ceil(x/s.cell)) for x in (14,8,14))
        s.start=np.zeros(s.dim[0]*s.dim[1]*s.dim[2]+1,np.int64); s.order=np.zeros(N,np.int64); s.key=np.zeros(N,np.int64)
        s.shark=np.array([99.,0,0]); s.sh=np.array([-1.,0,0]); s.t=0; s.k=0; s.R=1.6
    def step(s,dt=1/60):
        s.t+=dt; s.k+=1
        if s.shark[0]<50: s.shark+=s.sh*0.8*dt
        grid(s.p,s.cell,s.org,*s.dim,s.start,s.order,s.key)
        think(s.p,s.h,s.v,s.want,s.pace,s.al,s.k%6,6,s.cell,s.org,*s.dim,s.start,s.order,s.mill,s.sp,s.shark,s.sh,s.R,0.22,s.sa)
        move(s.p,s.h,s.v,s.want,s.pace,s.al,s.wait,s.roll,s.ph,s.sa,4.0,dt)
    def stats(s):
        from scipy.spatial import cKDTree
        d=cKDTree(s.p).query(s.p,k=2)[0][:,1]/BL
        X=s.p-s.p.mean(0); r=np.hypot(X[:,0],X[:,2])+1e-6
        rot=abs(np.mean((X[:,0]*s.h[:,2]-X[:,2]*s.h[:,0])/r)); pol=np.linalg.norm(s.h.mean(0))
        return dict(nnd=round(float(np.median(d)),2),nn01=round(float(np.percentile(d,1)),2),rot=round(float(rot),2),pol=round(float(pol),2),ext=[round(float(np.percentile(abs(X[:,a]),98)*2),2) for a in range(3)],hole=round(float(np.sqrt(((s.p-s.shark)**2).sum(1)).min()),2) if s.shark[0]<50 else None)
if __name__=='__main__':
    School(500).step()
    for N in (1500,3000,5000,10000):
        for th in (1,2):
            s=School(N,threads=th); [s.step() for _ in range(300)]
            T=[]
            for _ in range(1200): t=time.perf_counter(); s.step(); T.append(time.perf_counter()-t)
            T=np.array(T)*1e3; print(N,'threads',th,'ms p50 %.2f p99 %.2f max %.2f'%(np.median(T),np.percentile(T,99),T.max()),s.stats(),flush=True)
        s.shark[:]=[s.mill[3]+3.5,0,s.mill[3]*.75]; s.sh[:]=[-1,0,0]; mn=9
        for k in range(600):
            s.step(); 
            if k%6==0: mn=min(mn,s.stats()['hole'])
            if k in (200,300,420,599): print('  shark t=%.1f'%(k/60),s.stats(),'alarmed',int((s.al>0).sum()))
        print('  closest to shark centre',mn)
