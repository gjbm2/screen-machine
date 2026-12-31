"""tick.py ROOT SCENE|-: ms a tick, world and message apart, the quickest quarter of whole cycles, processor time (as test_world does)"""
import sys,time,logging; sys.path.insert(0,sys.argv[1]); logging.disable(logging.CRITICAL)
import numpy as np
from aquarium.service.world.sim import World
from aquarium.service.world.terrain import stand_in
w=World("",3,terrain=stand_in()) if sys.argv[2]=="-" else World(sys.argv[2],3)
A=[];B=[]
for n in range(1200):
    t=time.thread_time(); w.step(); u=time.thread_time(); w.message(n,w.t); v=time.thread_time(); A.append(u-t); B.append(v-u)
q=lambda x: np.percentile(1000*np.array(x[120:]).reshape(-1,12).mean(1),25)
print(f"{sys.argv[1][-4:]} {'stand-in' if sys.argv[2]=='-' else 'reef':8s} world {q(A):.2f} message {q(B):.2f} together {q(np.add(A,B)):.2f} ms",flush=True)
