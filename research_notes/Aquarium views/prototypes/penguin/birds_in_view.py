import numpy as np
rng=np.random.default_rng(4)
Lz=[.7,1,1.5,2,3,4,6,8]; Lc=[41,35,29,25,19,15,11,9]
def run(N,T=6*3600,dt=.2,v=1.2,W=22,D=14,xc=2.0):
    x=rng.uniform(-W/2,W/2,N);z=rng.uniform(.5,D,N);h=rng.uniform(0,2*np.pi,N);om=np.zeros(N)
    n=int(T/dt);big=np.zeros(n);any_=np.zeros(n,bool)
    for i in range(n):
        om+=-om*dt/4+rng.normal(0,.35*np.sqrt(dt)*.7,N)
        # wall steering
        tx=np.where(x>W/2-1.5,-1,np.where(x<-W/2+1.5,1,0));tz=np.where(z>D-1.5,-1,np.where(z<1.2,1,0))
        near=(tx!=0)|(tz!=0); tgt=np.arctan2(tz,tx); d=(tgt-h+np.pi)%(2*np.pi)-np.pi
        h+=om*dt+np.where(near,np.clip(d,-1,1)*1.2*dt,0)
        x=np.clip(x+v*np.cos(h)*dt,-W/2+.3,W/2-.3);z=np.clip(z+v*np.sin(h)*dt,.45,D-.3)
        vis=np.abs(x-xc)<.56+np.tan(np.radians(28))*np.maximum(z-.37,0)-.1
        L=np.where(vis,np.interp(z,Lz,Lc),0); big[i]=L.max(); any_[i]=vis.any()
    def passes(th):
        s=big>=th; return (s[1:]&~s[:-1]).sum()/(T/60)
    gaps=[];c=0
    for b in big>=25:
        if b: 
            if c: gaps.append(c*dt)
            c=0
        else: c+=1
    print(f'N under water {N}: any bird in view {any_.mean():.0%}; >=19cm {(big>=19).mean():.0%}; >=25cm {(big>=25).mean():.0%} of time, {passes(25):.2f}/min; >=35cm {(big>=35).mean():.1%}, {passes(35):.2f}/min; median wait for >=25cm {np.median(gaps):.0f}s, 90th {np.percentile(gaps,90):.0f}s')

