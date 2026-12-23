import sys,numpy as np; from rec import *
kind=sys.argv[1]; secs=float(sys.argv[2]); seeds=[int(x) for x in sys.argv[3].split(',')]
from aquarium.service.world import streams
if len(sys.argv)>4: streams.KINDS[kind]['pause']=(streams.KINDS[kind].get('pause',('mill',))[0],float(sys.argv[4]),(30,40))
for sd in seeds:
    w=world(sd)
    for _ in range(60): w.step()
    print(kind,sd,w.event(kind)); p=w.passes[0]; print('route %.1f m stop %s pace %.2f n %d'%(p.route.length,p.route.stop,p.pace,len(p.i)))
    vis=[]
    for n in range(int(secs*60)):
        w.step()
        if not w.passes: print('gone at',w.t); break
        if n%240==0:
            o=order(w,p.i)
            if o: print('t %5.1f n %2d P %.2f M %.2f nnd %.2f r90 %.2f max %.2f hsd %.2f v %.2f whole %.2f room %.2f z %.2f s %.1f..%.1f turn %.2f esc %d mid %s %s'%(o['t'],o['n'],o['P'],o['M'],o['nnd'],o['r90'],o['r100'],o['hsd'],o['v'],groups(w,p.i),o['room'],o['z'],p.s.min(),p.s.max(),o['turn'],o['esc'],np.round(o['mid'],1),'paused' if p.paused else ''))
