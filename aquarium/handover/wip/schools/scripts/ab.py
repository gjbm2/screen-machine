"""one scene, one short window, best of N per tick (a fork each time from the same prepared world, so runs are identical)"""
import sys,os,time,pickle,numpy as np
from rec import world
evs,pre,secs,N=[e for e in sys.argv[1].split(',') if e],int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4])
w=world(1); [w.step() for _ in range(60)]; [w.event(e) for e in evs]; [w.step() for _ in range(pre*60)]
best=None
for _ in range(N):
    r,wr=os.pipe()
    if os.fork()==0:
        ms=[]
        for n in range(secs*60+10):
            t=time.thread_time(); w.step(); ms.append(1e3*(time.thread_time()-t))
        os.write(wr,np.array(ms[10:]).tobytes()); os._exit(0)
    os.close(wr); m=np.frombuffer(b''.join(iter(lambda:os.read(r,65536),b''))); os.wait(); os.close(r); best=m if best is None else np.minimum(best,m)
print(sys.path[1].split('/')[-1],evs,'p50 %.2f p90 %.2f p99 %.2f max %.1f mean %.2f'%(*np.percentile(best,[50,90,99]),best.max(),best.mean()))
