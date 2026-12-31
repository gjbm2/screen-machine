import numpy as np
from aquarium.tools import bigtank_export_shark as X, bigtank_shark as S
print(S.__file__)
for k in X.NAME:
    m=S.KINDS[k].metres*100; print(k,'limit %d cm'%np.ceil(X.reach(k)*m+2),'| hardest record turn %.1f, behaviour %.1f, straight %.1f cm'%tuple(X.reach(k,b)*m for b in (X.BEND,1.04,0)))
print({k:{n:v for n,v in S.KINDS[k].fins.items()} for k in S.KINDS}['blacktip'])
