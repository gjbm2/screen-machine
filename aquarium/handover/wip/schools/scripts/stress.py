"""every size, both kinds, hunters going through; and the old windows of the run that crashed"""
import sys,math,numpy as np
from aquarium.service import config
from aquarium.service.world.sim import World
from aquarium.service.world.shoal import Shoal
OLD=[{"eye": [-1.736, -0.558, 3.45], "ll": [-4.784, -0.964, 0.0], "lr": [-1.584, -0.964, 0.0], "ul": [-4.784, 0.836, 0.0]},{"eye": [1.448, -0.494, 3.45], "ll": [1.584, -0.836, 0.0], "lr": [4.784, -0.836, 0.0], "ul": [1.584, 0.964, 0.0]}]
for sd,(kind,n) in enumerate([('river',1000),('far school',600),('river',130),('far school',1000),('river',450)]):
    w=World(config.built_scene(),sd,OLD); w.programme.next={k:1e9 for k in w.programme.next}; a=w.animals
    p=w.programme._visit(kind,count=n); p.stay=min(p.stay,25); big=np.r_[w.cast.slots('reef_shark'),w.cast.slots('trevally')[:6]]; t=0
    print(kind,n,flush=True)
    while w.passes and w.t<p.due+30:
        if w.tick%480==470 and len(p.live)>10:
            c=np.median(p.p[p.live],axis=0); j=big[t%len(big)]; t+=1
            a.place(np.array([j]),c+[-2.5,0,0],math.pi/2,2.0); a.steered[j],a.pace[j]=True,2.0; w.school.menace[j]=1
        w.step()
        d=w.programme; 
        for k in ('p','v','s'): assert np.isfinite(getattr(p,k)).all(),(k,w.t)
        if p.route.length*0+w.tick%60==0: assert a.active[p.i].sum()==len(p.live)==len(np.unique(p.live)),(a.active[p.i].sum(),len(p.live))
    print('  over at %.0f of %.0f'%(w.t,p.due),'left',a.active[p.i].sum(),flush=True)
print('clean')
