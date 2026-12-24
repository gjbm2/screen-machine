import json,numpy as np
import numba
from aquarium.service.world import open_ocean as O
s=json.load(open('aquarium/scene/open-ocean.json')); s["settle"]=0; s["species"][0]["count"]=60; s["species"][1]["count"]=1
w=O.World(None,3,scene=s)
for k in range(14): w.step()
print(w.event("shark_rush"),w.event("sardine_start")); w.step(); m=w.message(0,0.); print(len(m), {k:v for k,v in w.report().items() if k!='events'}); print(w.bodies().X[-2:])
