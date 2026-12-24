"""fright.py <seeds...>: that test's numbers for several seeds on the flat stand-in, and whether the two trees give the same positions"""
import sys,numpy as np,hashlib,logging; logging.disable(40)
from aquarium.service.tests import test_world as T
from aquarium.service.world.sim import World
from aquarium.service.world.animals import *
flat=getattr(T.flat,'__wrapped__',None) or T.flat.__pytest_wrapped__.obj
f=flat()
for s in map(int,sys.argv[1:]):
    w=World("",s,terrain=f)
    for _ in range(300): w.step()
    b=w.terrain.sample(w.animals.pos)[0]; w.event("startle"); hit=np.zeros(w.cast.n,bool)
    for n in range(90): w.step(); hit|=w.animals.state==T.ESCAPE
    k=np.flatnonzero(hit); h=[]
    for n in range(2700):
        w.step()
        if n%60==59: h.append(w.terrain.sample(w.animals.pos[k])[0].mean()/b[k].mean())
    print(s,len(k),'low %.2f at5 %.2f best after 25 s %.2f'%(min(h[:4]),h[4],max(h[25:])),hashlib.md5(w.animals.pos.tobytes()).hexdigest()[:8],flush=True)
