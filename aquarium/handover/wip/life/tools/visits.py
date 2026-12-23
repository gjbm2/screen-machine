"""visits.py <scene>: for each kind of visitor, how many of 25 calls of the event itself find a way"""
import sys,logging,numpy as np; logging.disable(30)
from aquarium.service.views import windows
from aquarium.service.world.sim import World
from aquarium.service.world.streams import KINDS
v=windows(); w=World(sys.argv[1],1,[v['devtest-l'],v['devtest-r']]); a=w.animals
for k in KINDS:
    n=0
    for _ in range(25):
        if w.programme._visit(k): n+=1; a.active[w.passes[-1].i]=False; w.passes.clear()
    print(sys.argv[1][-10:],k,n,'of 25',flush=True)
