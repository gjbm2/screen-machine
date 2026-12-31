"""swellcheck.py SEED SWELL SECONDS: does anything touch rock, glass or the surface, or move over 6 cm in a tick; what the swell does to the water. Visits and a fright included."""
import sys, logging, collections, time
from pathlib import Path
P=Path(__file__).resolve().parent; sys.path.insert(0,str(P/"tree")); logging.disable(logging.CRITICAL)
import numpy as np
from aquarium.service import protocol as Pr
from aquarium.service.views import windows
from aquarium.service.world.sim import World
seed,swell,secs=int(sys.argv[1]),float(sys.argv[2]),int(sys.argv[3])
v=windows(); w=World(P/"scene_new",seed,[v["devtest-l"],v["devtest-r"]]); w.water.swell=swell; a=w.animals
B=np.array([.47,.25,0,-.25,-.45]); name=np.array([s["name"] for s in w.cast.species])[w.cast.sp]
rock,over,jump=collections.Counter(),collections.Counter(),collections.Counter(); most=(0,); deep=0; pos,act=a.pos.copy(),a.active.copy(); high=[]; k=[]
plan={30:"fusiliers",60:"shark",110:"trevally",160:"eagle_ray",200:"fusiliers",240:"shark"}; t0=time.process_time()
for n in range(secs*60):
    if n%60==0 and n//60 in plan:
        try: w.event(plan[n//60])
        except Exception as e: print("event",e)
    if n==1: pos,act=a.pos.copy(),a.active.copy()
    w.step(); on=np.flatnonzero(a.active)
    q=a.pos[on,None]+B[:,None]*(a.L[on,None]*Pr.heading(a.yaw[on],a.pitch[on]))[:,None]; d=w.terrain.sample(q)[0].min(1); y=q[...,1].max(1)
    for i,x in zip(on[d<0],d[d<0]): rock[name[i]]+=1; deep=min(deep,x)
    for i in on[y>=w.terrain.surface_y]: over[name[i]]+=1
    h=np.linalg.norm(a.pos-pos,axis=1)*(a.active&act&~a.teleported); j=int(h.argmax())
    if n and h[j]>most[0]: most=(round(float(h[j]),4),name[j],a.pos[j].round(2).tolist(),round(w.t,1))
    if n:
        for i in np.flatnonzero(h>.06): jump[name[i]]+=1
    pos,act=a.pos.copy(),a.active.copy(); high.append(w.water.height)
    if n%10==0: k.append(np.abs(a.bends.K[on]).max())
    if n%600==0: w.message(n,w.t); 
print(f"seed {seed}, swell x{swell}, {secs} s, surface {w.terrain.surface_y}, {int(a.active.sum())} active: water swings {np.mean(high):.2f} m either way, {max(high):.2f} at most")
print("  in rock (fish-ticks)",dict(rock),f"deepest {1000*deep:.1f} mm; through the surface",dict(over),"; over 6 cm a tick",dict(jump),"; largest move",most,f"; curvature up to {max(k):.1f}; {1000*(time.process_time()-t0)/(secs*60):.1f} ms a tick with this check")
sys.exit(bool(rock or over or jump))
