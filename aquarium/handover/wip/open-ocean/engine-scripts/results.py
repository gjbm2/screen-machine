"""results.py NAME ...: each trial's graphics time (its last 24 pictures) and stray pixels (pictures 8, 16, 24)."""
import sys,csv,glob,statistics as st; sys.path.insert(0,"/tmp/claude-1000/s/881950641706/scratchpad/ocean-engine")
from crumbs import crumbs; from PIL import Image; import numpy as np
R="/mnt/c/Users/Greg/sm-aquarium/renders/unreal/"
def f(x):
    try: return float(x)
    except ValueError: return 0.
for n in sys.argv[1:]:
    L=list(csv.reader(open(R+n+"/cost.csv",errors="ignore"))); h=L[0]; k=h.index("GPUTime"); rows=[r for r in L[1:] if len(r)>k and 8<f(r[k])<900][-24:]
    m=lambda c: st.median([f(r[h.index(c)]) for r in rows]) if c in h else 0
    p=sorted(glob.glob(R+n+"/0*.png")); c=np.array([crumbs(Image.open(p[i])) for i in (8,16,24) if i<len(p)]).mean(0)
    print("%-14s %3d pictures, card %.1f ms: base %.1f, velocities %.1f, upscaler %.1f, after %.1f, unaccounted %.1f, shadows %.1f | stray %.2f %% of contrast, %.2f %% of pixels"%(n,len(rows),m("GPUTime"),m("GPU/Basepass"),m("GPU/RenderVelocities"),m("GPU/TemporalSuperResolution")+m("GPU/TAA")+m("GPU/TemporalAA"),m("GPU/PostProcessing")+m("GPU/MotionBlur"),m("GPU/Unaccounted"),m("GPU/ShadowDepths"),c[0],c[1]))
