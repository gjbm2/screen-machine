"""bite.py ROOT [ms]: the step-time check on a short run of the reef, with a made-up cost in the neighbour search"""
import sys,time; R=sys.argv[1]; sys.path.insert(0,R)
import numpy as np, importlib.util
sp=importlib.util.spec_from_file_location('tw','/tmp/claude-1000/s/275215689325/scratchpad/sw/surf/aquarium/service/tests/test_world.py'); T=importlib.util.module_from_spec(sp); sp.loader.exec_module(T)
from aquarium.service.world import school
fake=float(sys.argv[2]) if len(sys.argv)>2 else 0
if fake:
    look=school.School._look_out
    def slow(self,m):
        t=time.thread_time()
        while time.thread_time()-t<fake/1e3: pass
        return look(self,m)
    school.School._look_out=slow
w=T.World(T.real_reef(),11); seen=T.watch(w,float(sys.argv[3]) if len(sys.argv)>3 else 30,['shark'])
print('fake',fake,'cycle %.2f search %.2f'%T.quick(seen),'searched',np.mean(seen['searched']))
try: T.test_a_tick_fits_in_its_sixtieth((w,seen)); print('PASSES')
except AssertionError: print('FAILS')
