"""ab.py COUNTS...: the scene's own world with so many fish, timed turn about in one job, as test_its_cost times it (a step and its message, thread time)."""
import json,sys,time,numpy as np
from aquarium.service.world import open_ocean as O
sc=json.load(open('aquarium/scene/open-ocean.json')); W={}
for n in map(int,sys.argv[1:]):
    c=json.loads(json.dumps(sc)); c["species"][0]["count"]=n; W[n]=O.World(None,1,scene=c)
T={n:[] for n in W}
for r in range(12):
    for n,w in (list(W.items()) if r%2 else list(W.items())[::-1]):
        t=[]
        for i in range(240):
            a=time.thread_time(); w.step(); w.message(i,i/60); t.append(1e3*(time.thread_time()-a))
        T[n].append(np.median(t[20:]))
for n,t in T.items(): print(n,"medians of 12 rounds: least %.2f middle %.2f most %.2f, over 6 in %d of 12"%(min(t),np.median(t),max(t),sum(x>=6 for x in t)),np.round(t,1).tolist(),flush=True)
