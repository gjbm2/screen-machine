import time; t=time.time(); c=time.process_time()
from aquarium.service import config
from aquarium.service.world.sim import World
a=time.time(); w=World(config.built_scene(),1); b=time.time(); w.step(); w.message(0,0); print('import %.1f build %.1f first step %.1f s; cpu %.1f'%(a-t,b-a,time.time()-b,time.process_time()-c))
