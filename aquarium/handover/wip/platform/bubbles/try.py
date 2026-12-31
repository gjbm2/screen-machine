import sys
from pathlib import Path
import aquarium.tools.bubbles_film as F
D=Path(__file__).parent
F.SHADERS=D/"sh"
from aquarium.tools import bubbles_engine as E
from PIL import Image
import numpy as np
def go(name,moment=120,w=1600,**m):
    im,s=E.picture(moment,w,**m); Image.fromarray(im).save(D/f"{name}.jpg",quality=93); print(name,"painted",round(s.painted/im.shape[0]/im.shape[1],2)); return im
from pathlib import Path as _P
if (D/'tape.npz').exists() and '85' in sys.argv[1]: E.OUT=D
if __name__=="__main__": go(sys.argv[1],int(sys.argv[2]) if len(sys.argv)>2 else 120,int(sys.argv[3]) if len(sys.argv)>3 else 1600)
