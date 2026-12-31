import numpy as np, scratch_scene
from aquarium.service.world import bigtank as B
from aquarium.tools import bigtank_turtle_swim as TS
VIEWS = [{"eye": [x - .9, -.07, 2.5], "ll": [x - .825, -.464, 0], "lr": [x + .825, -.464, 0], "ul": [x - .825, .464, 0]} for x in (-1.99, 1.99)]
w=B.World(None,5,VIEWS); P=TS.T.shape(.16)["points"]; low={}
w.event("turtle_rest")
for i in range(240*60):
    w.step()
    if i%6: continue
    for k,a in enumerate(w.animals):
        h=a.hull(); y=(h[:,1]-(h[:,3] if h.shape[1]>3 else 0)).min()-w.tank["floor"]; y0=h[:,1].min()-w.tank["floor"]
        if y0<low.get(k,(9,))[0]-.0005:
            low[k]=(y0,); 
            if y0<.01:
                j=h[:,1].argmin(); loc=a.A.T@(h[j,:3]-a.pos) if hasattr(a,"A") else 0
                print("%5.1f %s %s%s %.1f mm (less radius %.1f) at %s pitch %.0f"%(i/60,w.kind[k]["name"],a.do,getattr(a,"stage",""),y0*1000,y*1000,np.round(loc,2),np.degrees(getattr(a,"pitch",0))),flush=True)
print("done",flush=True)
