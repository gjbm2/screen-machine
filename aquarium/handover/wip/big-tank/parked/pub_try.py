"""One scene file through the live world code: does it run a minute, what does a step cost, is anything not a number, how large is the message?"""
import sys, time
from pathlib import Path
import numpy as np
from aquarium.service.world import bigtank as B
t0=time.time(); w=B.World(None,int(sys.argv[2]),None,scene=Path(sys.argv[1])); print('starts in',round(time.time()-t0,1),'s; animals',len(w.animals),'schools',[s[1].n if hasattr(s[1],'n') else len(s[1].pos) for s in w.schools],'room',w.room)
T=[];M=[];S=[]
for k in range(60*60):
    a=time.thread_time(); w.step(); b=time.thread_time(); m=w.message(k,k/60); c=time.thread_time(); T.append((c-a)*1e3); S.append((b-a)*1e3)
    if k%60==0:
        for x in [an.pos for an in w.animals]+[s[1].pos for s in w.schools]: assert np.isfinite(x).all(),k
q=np.percentile(T[300:],[50,99,99.9]).round(2); print('step and message, computing time, ms p50 p99 p99.9:',q,' step alone',np.percentile(S[300:],[50,99]).round(2),'message bytes',len(m) if hasattr(m,'__len__') else m)
