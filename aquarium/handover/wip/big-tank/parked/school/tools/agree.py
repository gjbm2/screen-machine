import sys, importlib.util, json, numpy as np
S="/tmp/claude-1000/s/509632751876/scratchpad/school/r4/"; sys.path.insert(0,S)
def put(name, f, parent, attr):
    sp=importlib.util.spec_from_file_location(name,S+"new/"+f); m=importlib.util.module_from_spec(sp); sys.modules[name]=m; sp.loader.exec_module(m); setattr(parent,attr,m); return m
import aquarium.service.world as W, aquarium.tools as T
put("aquarium.service.world.bigtank_school","bigtank_school.py",W,"bigtank_school"); put("aquarium.tools.bigtank_jack_swim","bigtank_jack_swim.py",T,"bigtank_jack_swim")
import aquarium.service.tests as TT
pl=put("aquarium.service.tests.school_plain","school_plain.py",TT,"school_plain")
import mk
from aquarium.service.world import bigtank as B
for pr in ("shark,trevally","shark"):
    a,b=(B.World(None,3,None,scene=mk.scene((open(S+"final.txt").read()+" propel="+pr).split())) for _ in range(2))
    pl.plain(b.schools[0][1])
    for n in range(600): a.step(); b.step()
    x,y=a.schools[0][1],b.schools[0][1]; print(pr,{k:float(np.abs(getattr(x,k)-getattr(y,k)).max()) for k in ("pos","yaw","pitch","speed","phase","bend","amp")},flush=True)
