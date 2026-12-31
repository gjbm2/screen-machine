import csv,sys,numpy as np
def get(p):
    r=list(csv.reader(open(p,errors="replace")));h=r[0];C={}
    for c in ("GPUTime","GPU/Translucency","GPU/RenderVelocities","GPU/SMSea","GPU/TemporalSuperResolution","GPU/TranslucentLighting"):
        i=h.index(c) if c in h else None; v=[]
        for l in r[1:]:
            try: v.append(float(l[i]))
            except Exception: v.append(np.nan)
        C[c]=np.array(v)
    on=(C["GPU/TemporalSuperResolution"]>.5)&(C["GPUTime"]>3); on[:12]=False
    return {c:v[on] for c,v in C.items()}
for p in sys.argv[1:]:
    print(p)
    for c,v in get(p).items(): print("  %-34s n %d  first s %.2f  median %.2f  last s %.2f  max %.2f"%(c,len(v),np.nanmedian(v[:30]),np.nanmedian(v),np.nanmedian(v[-30:]),np.nanmax(v)))
