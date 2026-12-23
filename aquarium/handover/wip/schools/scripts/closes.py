import sys,math,numpy as np
import aquarium.service.tests.test_world as T
from aquarium.service.world.sim import World
f=T.flat; g=getattr(f,'__wrapped__',None) or f.__pytest_wrapped__.obj; ter=g()
for sd in map(int,sys.argv[2:]):
    w=World('',sd,terrain=ter); w.programme.next={k:1e9 for k in w.programme.next}; w.programme._visit('fusiliers'); p,a=w.passes[0],w.animals
    [w.step() for _ in range(540)]; k=p.i[a.active[p.i]]; sp=lambda:np.percentile(np.linalg.norm(a.pos[k]-np.median(a.pos[k],axis=0),axis=1),90)
    from scipy.spatial import cKDTree
    nn=lambda:np.median(cKDTree(a.pos[k]).query(a.pos[k],k=2)[0][:,1]/a.L[k])
    b,nb=sp(),nn(); s=w.cast.slots('reef_shark')[0]; a.place(np.array([s]),np.median(a.pos[k],axis=0)-[3.5,0,0],math.pi/2,.8); a.steered[s],a.pace[s]=True,.8
    if sys.argv[1]=='0': a.active[s]=False
    [w.step() for _ in range(540)]; a.active[s]=False; wide=sp(); r=[]
    for n in range(20):
        [w.step() for _ in range(60)]; k=k[a.active[k]]
        if len(k)>5: r.append(sp()/b)
    print(sd,len(p.i),'mood',p.mood,'before %.2f nn %.2f'%(b,nb),'with shark %.2f'%(wide/b),'then',np.round(r,1),'left',len(k),flush=True)
