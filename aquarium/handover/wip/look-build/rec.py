"""Moments of a scene's own world for look.py. rec.py reef OUT.pkl HOUR,HOUR,...   |  rec.py open-ocean OUT.pkl SECOND,SECOND,..."""
import sys,pickle,yaml
from pathlib import Path
import numpy as np
from aquarium.service import protocol as P, views, config
from aquarium.service.daylight import Day
scene,out,at=sys.argv[1],sys.argv[2],[float(x) for x in sys.argv[3].split(',')]; G=Path('/tmp/claude-1000/s/275215689325/scratchpad/boatgo/scene'); msgs={}
if scene=='reef':
    from aquarium.service.world.runner import WorldRunner
    from aquarium.service.world.sim import World
    win=views.windows(); v=[win[k] for k in ('devtest-l','devtest-r')]; day=Day(yaml.safe_load(open('/home/gjbm2/dev/screen-machine/aquarium/scene/day.yaml')))
    r=WorldRunner(G,1,v); species,roster=r.species(),r.roster()[1]; m='/Game/Aquarium/Reef'
    for h in at:
        day.hour=h; w=World(G,1,v,night=day.night)
        for i in range(2400): w.step()
        msgs[h]=[w.message(0,0.0,1)]; print(h,'night',day.night,w.report().get('in_view'),flush=True)
else:
    e=config.EXHIBITS[scene]; win=views.windows(strength=0.5 if e.eye_strength is None else e.eye_strength,scale=e.scale,eye_back=e.eye_back,eye_drop=e.eye_drop,around=e.around); v=[win[k] for k in ('devtest-l','devtest-r')]
    from aquarium.service.world.runner import WorldRunner
    from aquarium.service.world.open_ocean import World
    r=WorldRunner(config.built_scene(),1,v,0.0,world=e.world,cast=e.cast,events=e.events); species,roster=r.species(),r.roster()[1]; m=e.map
    w=World(None,1,v)
    for t in at:
        while w.t<t: w.step()
        msgs[t]=[w.message(0,0.0,1)]; print(t,w.report(),flush=True)
pickle.dump(dict(map=m,species=species,roster=P.pack_roster(np.asarray(roster),epoch=1),moments=msgs,windows=win,render={} if scene=='reef' else config.EXHIBITS[scene].render),open(out,'wb')); print('REC DONE',list(win))
