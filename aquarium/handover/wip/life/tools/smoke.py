import sys,time,numpy as np,logging; logging.basicConfig(level=20)
from aquarium.service.views import windows
from aquarium.service.world.sim import World
v=windows(); V=[v['devtest-l'],v['devtest-r']]
t=time.time(); w=World(sys.argv[1],int(sys.argv[2]) if len(sys.argv)>2 else 1,V); print('up in',round(time.time()-t,1))
f,b,a=w.features,w.brain,w.animals
for s in w.cast.species:
    if s['controller']=='visitor': continue
    for g in np.unique(w.cast.group[w.cast.slots(s['name'])]):
        i=b.groups[g]; 
        if not a.active[i].any(): continue
        hs=np.unique(f.head_of[g]) if g in f.head_of else []
        print(f"{s['name']:14s} n{len(i):3d} home {np.round(np.median(b.home[i],0),2)} role {f.role[i[0]]} seen {w.windows.shows(a.pos[i],w.terrain).mean():.2f}", [(f.c.kind[h],round(f.c.R[h],2),np.round(f.c.top[h],2).tolist(),int(f.side[h])) for h in hs], 'meals',(len(f.meals[g]['head']),len(np.unique(f.meals[g]['head'])),round(f.meals[g]['seen'].mean(),2)) if g in f.meals else '', 'looks',len(f.looks.get(g,())) ,'beds',len(f.beds.get(g,())))
print([ (f.c.kind[u[0]],np.round(f.c.at[u],2).tolist()) for u in f.used])
if len(sys.argv)>3:
    t=time.thread_time()
    for n in range(int(sys.argv[3])*60): w.step()
    print('ms a step',1000*(time.thread_time()-t)/(int(sys.argv[3])*60))
