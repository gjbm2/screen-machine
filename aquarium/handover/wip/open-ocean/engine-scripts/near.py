"""The nearest fish at full size, supersampled: near.png (moment a, whichever TV has more of it)."""
import numpy as np, sys
from PIL import Image
from aquarium.service import panes
from aquarium.tools import open_ocean_fish as F, open_ocean_engine as E, scene_glb as G
O="/tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/"
W=panes.panes(**G.eye(G.scene_file("open-ocean")))
kept=E.kept(); m=sys.argv[1] if len(sys.argv)>1 else "a"; f=W[sys.argv[2] if len(sys.argv)>2 else "north-screen"]
eye,glass=f["eye"],f["eye"][2]-f["mid"][2]
r=np.array([a["row"] for a in kept[m] if "Sardine" in a["mesh"] or "_Shoal" in a["mesh"]]); p=np.stack([r[:,1],r[:,2],-r[:,0]],1)/100
q=F.followers(p,F.axes(*np.radians([r[:,4],r[:,3],r[:,5]])),r[:,6]*.18,r[:,17],r[:,11],20.,F.many_for(len(r)),phase=r[:,7],place=np.stack([r[:,21],r[:,23],-r[:,19]],1)*.16,alone=r[:,15],amp=r[:,9],shade=1-(1-r[:,15])**(1+.5*(F.many_for(len(r))-1)))
a,x,z=q.pop("p"),q.pop("ax"),q.pop("size"); d=np.linalg.norm(a-np.asarray(eye),axis=1)
s=glass/(-(a-eye)[:,2]); u=((a-eye)[:,:2]*s[:,None]-(np.asarray(f["mid"])[:2]-np.asarray(eye)[:2]))/f["width"]
seen=(np.abs(u[:,0])<.5)&(np.abs(u[:,1])<.28); i=np.argsort(np.where(seen,d,9e9))[:60]; print("nearest seen, m from the eye:",np.sort(d[seen])[[0,20,100,200]].round(2) if seen.sum()>200 else seen.sum(),"glass",glass)
c=np.median(u[i],0); half=.11          # a ninth of the TV across, about the thickest of the near ones
pic=F.picture(a,x,z,eye,(1200,800),tan_half=half*f["width"]/glass,shift=((f["mid"][0]-eye[0]+c[0]*f["width"])/glass,(f["mid"][1]-eye[1]+c[1]*f["width"])/glass),light=F.Sea("open-ocean"),glass=glass,**q)
Image.fromarray(F.srgb(pic)).save(O+"near.png")
