"""diff.py WITH WITHOUT [frame]: how much light is lost where (ratio), as a picture beside the first; and the darkest shares"""
import sys, numpy as np
from pathlib import Path
from PIL import Image
R=Path("/mnt/c/Users/Greg/sm-aquarium/renders/unreal"); n=int(sys.argv[3]) if len(sys.argv)>3 else 0
f=lambda s: np.asarray(Image.open(R/("night_shadow_"+s)/("%04d.png"%n)).convert("RGB"),float)
a,b=f(sys.argv[1]),f(sys.argv[2]); lin=lambda v:(v/255)**2.2@np.array([.2126,.7152,.0722])
q=(lin(a)+.002)/(lin(b)+.002); g=(np.clip(q/1.3,0,1)*255).astype("u1")
out=Path("/tmp")/("diff_%s_%d.png"%(sys.argv[1],n))
Image.fromarray(np.vstack([a.astype("u1"),np.repeat(g[...,None],3,2)])).save(out)
print(out,"pixels darker by a fifth: %.2f%%, by half: %.2f%%; brighter by a fifth %.2f%%"%tuple(100*np.mean(m) for m in (q<.8,q<.5,q>1.2)))
