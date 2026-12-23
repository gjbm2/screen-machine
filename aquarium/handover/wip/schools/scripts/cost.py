"""cost.py kind count pre [ev@t..]: parts of a step, best of 6 forks over the same 5 s; new reef, two windows"""
import os,sys,time,pickle,numpy as np
import nextreef
from plans import TWO
from aquarium.service import config
from aquarium.service.world.sim import World
from aquarium.service.world import shoal,streams,company,way,anemones
kind,count,pre=sys.argv[1],int(sys.argv[2]),float(sys.argv[3])
w=World(config.built_scene(),1,TWO); w.programme.next={k:1e9 for k in w.programme.next}
[w.step() for _ in range(30)]
if count: assert w.programme._visit(kind,count=count)
ev=sorted((float(e.split('@')[1]),e.split('@')[0]) for e in sys.argv[4:])
for n in range(int(pre*60)):
    while ev and n>=60*ev[0][0]: print(ev[0],w.event(ev.pop(0)[1]))
    w.step()
T={}
def wrap(o,name,label):
    f=getattr(o,name)
    def g(*a,**k):
        t=time.thread_time(); r=f(*a,**k); T[label]=T.get(label,0)+1e3*(time.thread_time()-t); return r
    setattr(o,name,g)
wrap(w.animals,'move','body'); wrap(w.school,'step','school'); wrap(w.school,'_look_out',' look'); wrap(w.school,'_ripple',' ripple'); wrap(w.school,'_space',' space'); wrap(w.school,'_copy',' copy'); wrap(company,'nearest',' nearest')
wrap(w.brain,'decide','decide'); wrap(w.brain,'clouds','clouds'); wrap(w.programme,'step','programme'); wrap(w.programme.ways,'step','ways'); wrap(shoal.Shoal,'step','shoal'); wrap(shoal.Shoal,'steer','shoal in/out'); wrap(streams.Pass,'steer','pass'); wrap(shoal.core,'think',' think'); wrap(shoal.core,'move',' shoal move'); wrap(shoal.core,'grid',' grid'); wrap(w,'_anemones','anemones'); wrap(w.night,'step','night')
import gc; gc.collect(); gc.freeze()
R=[]
for r in range(6):
    if os.fork()==0:
        out=[]
        for n in range(310):
            T.clear(); t=time.thread_time(); w.step(); u=time.thread_time(); w.message(n,w.t); v=time.thread_time(); T['message']=1e3*(v-u); out.append((1e3*(v-t),dict(T)))
        open(f'/tmp/claude-1000/s/275215689325/scratchpad/schools2/c{r}.pkl','wb').write(pickle.dumps(out[10:])); os._exit(0)
    os.wait(); R.append(pickle.load(open(f'/tmp/claude-1000/s/275215689325/scratchpad/schools2/c{r}.pkl','rb')))
all_=np.array([[x[0] for x in r] for r in R]); tot=all_.min(0)
print(kind,count,sys.argv[4:],'active',w.animals.active.sum(),'load',os.getloadavg()[0],'best of 6: p50 %.2f p90 %.2f p99 %.2f max %.1f; one run: p50 %.2f p99 %.2f'%(*np.percentile(tot,[50,90,99]),tot.max(),np.median(all_),np.percentile(all_,99)))
B={k:np.min([[x[1].get(k,0) for x in r] for r in R],0) for k in {k for r in R for x in r for k in x[1]}}
for k in sorted(B): print('  %-14s mean %.2f p50 %.2f p99 %.2f max %.2f'%(k,B[k].mean(),*np.percentile(B[k],[50,99]),B[k].max()))
print('worst ticks:',[(round(tot[i],1),{k:round(B[k][i],1) for k in B if B[k][i]>.4 and k[0]!=' '}) for i in np.argsort(-tot)[:4]])
