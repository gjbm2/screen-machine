"""What the boat costs the world's step: python steptime.py BASE TREE SCENE0 SCENE      five runs of each, in turns; processor time a tick, ms (SCENE holds boat.json).
base: the service without the patch; none: with it, no boat; lying, leaving: with a boat there."""
import sys,subprocess,os,statistics as st
if sys.argv[1]=='one':
    _,_,tree,scene,how=sys.argv; sys.path.insert(0,tree); import time; from aquarium.service import views; from aquarium.service.world.sim import World
    v=views.windows(); w=World(scene,3,[v['devtest-l'],v['devtest-r']])
    for i in range(600): w.step()
    if how!='plain':
        assert w.event('boat'); b=w.boat
        while b.state!=2: w.step()
        b.until=1e9 if how=='lying' else w.t
    T=[]
    for i in range(600): t=time.process_time_ns(); w.step(); w.message(i,w.t); T.append((time.process_time_ns()-t)/1e6)
    T.sort(); print(round(st.median(T),3),round(T[594],3)); sys.exit()
base,tree,s0,s1=sys.argv[1:5]; K={'base':(base,s0,'plain'),'none':(tree,s0,'plain'),'lying':(tree,s1,'lying'),'leaving':(tree,s1,'leaving')}
if len(sys.argv)>5: K['control']=(sys.argv[5],s0,'plain')          # a second copy of the unpatched tree: what two equal things differ by
import random; R={k:[] for k in K}; dice=random.Random(4)
for i in range(6):
    o=list(K); dice.shuffle(o)
    for k in o:
        q=subprocess.run([sys.executable,__file__,'one',*K[k]],capture_output=True,text=True,env={**os.environ,'PYTHONPATH':K[k][0]}); R[k].append(tuple(map(float,q.stdout.split()))) if q.returncode==0 else print(q.stderr[-500:])
        print(k,R[k][-1:],flush=True)
for k,v in R.items(): print('%-8s middle tick %.2f ms (%.2f to %.2f), 99%% %.2f'%(k,st.median(x[0] for x in v),min(x[0] for x in v),max(x[0] for x in v),st.median(x[1] for x in v)))
