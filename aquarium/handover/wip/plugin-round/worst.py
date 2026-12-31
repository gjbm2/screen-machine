"""the most a vertex can move, for each species that bends: at the curvature its fish reached (shadercheck.py world, 150 s), and at the most the record can carry"""
import ctypes, json, itertools, sys, numpy as np
from pathlib import Path
P=Path(__file__).resolve().parent; fp=ctypes.POINTER(ctypes.c_float); lib=ctypes.CDLL(str(P/"shader/fish.so"))
s=np.linspace(0,1,11); sp=np.c_[50-100*s,0*s,0*s]; g=np.ascontiguousarray(np.r_[sp,sp+[0,0,25],sp-[0,0,25]],np.float32); z=np.zeros(len(g),np.float32)
def move(a,w):
    A=[np.ascontiguousarray(x,np.float32) for x in (g,z,a,w,(0,0))]; o=np.zeros((len(g),4),np.float32); lib.run(len(g),*[x.ctypes.data_as(fp) for x in A],o.ctypes.data_as(fp)); return np.linalg.norm(o[:,:3],axis=1).max()
def most(K,w): return max(move([ph,1,.3,1,*k],w) for ph in np.arange(0,1,.125) for k in itertools.product(*[(-x,0,x) for x in K]))
for x in json.load(open(P/"tree/aquarium/scene/species.json"))["species"]:
    v=x["wave"]
    if v["kind"]!="body": continue
    w=(*v["half_amp"],1/v["wavelengths_bl"]); L=x["length"]*max(x["variants"])*1.2
    print(f"{x['name']:15s} largest {100*L:5.1f} cm long, record full: {most((1,1,1),w)*L:5.1f} cm; declared {x['wpo_cm']}")
