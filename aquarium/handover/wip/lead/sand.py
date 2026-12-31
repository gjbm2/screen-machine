"""share of each window that shows open sand: rays against the built reef's distance grid (rough: corals are in it at 12 cm)"""
import numpy as np, pathlib
from aquarium.service import views
from aquarium.service.world.terrain import Terrain
T=Terrain.load(pathlib.Path('/mnt/c/Users/Greg/sm-aquarium/scene'))
def share(w,n=(160,90)):
    e,ll,lr,ul=(np.array(w[k]) for k in('eye','ll','lr','ul'))
    u,v=np.meshgrid((np.arange(n[0])+.5)/n[0],(np.arange(n[1])+.5)/n[1]); u,v=u.ravel()[:,None],v.ravel()[:,None]
    p=ll+u*(lr-ll)+v*(ul-ll); d=p-e; d/=np.linalg.norm(d,axis=1)[:,None]; p=p.copy()
    live=np.ones(len(p),bool); hit=np.zeros(len(p),bool)
    for _ in range(160):
        s=T.distance(p[live]); i=np.flatnonzero(live); done=s<0.03; hit[i[done]]=True; live[i[done]]=False
        p[live]+=d[live]*np.clip(s[~done],0.02,0.6)[:,None]
        live&=(p[:,2]>-14)&(p[:,1]<3)
        if not live.any(): break
    _,nn=T.sample(p); sand=hit&(p[:,1]<-1.2+0.16)&(nn[:,1]>0.8)
    return 100*sand.mean(), 100*(sand&(p[:,2]>-6)).mean()
S=1.6
def win(cx,eye,cy=0): return {'eye':eye,'ll':[cx-1.6,cy-.9,0],'lr':[cx+1.6,cy-.9,0],'ul':[cx-1.6,cy+.9,0]}
print('the old single centred window: sand %.1f%% (within 6 m %.1f%%)'%share(win(0,[0,-.3,2.9])))
w=views.windows()
for k in('devtest-l','devtest-r'):
    print(k,'now: %.1f%% (%.1f%%)'%share(w[k]))
    for dy,l in((0.25,'viewpoint 0.3 m higher'),):
        x=dict(w[k]); x['eye']=[x['eye'][0],x['eye'][1]+dy,x['eye'][2]]; print('   ',l,'%.1f%% (%.1f%%)'%share(x))
print('one window slid along the reef, same eye offset as straight on:')
for cx in np.arange(-6,6.1,1): print('  x %+.0f  %.1f%% (%.1f%%)'%((cx,)+share(win(cx,[cx,-.45,3.1]))))
