"""The world part without an engine. python rehearse.py same TREE SCENE SECONDS: a hash of all messages (two trees, one scene without boat.json: must be equal).
python rehearse.py visit TREE SCENE: one whole visit of the boat (SCENE holds boat.json)."""
import sys,hashlib,time
from pathlib import Path
what,tree,scene=sys.argv[1:4]; sys.path.insert(0,str(Path(tree).resolve()))
import numpy as np
from aquarium.service import views
from aquarium.service.world.sim import World
v=views.windows(); v=[v[k] for k in ('devtest-l','devtest-r')]; w=World(scene,3,v); t0=time.time()
if what=='same':
    h=hashlib.sha256(np.concatenate([w.cast.roster()]).tobytes())
    for i in range(int(float(sys.argv[4])*60)): w.step(); h.update(w.message(i,w.t))
    print(tree.split('/')[-1],h.hexdigest()[:24],'%.0f s'%(time.time()-t0)); sys.exit()
from aquarium.service.world import boat as B
for i in range(600): w.step()
print('asked:',w.event('boat')); b=w.boat; last=-1; bolts=0; worst=9; near=[]; room=9; ms=[]
names=('away','coming','lying','leaving')
while b.state or last<0:
    t=time.perf_counter(); w.step(); m=w.message(1,w.t); ms.append(time.perf_counter()-t); a=w.animals
    if b.state!=last: print('%6.1f s  %-8s x %.2f z %.2f v %.2f'%(w.t,names[b.state],b.pos[0],b.pos[2],b.v)); last=b.state
    if b.state==B.AWAY: break
    if b.state==B.LYING and b.until-w.t>30: b.until=w.t+30
    if w.tick%30==0:
        g=b.off(a.pos[a.active]); d=np.sqrt((g**2).sum(1)); near.append((d<1.5).sum()); worst=min(worst,d.min())
        x=np.linspace(-2.8,2.8,40); from aquarium.service import protocol as P
        room=min(room,float(w.terrain.sample(b.pos-[0,B.KEEL_M,0]+x[:,None]*P.heading(b.yaw,0.0))[0].min()))
    if b.state==B.LEAVING: bolts=max(bolts,int((a.alarm[a.active]>0.5).sum()))
print('left after %.0f s; fish within 1.5 m: up to %d; nearest to the keel line %.2f m; room under the keel %.2f m; alarmed at the start %d; a tick %.2f ms (99%% %.2f)'%(w.t,max(near),worst,room,bolts,1000*np.mean(ms),1000*np.percentile(ms,99)))
print(w.report()['on'],w.report()['events'])
