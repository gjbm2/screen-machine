import sys,numpy as np
from aquarium.service import panes as PN
from aquarium.tools import encounters as E
P=PN.panes(scale=1.0,eye_back=1.1,eye_drop=.3,strength=.2); t=np.load(sys.argv[1])
m=[np.mean([E.picture(t["p"][k][::8].astype(float),.5*t["L"][::8],P[q])[0].mean() for k in range(0,len(t["p"]),15)]) for q in ("south-screen","north-screen")]
print(("south-screen","north-screen")[int(m[1]>m[0])])
