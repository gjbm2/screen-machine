import sys,numpy as np
from aquarium.service.views import windows
from aquarium.service.world.sim import World
v=windows(); w=World(sys.argv[1],int(sys.argv[2]),[v['devtest-l'],v['devtest-r']]); f,b,a=w.features,w.brain,w.animals
nm=np.array([s['name'] for s in w.cast.species])[w.cast.sp]
for ev in sys.argv[3:]:
    print(ev,w.event(ev)); best={}
    for n in range(120*60):
        w.step()
        if n%30==0:
            for g in f.head_of:
                i=b.groups[g]; c=float(w.school.close[i].min())
                if c<best.get(g,(99,))[0]: best[g]=(c,round(w.t),float(w.windows.shows(a.pos[i],w.terrain).mean()))
    for g,(c,t,s) in best.items(): print(' ',nm[b.groups[g][0]],g,'closest %.2f at %d, shown %.2f'%(c,t,s),np.round(a.home[b.groups[g]].mean(0) if hasattr(a,'home') else b.home[b.groups[g]].mean(0),1))
