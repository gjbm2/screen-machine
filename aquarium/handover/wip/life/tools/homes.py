"""homes.py <scene> <seed>...: which group lives by which coral, how much of it is seen, how far from the nearest anemone"""
import sys,numpy as np
from aquarium.service.views import windows
from aquarium.service.world.sim import World
v=windows()
for seed in sys.argv[2:]:
    w=World(sys.argv[1],int(seed),[v['devtest-l'],v['devtest-r']]); f,b,a,e=w.features,w.brain,w.animals,w.anemones
    for s in w.cast.species:
        for g in np.unique(w.cast.group[w.cast.slots(s['name'])]):
            i=b.groups[g]
            if not a.active[i].any(): continue
            hs=np.unique(f.head_of[g]) if g in f.head_of else []
            p=b.places[g] if g in b.places else b.home[i]; near=(np.linalg.norm(p[:,None]-e.foot,axis=-1)-e.R).min() if e.n else 9
            print(seed,f"{s['name']:14s} n{len(i):3d} role {f.role[i[0]]} middle {np.round(np.median(b.home[i],0),1)} seen {w.windows.shows(a.pos[i],w.terrain).mean():.2f} anemone {near:.2f} m",[f"{f.c.kind[h]} R{f.c.R[h]:.2f}" for h in hs],len(f.beds.get(g,())),flush=True)
