"""Moments b and c, north: every follower drawn (left), and those of fish with nobody above them shrunk away (right)."""
import numpy as np
from PIL import Image
from aquarium.service import panes
from aquarium.tools import open_ocean_fish as F, open_ocean_engine as E, scene_glb as G
O="/tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/"; f=panes.panes(**G.eye(G.scene_file("open-ocean")))["north-screen"]; kept=E.kept(); eye,glass=f["eye"],f["eye"][2]-f["mid"][2]
S=Image.new("RGB",(1920,1080))
for j,m in enumerate(("b","c")):
    r=np.array([a["row"] for a in kept[m] if "Sardine" in a["mesh"] or "_Shoal" in a["mesh"]]); p=np.stack([r[:,1],r[:,2],-r[:,0]],1)/100; k=F.many_for(len(r))
    for i,alone in enumerate((None,r[:,15])):
        q=F.followers(p,F.axes(*np.radians([r[:,4],r[:,3],r[:,5]])),r[:,6]*.18,r[:,17],r[:,11],20.,k,phase=r[:,7],place=np.stack([r[:,21],r[:,23],-r[:,19]],1)*.16,alone=alone,amp=r[:,9],shade=1-(1-r[:,15])**(1+.5*(k-1)))
        a,x,z=q.pop("p"),q.pop("ax"),q.pop("size"); ok=z>.01
        pic=F.picture(a[ok],x[ok],z[ok],eye,(960,540),tan_half=f["width"]/2/glass,shift=((f["mid"][0]-eye[0])/glass,(f["mid"][1]-eye[1])/glass),light=F.Sea("open-ocean"),glass=glass,**{n:v[ok] for n,v in q.items()})
        S.paste(Image.fromarray(F.srgb(pic)),(960*i,540*j)); print(m,ok.sum(),flush=True)
S.save(O+"crown.png")
