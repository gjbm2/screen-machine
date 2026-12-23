import numpy as np,time
J=20
def run(M,N,L,steps=1200,dt=1/60):
    rng=np.random.default_rng(1); seg=L/(N-1)
    root=rng.uniform(-1,1,(M,3)); x=root[:,None]+np.arange(N)[None,:,None]*np.array([0,seg,0]); p=x.copy(); v=np.zeros_like(x); t0=time.perf_counter()
    for s in range(steps):
        t=s*dt
        r=root+0.02*np.sin(2*np.pi*.21*t)*np.array([0,1.,0])
        X=x
        u=np.stack([-.05*np.sin(1.9*X[...,0])*np.cos(1.7*X[...,1]),.055*np.cos(1.9*X[...,0])*np.sin(1.7*X[...,1])+.02,.01*np.sin(3*X[...,0]+.3*t)],-1)
        tan=np.zeros_like(x); tan[:,1:]=x[:,1:]-x[:,:-1]; tan[:,0]=tan[:,1]; tan/=np.linalg.norm(tan,axis=-1,keepdims=True)+1e-9
        rel=u-v; al=(rel*tan).sum(-1,keepdims=True)*tan
        v=v+(1-np.exp(-dt/.15))*(rel-al)+(1-np.exp(-dt/.30))*al; v[...,1]-=.004*dt
        p=x+dt*v; p[:,0]=r; d=np.zeros_like(p)
        for i in range(1,N):
            e=p[:,i]-p[:,i-1]; q=p[:,i-1]+e*(seg/(np.linalg.norm(e,axis=-1,keepdims=True)+1e-9)); d[:,i]=q-p[:,i]; p[:,i]=q
        v=(p-x)/dt; v[:,:-1]+=.9*(-d[:,1:])/dt; x=p.copy()
    ms=(time.perf_counter()-t0)/steps*1e3
    return ms,x,v
for M,N,L in((J*4,16,.9),(J*24,12,.7)):
    ms,x,v=run(M,N,L); print(M,N,'%.2f ms/step'%ms,'max speed %.3f m/s'%np.linalg.norm(v,axis=-1).max(),'finite',np.isfinite(x).all(), 'len err',abs(np.linalg.norm(np.diff(x,axis=1),axis=-1).sum(1)/L-1).max())
