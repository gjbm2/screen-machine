"""What a visit's first ticks cost in a fresh process: python first.py SCENE"""
import sys,time,pickle
from pathlib import Path
from aquarium.service import views
from aquarium.service.world.sim import World
v=views.windows(); w=World(Path(sys.argv[1]),3,[v['devtest-l'],v['devtest-r']]); w=pickle.loads(pickle.dumps(w,5)); w.warm()
def tick(n,what):
    T=[]
    for i in range(n): t=time.process_time(); w.step(); w.message(i,w.t); T.append(1e3*(time.process_time()-t))
    print('%-34s first %s ms, middle %.1f, worst %.1f'%(what,[round(x,1) for x in T[:4]],sorted(T)[len(T)//2],max(T)),flush=True)
tick(300,'no boat'); t=time.process_time(); ok=w.event('boat'); print('the call itself %.1f ms'%(1e3*(time.process_time()-t)),ok); tick(300,'coming')
b=w.boat; b.state=2; b.until=w.t; tick(300,'leaving')
