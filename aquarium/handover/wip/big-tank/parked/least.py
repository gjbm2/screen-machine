"""The same seed's steps, timed; saved for the least over several runs (the world repeats exactly, the machine's interruptions do not)."""
import sys,time; from pathlib import Path; import numpy as np
from aquarium.service.world import bigtank as B
w=B.World(None,3,None,scene=Path(sys.argv[1])); T=[]
for k in range(2700):
    a=time.thread_time(); w.step(); w.message(k,k/60); T.append((time.thread_time()-a)*1e3)
np.save(sys.argv[2],T); print(sum(float(a.pos.sum()) for a in w.animals))
