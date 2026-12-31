"""Moments d (south) and c (north) with more and less of the school's own dark."""
import numpy as np
from PIL import Image
from aquarium.tools import open_ocean_fish as O, open_ocean_engine as E
OUT="/tmp/claude-1000/s/881950641706/scratchpad/ocean-engine/"
sheet=Image.new("RGB",(1920,2160))
for i,v in enumerate((0.,.5,.8,1.)):
    O.SKIN["OF_DARK"]=v
    for j,(m,s) in enumerate((("d","south-screen"),("c","north-screen"))):
        E.look(m,OUT+"t.png",s,size=(960,540)); im=Image.open(OUT+"t.png").convert("RGB"); sheet.paste(im,(j*960,i*540))
        x=np.asarray(im,float)@[.2126,.7152,.0722]; b=x[150:500,330:640] if j==0 else x[80:500,400:900]
        print(m,v,"dark 5%% %.0f quarter %.0f mid %.0f bright 95%% %.0f"%tuple(np.percentile(b,[5,25,50,95])),flush=True)
sheet.save(OUT+"dark.jpg",quality=91)
