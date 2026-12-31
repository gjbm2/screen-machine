import numpy as np, itertools, sys
from aquarium.tools import bigtank_turtle_swim as TS
sys.argv=["x"]
import stride as S
base=TS._K[3].copy(); out=[]
for top,low,(a,b),(c,d) in itertools.product((72,60,48),(-28,-14),((.20,.417),(.15,.36)),((.86,1.0),(.93,1.07),(1.0,1.14))):
    TS._K[3][16:22]=top,top-low,a,b,c,d
    r=S.go(shell=.55,skin=.4,secs=36); out.append((r[1],"top %d low %d back %.2f-%.2f over %.2f-%.2f | %.2f m/s %.2f L/beat nose %+.1f sd %.1f look %+.2f height %+.2f"%(top,low,a,b,c,d,*r)))
for v,s in sorted(out,reverse=True): print(s,flush=True)
