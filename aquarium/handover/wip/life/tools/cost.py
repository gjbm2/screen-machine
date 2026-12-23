"""cost.py <scene> <seed> <secs> <base|tree>: ms a tick, the quickest quarter of whole 12-tick cycles (as test_world.quick), after 20 s"""
import sys,time,numpy as np
from aquarium.service.views import windows
from aquarium.service.world.sim import World
v=windows(); t=time.thread_time(); w=World(sys.argv[1],int(sys.argv[2]),[v['devtest-l'],v['devtest-r']]); print('start-up cpu s',round(time.thread_time()-t,1))
for _ in range(600): w.step()
ms=[]
for n in range(int(sys.argv[3])*60):
    t=time.thread_time(); w.step(); ms.append(1000*(time.thread_time()-t))
c=np.array(ms)[:len(ms)//12*12].reshape(-1,12).mean(1)
print(sys.argv[1][-12:],'cycle p25 %.2f p50 %.2f ms, single tick p99 %.2f max %.1f'%(np.percentile(c,25),np.median(c),np.percentile(ms,99),max(ms)))
if len(sys.argv)>4:
    import cProfile,pstats
    p=cProfile.Profile(); p.enable()
    for _ in range(1200): w.step()
    p.disable(); pstats.Stats(p).sort_stats('tottime').print_stats(14)
