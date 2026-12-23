"""tail_swing.py ROOT SEED SECS (SM_DEPLOYMENT=<id> PYTHONPATH=<repo>): how far the tail tip is seen to swing, in body lengths, as the shader of the running engine draws it
(fish_move.hlsl, wire version 1: 0.1 amp sin + 0.35 bend at the tail, both cut at 1 on the wire). Side to side within each second."""
import sys; sys.path.insert(0,sys.argv[1])
import numpy as np
from aquarium.service import config
from aquarium.service.world.sim import World
w=World(config.built_scene(),int(sys.argv[2])); a=w.animals
for i in range(600): w.step()
n=int(float(sys.argv[3])*60); beat=np.zeros((n,a.n),np.float32); bend=beat.copy(); on=np.zeros((n,a.n),bool); full=on.copy()
env=np.array([(lambda h:sum(h) if h else 0)(s['wave'].get('half_amp')) for s in w.cast.species])[w.cast.sp]
for i in range(n):
    w.step(); beat[i]=env*np.minimum(a.amp,1)*np.sin(2*np.pi*(a.phase-1.075)); bend[i]=0.35*np.clip(a.bend,-1,1); full[i]=np.abs(a.bend)>=1; on[i]=a.active
T=60; f=lambda x:np.ptp(x[:n//T*T].reshape(n//T,T,-1),axis=1); m=on[:n//T*T].reshape(n//T,T,-1).all(1); B,A=f(beat),f(beat+bend)
print(f"{'':15s} tail beat alone, L: median  p90 | beat and bend: median  p90 | seconds with over 0.05 L | time with bend at its limit")
for s in w.cast.species:
    j=slice(w.cast.first[s['id']],w.cast.first[s['id']]+s['count']); k=m[:,j]
    if k.any(): b,q=B[:,j][k],A[:,j][k]; print(f"{s['name']:15s} {np.median(b):.3f} {np.percentile(b,90):.3f} | {np.median(q):.3f} {np.percentile(q,90):.3f} | {100*(q>.05).mean():3.0f}% | {100*full[:,j][on[:,j]].mean():3.0f}%")
