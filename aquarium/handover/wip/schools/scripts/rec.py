"""rec.record(world, ids, secs, hz): positions of everybody; numbers of a school."""
import numpy as np
from scipy.spatial import cKDTree
from aquarium.service import config
from aquarium.service.world.sim import World
from aquarium.service.protocol import heading
from aquarium.service.world.animals import wrap
import json
from aquarium.service import views
VIEWS=[{k:q[k] for k in ('eye','ll','lr','ul')} for n,q in views.windows().items() if 'devtest' in n]
def world(seed=1, quiet=True, terrain=None, cruise=True):
    w=World(config.built_scene(),seed,VIEWS,terrain=terrain)
    if cruise:
        for n,v in dict(fusilier=2.3,trevally=1.2,reef_shark=.45).items(): w.cast.by_name[n]['cruise']=v
    if quiet: w.programme.next={k:1e9 for k in w.programme.next}
    return w
def order(w,k):
    a=w.animals; k=k[a.active[k]]
    if len(k)<4: return None
    c=a.pos[k]; m=np.median(c,0); o=c-m; r=np.hypot(o[:,0],o[:,2])+1e-6; h=np.c_[np.sin(a.yaw[k]),-np.cos(a.yaw[k])]
    M=(o[:,0]*h[:,1]-o[:,2]*h[:,0])/r
    nd=cKDTree(c).query(c,k=2)[0][:,1]/a.L[k]
    return dict(t=w.t,n=len(k),P=np.hypot(*h.mean(0)),M=abs(M.mean()),nnd=np.median(nd),r90=np.percentile(np.linalg.norm(o,axis=1),90),r100=np.linalg.norm(o,axis=1).max(),hsd=c[:,1].std(),v=(a.v[k]/a.L[k]).mean(),mid=m,
      esc=int((a.state[k]==2).sum()),alarm=a.alarm[k].mean(),room=w.terrain.sample(c)[0].min(),z=c[:,2].max(),turn=np.abs(a.rate[k]).mean())
def groups(w,k):
    """fish in the largest piece, linked within 5 lengths"""
    a=w.animals;k=k[a.active[k]]; from scipy.sparse.csgraph import connected_components; from scipy.sparse import coo_matrix
    pr=cKDTree(a.pos[k]).query_pairs(5*np.median(a.L[k]),output_type='ndarray'); g=connected_components(coo_matrix((np.ones(len(pr)),pr.T),shape=(len(k),)*2))[1]
    return np.bincount(g).max()/len(k)
