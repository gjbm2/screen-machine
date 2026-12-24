"""starts.py <scene> <from> <to>: starts the world with many seeds: every cloud has a free place, everybody a home; then 20 s of each"""
import sys,logging,numpy as np; logging.disable(30)
from aquarium.service.views import windows
from aquarium.service.world.sim import World
v=windows()
for seed in range(int(sys.argv[2]),int(sys.argv[3])):
    w=World(sys.argv[1],seed,[v['devtest-l'],v['devtest-r']]); b,f=w.brain,w.features
    least=min(int((~t).sum()) for t in b.taken.values()); assert least>0,seed
    for _ in range(1200): w.step()
    print(seed,'least free places',least,'clouds with a coral',len(f.head_of),'of 7; in',sorted(int(f.side[h[0]]) for h in f.head_of.values()),'lodgers',int((f.role>=3).sum()),flush=True)
