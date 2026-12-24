import re, numpy as np
c={k:float(v) for k,v in re.findall(r'(\w+)\s*=\s*([-\d.eE+]+)\s*;?', open('coef.m').read())}
print(sorted(k for k in c if k.startswith('w') or 'a0' in k), len(c))
n=256; ph=np.arange(n)/n; w=2*np.pi*ph
f=lambda ax,e: c[f'a0{ax}{e}']+sum(c[f'a{k}{ax}{e}']*np.cos(k*w)+c[f'b{k}{ax}{e}']*np.sin(k*w) for k in range(1,9))
tip=np.stack([f(a,'') for a in 'zyx'],1); el=np.stack([f(a,'e') for a in 'zyx'],1)   # out, up, aft
d=tip-el; L=np.linalg.norm(d,axis=1); d/=L[:,None]
print('len',L.min(),L.max())
st=lambda x: x*x*(3-2*x)
t=ph*4.2
tw=np.where(t<.84,-72.4,np.where(t<1.75,-72.4+100.3*st(np.clip((t-.84)/.91,0,1)),np.where(t<3.612,27.9,27.9-100.3*st(np.clip((t-3.612)/.588,0,1)))))
def fit(y,K):
    A=np.concatenate([np.ones((n,1))]+[np.stack([np.cos(k*w),np.sin(k*w)],1) for k in range(1,K+1)],1)
    q,*_=np.linalg.lstsq(A,y,rcond=None); return q,A@q
for K in (2,3,4):
    q,r=fit(d,K); r=r/np.linalg.norm(r,axis=1)[:,None]
    print(K,'dir err deg max/mean',np.degrees(np.arccos((r*d).sum(1).clip(-1,1))).max().round(1),np.degrees(np.arccos((r*d).sum(1).clip(-1,1))).mean().round(1))
q,_=fit(d,4); print('DIR',np.round(q,3).tolist())
q,r=fit(el/305,2); print('ELBOW',np.round(q,3).tolist(),abs(r-el/305).max())
for i in range(0,256,20): print(round(ph[i],2),d[i].round(2),tw[i].round(0))
