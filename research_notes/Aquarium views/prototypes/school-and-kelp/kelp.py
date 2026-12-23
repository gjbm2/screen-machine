"""Node model of giant kelp fronds after Strong-Wright & Taylor 2024 / Utter & Denny 1996: tension-only elastic, drag, buoyancy, added mass."""
import numpy as np, math, time
from numba import njit
@njit(cache=True,fastmath=True)
def step(x,v,l0,AB,AS,buoy,me,t,dt,sub,A,om,k,cur,depth,Vol):
    F=x.shape[0]; n=x.shape[1]; h=dt/sub; rho=1025.
    for s in range(sub):
        t+=h
        for f in range(F):
            for i in range(n-1,0,-1):
                th=k*x[f,i,0]-om*t; dc=0.35+0.65*min(max(x[f,i,1]/depth,0),1); w=x[f,i,1]/depth
                ux=A*om*math.cos(th)*(0.75+0.25*w)+cur*dc; uy=A*om*math.sin(th)*0.8*w; uz=0.25*cur*dc
                ax=A*om*om*math.sin(th)*(0.75+0.25*w)
                rx=ux-v[f,i,0]; ry=uy-v[f,i,1]; rz=uz-v[f,i,2]; q=math.sqrt(rx*rx+ry*ry+rz*rz)
                # blades line up with the flow; the stipe adds a little. 0.0148 is the drag coefficient of a streamlined blade bundle
                d=0.5*rho*(0.0148*AB[f,i]+1.0*AS[f,i])*q
                fx=d*rx+rho*Vol[f,i]*ax*4; fy=d*ry+buoy[f,i]; fz=d*rz
                for j in (i-1,i+1):
                    if j>=n: continue
                    dx=x[f,j,0]-x[f,i,0]; dy=x[f,j,1]-x[f,i,1]; dz=x[f,j,2]-x[f,i,2]; l=math.sqrt(dx*dx+dy*dy+dz*dz)+1e-9; L=l0[f,min(i,j)]
                    if l>L:
                        T=1.91e7*((l-L)/L)**1.41*4.1e-5
                        rv=((v[f,j,0]-v[f,i,0])*dx+(v[f,j,1]-v[f,i,1])*dy+(v[f,j,2]-v[f,i,2])*dz)/l; T+=6*rv
                        fx+=T*dx/l; fy+=T*dy/l; fz+=T*dz/l
                for a,g in ((0,fx),(1,fy),(2,fz)): v[f,i,a]+=h*g/me[f,i]
            for i in range(1,n):
                for a in range(3): x[f,i,a]+=h*v[f,i,a]
                top=depth+0.27*0.8*math.sin(k*x[f,i,0]-om*t)
                if x[f,i,1]>top: x[f,i,1]=top; v[f,i,1]=min(v[f,i,1],0)
    return t
def make(F,n=13,depth=7.,seed=0):
    r=np.random.default_rng(seed); L=r.uniform(5,14,F); l0=np.repeat((L/(n-1))[:,None],n-1,1)
    x=np.zeros((F,n,3)); b=r.uniform(-8,8,(F//10+1,2)).repeat(10,0)[:F]; x[:,:,0]=b[:,:1]; x[:,:,2]=b[:,1:]
    s=np.arange(n)[None]*l0[:,:1]; x[:,:,1]=np.minimum(s,depth); x[:,:,0]+=np.maximum(s-depth,0)
    f=np.linspace(0,1,n)[None]; share=np.where(f>0.75,3.0,0.7); share/=share.sum(1)[:,None]
    AB=3.0*L[:,None]/12*share; AS=l0[:,:1]*0.008*np.ones((1,n)); Vol=AB/2*0.001+l0[:,:1]*4.1e-5
    buoy=Vol*0+0.25*l0[:,:1]*np.where(f>0.75,2.,1.); me=Vol*1025*4+0.05
    return x,np.zeros_like(x),l0,AB,AS,buoy,me,Vol
if __name__=='__main__':
    for F in (200,400,1000):
        s=make(F); x,v,l0,AB,AS,B,me,V=s; t=0.; om=2*math.pi/7.2; k=2*math.pi/46
        t=step(*s[:7],t,1/60,4,.27,om,k,.075,7.,V)
        for _ in range(60*60): t=step(x,v,l0,AB,AS,B,me,t,1/60,4,.27,om,k,.075,7.,V)
        T=[];H=[]
        for _ in range(60*15):
            a=time.perf_counter(); t=step(x,v,l0,AB,AS,B,me,t,1/60,4,.27,om,k,.075,7.,V); T.append(time.perf_counter()-a); H.append(x.copy())
        H=np.array(H); sw=(H[:,:,:,0].max(0)-H[:,:,:,0].min(0)); y=H[-1,:,:,1]
        print(F,'fronds x13 nodes, ms p50 %.2f p99 %.2f'%(np.median(T)*1e3,np.percentile(T,99)*1e3),'finite',np.isfinite(x).all())
        i=np.argmax(l0[:,0]); print(' longest',l0[i,0]*12,'heights',y[i].round(1),'sway',sw[i].round(2),'max stretch',(np.linalg.norm(np.diff(H[-1],axis=1),axis=2)/l0).max().round(3))
        spd=np.abs(np.diff(H[:,:,:,0],axis=0)).max()*60; print(' peak node speed %.2f m/s, mean sway by node'%spd,sw.mean(0).round(2))
