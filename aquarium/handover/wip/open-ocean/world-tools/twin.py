"""Do the second fish keep clear? The kept schools of the scan: how near any two of the drawn fish are, as spindles; how fast a free place wanders."""
import glob,os,pickle,numpy as np,trial
from scipy.spatial import cKDTree
def clear(p,h,L,n=4000):
    T=cKDTree(p); i=np.random.default_rng(0).choice(len(p),n,False); d,j=T.query(p[i],12); out=np.full(n,9.)
    for m in range(1,12):
        for a in np.linspace(-.42,.42,7):
            for b in np.linspace(-.42,.42,7):
                q=p[i]+h[i]*(a*L[i])[:,None]; r=p[j[:,m]]+h[j[:,m]]*(b*L[j[:,m]])[:,None]
                w=.06*(np.sqrt(1-(a/.46)**2)+np.sqrt(1-(b/.46)**2))*L[i]       # mean half width of both
                out=np.minimum(out,(np.linalg.norm(q-r,axis=1)-w)/L[i])
    return out
for f in sorted(glob.glob(os.path.dirname(os.path.abspath(__file__))+"/scan_*.pkl"),key=os.path.getmtime)[-3:]:
    s=pickle.load(open(f,"rb"))[0]
    if not hasattr(s,"place"): continue
    p,h,L=[np.asarray(x,float) for x in (s.p,s.h,s.L)]; P=np.r_[p,p+s.place];H=np.r_[h,h];LL=np.r_[L,L]
    e=np.array([-1.0,-.1,1.0]); a,b=clear(p,h,L),clear(P,H,LL)
    print("one: touching %.4f within .05 L %.3f | two: touching %.4f within .05 L %.3f | nearest %.2f and %.2f L | sight lines meeting none %.3f and %.3f | place off %.2f L"%((a<0).mean(),(a<.05).mean(),(b<0).mean(),(b<.05).mean(),
      np.median(cKDTree(p).query(p,2)[0][:,1]/L),np.median(cKDTree(P).query(P,2)[0][:,1]/LL),trial.through(p,h,L,e),trial.through(P,H,LL,e),np.median(np.linalg.norm(s.place,axis=1)/L)),flush=True)
