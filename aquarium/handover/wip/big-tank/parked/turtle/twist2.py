import numpy as np, itertools, sys
from aquarium.tools import bigtank_turtle_swim as TS
sys.argv=["x"]
import stride as S
base=TS._K[3].copy(); out=[]
for top,low,(a,b),(c,d) in itertools.product((52,44,36),(-14,-6,2),((.20,.40),(.12,.34)),((.90,1.02),(.93,1.07),(.95,1.05))):
    TS._K[3][16:22]=top,top-low,a,b,c,d
    r=S.go(secs=36); out.append((r[1],"top %d low %d back %.2f-%.2f over %.2f-%.2f | %.2f m/s %.2f L/beat nose %+.1f sd %.1f look %+.2f height %+.2f"%(top,low,a,b,c,d,*r)))
for v,s in sorted(out,reverse=True): print(s,flush=True)

import budget as B
best=max(out)[1]; print("budget at",best[:46])
v=best.split(); TS._K[3][16:22]=float(v[1]),float(v[1])-float(v[3]),*map(float,v[5].split("-")),*map(float,v[7].split("-"))
G,n,vv,l,ph,pit,mass=B.run(.6,r21=0.)
print("%.2f m/s %.2f L/beat nose %.1f..%.1f"%(vv,l,pit.min(),pit.max()))
for k,g in G.items(): print("  %-9s forward %+6.2f N  up %+6.2f N"%(k,*(g/n)[:2]))
for a in np.arange(0,1,.1):
    q=ph[(ph[:,0]>=a)&(ph[:,0]<a+.1)]
    if len(q): print("  %.1f  %+5.0f deg  %.2f m/s  %+6.1f  %+6.1f"%(a,*q[:,1:].mean(0)))
print("glide %.3f"%S.glide())
