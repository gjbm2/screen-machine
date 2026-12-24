import sys,numpy as np
from aquarium.service.world.sim import World
from aquarium.service.world import EVENTS
w=World("/mnt/c/Users/Greg/sm-aquarium/scene",11,[{"eye": [-1.736, -0.558, 3.45], "ll": [-4.784, -0.964, 0.0], "lr": [-1.584, -0.964, 0.0], "ul": [-4.784, 0.836, 0.0]},{"eye": [1.448, -0.494, 3.45], "ll": [1.584, -0.836, 0.0], "lr": [4.784, -0.836, 0.0], "ul": [1.584, 0.964, 0.0]}])
events=list(EVENTS)*2; a=w.animals
for n in range(3600*17):
    if events and n%1500==60:
        e=events.pop(0); ok=w.event(e)
        if not ok and e!='cleaning': events.append(e)
    w.step()
    if n%600==0 and w.t>440:
        print(round(w.t),events[:3],[(p.kind,p.mood,p.paused,p.leave_at and round(p.leave_at),round(p.due),int(a.active[p.i].sum()),int(a.steered[p.i].sum()),np.percentile(getattr(p,'s'),[0,50,100]).round(1).tolist(),p.route.stop and round(p.route.stop,1),round(p.route.length,1),p.hunt is not None) for p in w.passes],[(c[0],round(c[2])) for c in w.programme.cues],flush=True)
