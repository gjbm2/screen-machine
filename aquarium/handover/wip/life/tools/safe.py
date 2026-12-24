"""safe.py <scene> <seed> <label>: the world tests' own watch() over all the events; prints what they judge"""
import sys,logging,numpy as np; logging.disable(30)
from aquarium.service.tests.test_world import watch,quick
from aquarium.service.world import EVENTS
from aquarium.service.world.sim import World
w=World(sys.argv[1],int(sys.argv[2])); s=watch(w,25*len(EVENTS)+5,EVENTS); c=quick(s)
print(sys.argv[3],'seed',sys.argv[2],'most in a tick %.1f cm; nearest to rock %.1f mm; pops %d; turn %.2f rad; in view %d-%d; tick %.2f ms'%(100*s['hop'],1000*s['rock'],s['pops'],s['yaw'],min(s['in_view']),max(s['in_view']),c[0]))
