import glob,os,pickle,sys,numpy as np
from numba import njit
from scipy.spatial import cKDTree
D=os.path.dirname(os.path.abspath(__file__))
f=sorted(glob.glob(D+"/scan_*.pkl"),key=os.path.getmtime)[-1]; s=pickle.load(open(f,"rb"))[0]
p,h,L=[np.asarray(x,float) for x in (s.p,s.h,s.L)]; N=len(p)
_,J=cKDTree(p).query(p,13); J=J[:,1:]
@njit
def relax(p,h,L,J,slot,rounds,beside,clear,gain,nb,keep,other):
    for r in range(rounds):
        for i in range(len(p)):
            ux,uy,uz=slot[i]; ex=ey=ez=0.; R=clear*L[i]
            for m in range(-1,nb):
                j=i if m<0 else J[i,m]
                dx,dy,dz=ux+p[i,0]-p[j,0],uy+p[i,1]-p[j,1],uz+p[i,2]-p[j,2]
                for e in range(1 if m<0 else 2):
                    if e: dx,dy,dz=dx-slot[j,0],dy-slot[j,1],dz-slot[j,2]
                    a=keep*(dx*h[i,0]+dy*h[i,1]+dz*h[i,2]); dx,dy,dz=dx-a*h[i,0],dy-a*h[i,1],dz-a*h[i,2]
                    d=np.sqrt(dx*dx+dy*dy+dz*dz)+1e-4
                    if d<R:
                        q=(1-d/R)/d*(other if e else 1.); ex+=q*dx; ey+=q*dy; ez+=q*dz
            g=gain*L[i]; ux+=g*ex; uy+=g*ey; uz+=g*ez
            q=min(beside*L[i]/(np.sqrt(ux*ux+uy*uy+uz*uz)+1e-6),1.); slot[i]=(ux*q,uy*q,uz*q)
def judge(slot):
    P=np.r_[p,p+slot];H=np.r_[h,h];LL=np.r_[L,L]; i=np.random.default_rng(0).choice(N,1500,False)+N
    d,j=cKDTree(P).query(P[i],14); out=np.full(len(i),9.)
    for m in range(1,14):
        for a in np.linspace(-.42,.42,7):
            for b in np.linspace(-.42,.42,7):
                q=P[i]+H[i]*(a*LL[i])[:,None]; r=P[j[:,m]]+H[j[:,m]]*(b*LL[j[:,m]])[:,None]
                w=.06*(np.sqrt(1-(a/.46)**2)+np.sqrt(1-(b/.46)**2))*LL[i]
                out=np.minimum(out,(np.linalg.norm(q-r,axis=1)-w)/LL[i])
    return "touching %.3f, median gap %.3f L, nearest middle %.3f L, off %.2f"%((out<0).mean(),np.median(out),np.median(d[:,1]/LL[i]),np.median(np.linalg.norm(slot,axis=1)/L))
rng=np.random.default_rng(1); q=rng.normal(size=(N,3)); z=q/np.linalg.norm(q,axis=1)[:,None]*(.4*L[:,None])
print("random .4:",judge(z)); print("as kept:",judge(np.asarray(s.place,float)))
i=np.arange(N); 
for b,c,g,nb,keep,o in ((.7,.4,.1,7,.667,1),(.7,.4,.03,7,.667,1),(.7,.3,.05,7,.667,1),(.7,.25,.05,7,.667,1),(.7,.25,.05,12,.667,1),(.7,.2,.05,12,.8,1),(.6,.25,.05,7,.8,1),(.6,.3,.05,7,.8,.6),(.5,.25,.05,7,.8,1)):
    t=z.copy(); relax(p,h,L,J,t,25,b,c,g,nb,keep,o); print(b,c,g,nb,keep,o,judge(t))
