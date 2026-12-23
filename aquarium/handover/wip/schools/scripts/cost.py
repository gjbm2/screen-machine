"""parts of a step with a big school on: best of 5 forks over the same 3 s"""
import os,sys,time,numpy as np
from rec import world
w=world(1); [w.step() for _ in range(30)]
kind,count,pre=sys.argv[1],int(sys.argv[2]),float(sys.argv[3])
if count:
    p=w.programme._visit(kind,count=count)
for e in sys.argv[4:]: w.event(e)
[w.step() for _ in range(int(pre*60))]
T={}
def wrap(o,name,label):
    f=getattr(o,name)
    def g(*a,**k):
        t=time.thread_time(); r=f(*a,**k); T[label]=T.get(label,0)+1e3*(time.thread_time()-t); return r
    setattr(o,name,g)
from aquarium.service.world import shoal,streams
wrap(w.animals,'move','body'); wrap(w.school,'step','school'); wrap(w.brain,'decide','decide'); wrap(w.programme,'step','programme'); wrap(shoal.Shoal,'step','shoal'); wrap(shoal.Shoal,'steer','shoal in/out'); wrap(streams.Pass,'steer','pass'); wrap(shoal.core,'think','think'); wrap(shoal.core,'move','shoal move'); wrap(shoal.core,'grid','grid')
import pickle
R=[]
for _ in range(6):
    r,wr=os.pipe()
    if os.fork()==0:
        out=[]
        for n in range(190):
            T.clear(); t=time.thread_time(); w.step(); a=1e3*(time.thread_time()-t); t=time.thread_time(); w.message(n,w.t); T['message']=1e3*(time.thread_time()-t); out.append((a,dict(T)))
        os.write(wr,pickle.dumps(out[10:])) if False else open(f'/tmp/claude-1000/s/275215689325/scratchpad/schools/c{_}.pkl','wb').write(pickle.dumps(out[10:])); os._exit(0)
    os.close(wr); os.wait(); os.close(r); R.append(pickle.load(open(f'/tmp/claude-1000/s/275215689325/scratchpad/schools/c{_}.pkl','rb')))
tot=np.min([[x[0] for x in r] for r in R],0); print(kind,count,sys.argv[4:],'in view',len(np.flatnonzero(w.animals.active)),'step p50 %.2f p90 %.2f p99 %.2f max %.1f'%(*np.percentile(tot,[50,90,99]),tot.max()))
print({k:round(float(np.mean(np.min([[x[1].get(k,0) for x in r] for r in R],0))),2) for k in sorted({k for r in R for x in r for k in x[1]})})
