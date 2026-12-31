"""One visit of the boat as the service would send it, for engine.py. python engine_record.py SCENE OUT.pkl [none | right | stop=X side=-1 lie=SECONDS]     (SCENE holds
boat.json; none: 40 s without a boat; right: it stops in the right window (devtest-r), not in the left one; stop: m from the middle, side: the way it leaves, lie: how long it lies first)
Kept: 4 s of it lying there, its start and its way out, 14 s after it is gone. The long glide in is left out."""
import sys,pickle
from pathlib import Path
import numpy as np
from aquarium.service import protocol as P, views
from aquarium.service.world import settled
from aquarium.service.world.runner import WorldRunner
from aquarium.service.world.sim import World
if __name__=='__main__':
    scene,out=sys.argv[1:3]; ask=dict(x.split('=') for x in sys.argv[3:] if '=' in x); win=views.windows(); v=[win[k] for k in ('devtest-l','devtest-r')]
    r=WorldRunner(Path(scene),1,v); w=World(Path(scene),1,v)
    for i in range(600): w.step()
    msgs=[]; b=w.boat; marks={}
    if 'none' in sys.argv: 
        for i in range(2400): w.step(); msgs.append(w.message(i,0.0,1))
    else:
        assert w.event('boat'),'it may not come'
        print('stops at x %.2f, to the side %d'%(b.stop,b.side))
        while 'right' in sys.argv and not (4.5<b.stop<7.5): b.state=0; assert b.call(w)
        if ask:                                               # the same visit, but from there: its line, its way in
            import math
            from aquarium.service.world import boat as B
            b.side,b.stop=float(ask['side']),float(ask['stop']); z=float(b.pos[2]); z=-6.3
            edge=b._edge(w,z,-b.side); b.pos[:]=-b.side*edge,b.surface_y,z-(-b.side*edge-b.stop)*b.side/math.tan(B.HEAD); b.yaw,b.v=b.side*B.HEAD,0.30
        while b.state!=2: w.step()
        here=b.pos.copy(); b.until=w.t+float(ask.get('lie',2))
        while w.t<b.until-6 and b.state==2: w.step()
        print('it lay down at x %.2f; when its engine starts it is at x %.2f'%(here[0],b.pos[0]),flush=True)
        b.until=w.t+6; n=0; marks['lay']=here; gone=None; track=[]
        while gone is None or n-gone<14*60:
            w.step(); msgs.append(w.message(n,0.0,1)); track.append((b.state,*b.pos,b.yaw,b.rps,b.on,b.v)); n+=1
            if b.state==3 and 'leaving' not in marks: marks['leaving']=n
            if b.state==0 and gone is None: gone=marks['gone']=n
            if gone is None: marks['last at']=(b.pos.round(2).tolist(),round(b.yaw,3))
        marks['track']=np.array(track)
    pickle.dump(dict(map='/Game/Aquarium/Reef',species=r.species(),roster=P.pack_roster(np.asarray(r.roster()[1]),epoch=1),msgs=msgs,windows=win,marks=marks),open(out,'wb'))
    print(len(msgs),'ticks',{k:x for k,x in marks.items() if k!='track'},[s for s in r.species() if 'boat' in str(s.get('mesh'))],len(msgs[0]),'bytes a tick; windows',list(win))
