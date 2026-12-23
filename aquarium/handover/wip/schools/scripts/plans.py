"""plans.py draws surface sets [scene dir]"""
import sys,time,collections,numpy as np
from pathlib import Path
from aquarium.service import config,views
from aquarium.service.world.sim import World
from aquarium.service.world.terrain import Terrain
from aquarium.service.world.streams import KINDS,planning,worth,Route
v=views.windows(); sets={'both':[v['devtest-l'],v['devtest-r']],'l':[v['devtest-l']],'r':[v['devtest-r']],'default':None}
N=int(sys.argv[1]); ter=Terrain.load(Path(sys.argv[4]) if len(sys.argv)>4 else config.built_scene())
if sys.argv[2]!='-': ter.surface_y=float(sys.argv[2])
print('surface',ter.surface_y)
for name in sys.argv[3].split(','):
    vs=sets[name]; vs=vs and [{k:q[k] for k in ('eye','ll','lr','ul')} for q in vs]
    w=World('',1,vs,terrain=ter); rng=np.random.default_rng(3); print('==',name)
    for kind,k in KINDS.items():
        mood,ch,_=k.get('pause',(None,0,0)); size=float(w.animals.L[w.cast.slots(k['species'])].max())
        for m in ([mood] if ch==1 else [None,mood] if ch else [None]):
            ok=[];why=collections.Counter();pc=[];z=[];room=[]
            for _ in range(N):
                g=planning(rng,kind,w.terrain,w.windows,size,m,None,None,False)
                try:
                    while True: t=time.thread_time(); next(g); pc.append(time.thread_time()-t)
                except StopIteration as d:
                    if isinstance(d.value,Route):
                        ok.append(worth(d.value,w.terrain,w.windows)); room.append(d.value.room); q=d.value.p; vis=w.windows.shows(q[::4],w.terrain); z+=list(-q[::4][vis,2])
                    else: why[d.value]+=1
            print('%-12s %-6s %3d%% found, worth %s, room %.2f, seen at z %s; %.0f ms a draw, piece p99 %.1f most %.1f; %s'%(kind,m,100*len(ok)/N,np.round(np.percentile(ok,[10,50,90]),1) if ok else None,np.mean(room or [0]),np.round(np.percentile(z or [0],[10,50,90]),1),1e3*sum(pc)/N,*(1e3*np.percentile(pc,[99,100])),dict(why)),flush=True)
