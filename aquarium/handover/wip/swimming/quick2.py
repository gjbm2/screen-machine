"""quick2.py ROOT SURF SECS: the reef with its surface at SURF: who comes near it, who touches, who is trapped; by day, dusk and night"""
import sys,os,collections; R=sys.argv[1]; sys.path.insert(0,R)
import numpy as np
from aquarium.tools.common import workspace
from aquarium.service import protocol as P
from aquarium.service.world import terrain
from aquarium.service.world.sim import World
S=float(sys.argv[2]); T=terrain.Terrain.load(workspace()/"scene"); T.surface_y=S
w=World("",11,terrain=T); a=w.animals; B=np.array([.47,.25,0,-.25,-.45]); name=np.array([s['name'] for s in w.cast.species])[w.cast.sp]
print('visits', {e:w.event(e) for e in ('shark','fusiliers','surgeonfish','trevally','eagle_ray','startle')},flush=True)
top=collections.defaultdict(lambda:-9.); touch=collections.Counter(); thin=collections.Counter(); hop=0; pos=a.pos.copy(); act=a.active.copy(); n=int(float(sys.argv[3])*60); beds=None
for t in range(n):
    if t==n//4: w.set_night(1.0)
    if t==n*3//4: beds=(a.pos.copy(),a.asleep.copy()); w.set_night(0.0)
    w.step(); on=np.flatnonzero(a.active)
    q=a.pos[on,None]+B[:,None]*(a.L[on,None]*P.heading(a.yaw[on],a.pitch[on]))[:,None]; d=T.sample(q)[0].min(1); y=q[...,1].max(1)
    hop=max(hop,(np.linalg.norm(a.pos-pos,axis=1)*(a.active&act)).max()); pos=a.pos.copy(); act=a.active.copy()
    for s in np.unique(name[on]): top[s]=max(top[s],y[name[on]==s].max())
    touch.update(name[on[d<0]].tolist())
    if t%30==0:                       # squeezed between rock and surface
        up=T.distance(a.pos[on]-[0,.5,0]); k=(a.pos[on,1]>S-.5)&(up<0); thin.update(name[on[k]].tolist())
print('surface',S,'highest by species',{k:round(float(v),2) for k,v in top.items()}); print('through it:',[k for k,v in top.items() if v>=S],'touch rock',dict(touch),'largest hop %.3f'%hop)
print('half-seconds in the thin layer over rock',dict(thin)); p,s=beds
print('asleep before dawn',int(s.sum()),'of',int(a.active.sum()),'highest bed %.2f'%p[s][:,1].max(),'beds within 0.5 m of the surface',int((p[s][:,1]>S-.5).sum()))
