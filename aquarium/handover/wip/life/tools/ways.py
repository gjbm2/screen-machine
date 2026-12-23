"""ways.py <scene> <tries>: how often one draw of a route comes through, by kind"""
import sys,numpy as np
from aquarium.service.views import windows
from aquarium.service.world.sim import World
from aquarium.service.world.streams import KINDS,plan
v=windows(); w=World(sys.argv[1],1,[v['devtest-l'],v['devtest-r']]); rng=np.random.default_rng(0); N=int(sys.argv[2])
for k in KINDS:
    L=float(w.animals.L[w.cast.slots(KINDS[k]['species'])].max()); p=np.mean([plan(rng,k,w.terrain,w.windows,L,None) is not None for _ in range(N)]); print(k,'one draw',round(p,3),'an event of 12 draws',round(1-(1-p)**12,2),flush=True)
