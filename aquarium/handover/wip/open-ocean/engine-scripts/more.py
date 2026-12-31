"""Moments d (south) and c (north) with 1, 2, 3 and 4 fish drawn for each: more.jpg."""
import numpy as np
from PIL import Image
from aquarium.service import panes
from aquarium.tools import open_ocean_fish as F, open_ocean_engine as E, scene_glb as G
O="/tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/"
sheet=Image.new("RGB",(1920,2160)); W=panes.panes(**G.eye(G.scene_file("open-ocean"))); kept=E.kept()
for j,(m,s) in enumerate((("a","south-screen"),("a","north-screen"),("b","south-screen"),("b","north-screen"),("c","south-screen"),("c","north-screen"),("d","south-screen"),("d","north-screen"))):
    f=W[s]; eye,glass=f["eye"],f["eye"][2]-f["mid"][2]
    r=np.array([a["row"] for a in kept[m] if "Sardine" in a["mesh"] or "_Shoal" in a["mesh"]]); p=np.stack([r[:,1],r[:,2],-r[:,0]],1)/100
    for k in (F.many_for(len(r)),):
        i,jj=j//2,j%2
        q=F.followers(p,F.axes(*np.radians([r[:,4],r[:,3],r[:,5]])),r[:,6]*.18,r[:,17],r[:,11],20.,k,phase=r[:,7],place=np.stack([r[:,21],r[:,23],-r[:,19]],1)*.16,alone=r[:,15],amp=r[:,9],shade=1-(1-r[:,15])**(1+.5*(k-1)))
        a,x,z=q.pop("p"),q.pop("ax"),q.pop("size")
        if not len(a): continue
        pic=F.picture(a,x,z,eye,(960,540),tan_half=f["width"]/2/glass,shift=((f["mid"][0]-eye[0])/glass,(f["mid"][1]-eye[1])/glass),light=F.Sea("open-ocean"),glass=glass,**q)
        im=Image.fromarray(F.srgb(pic)); sheet.paste(im,(jj*960,i*540)); sheet.save(O+"more.jpg",quality=91); print(m,k,len(a),flush=True)
