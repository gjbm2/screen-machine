"""One scene, seed 21, 40 s of world time: this thread's computing time of a step. argv: tree, scene. Same steps each run, so the least of several is the cost."""
import sys, time, os; os.environ.setdefault("SM_DEPLOYMENT","finsbury")
sys.path.insert(0, sys.argv[1]); os.chdir(sys.argv[1])
from pathlib import Path
import numpy as np
from aquarium.service.world import bigtank as B
assert B.__file__.startswith(sys.argv[1]), B.__file__
w=B.World(None,21,None,scene=Path(sys.argv[2])); T=[]
x=np.random.default_rng(0).random((260,260))
def yard():                                          # a fixed piece of work: how fast this core is just now
    a=time.thread_time(); [np.dot(x,x) for _ in range(20)]; return (time.thread_time()-a)*1e3
Y=[]
for k in range(1500):
    a=time.thread_time(); w.step(); T.append((time.thread_time()-a)*1e3)
    if k%100==0: Y.append(yard())
print(sys.argv[1][-7:], 'p50 %.2f p99 %.2f ms'%tuple(np.percentile(T[300:],[50,99])), '| fixed work %.2f ms'%np.median(Y), flush=True)
