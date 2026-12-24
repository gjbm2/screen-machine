"""how long each window shows how many of a visit, on the new reef: seen.py seed kind:count ..."""
import sys,numpy as np,time
from plans import TWO
from aquarium.service import config
from aquarium.service.world.sim import World
from aquarium.service.world.window import Windows
one=[Windows([v]) for v in TWO]
for j,arg in enumerate(sys.argv[2:]):
    kind,count=arg.split(':'); count=int(count) or None
    w=World(config.built_scene(),int(sys.argv[1])+j,TWO); w.programme.next=dict.fromkeys(w.programme.next,1e9); a=w.animals
    p=w.programme._visit(kind,count=count)
    if not p: print(kind,'no way'); continue
    rows=[]
    while w.passes:
        w.step()
        if w.tick%60==0:
            q=a.pos[p.i[a.active[p.i]]]; rows.append([o.shows(q,w.terrain).sum() for o in one])
    r=np.array(rows); n=len(p.i)
    print(kind,n,'on for %d s; left: most %d, %d s with a quarter of them or 100; right: most %d, %d s'%(len(r),r[:,0].max(),(r[:,0]>=min(100,n/4)).sum(),r[:,1].max(),(r[:,1]>=min(100,n/4)).sum()),flush=True)
