"""glass.py OUT times...: the turtle through the south window; .mp4: from to"""
import sys, numpy as np
sys.path.insert(0,'/tmp/claude-1000/s/509632751876/scratchpad/turtle')
from cache import skin
from PIL import Image
from aquarium.tools import bigtank_film as F, bigtank_turtle_behave as V, bigtank_tank as TK
out,ts=sys.argv[1],[float(x) for x in sys.argv[2:]]
panes,floor=TK.panes(); key=[k for k in panes if 'south' in k][0]; pane=panes[key]; sk=skin()
a=V.Turtle((-4,.1,-5),1.2,plan=[(0,'glass',(pane['mid'][0],1))])
film=F.Film(out) if out.endswith('.mp4') else None; ims=[]
want=set(range(int(ts[0]*24),int(ts[1]*24))) if film else {int(t*24) for t in ts}
for i in range(max(want)+1):
    a.step(1/48); a.step(1/48)
    if i in want:
        p=F.picture([(sk,a.body(sk.mesh['points']),a.A)],pane,i/24,floor)
        film.add(p) if film else ims.append(p)
if film: film.close()
else: Image.fromarray(np.concatenate([np.concatenate(ims[i:i+2],1) for i in range(0,len(ims),2)],0)).save(out)
