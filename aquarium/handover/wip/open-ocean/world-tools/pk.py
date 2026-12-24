import pickle,json
from aquarium.service.world import open_ocean as O
s=json.load(open('aquarium/scene/open-ocean.json')); s["settle"]=0; s["species"][0]["count"]=60; s["species"][1]["count"]=1
w=O.World(None,3,scene=s)
for k in range(8): w.step()
v=pickle.loads(pickle.dumps(w))
for k in range(8): w.step(); v.step()
print(w.message(0,0.)==v.message(0,0.))
