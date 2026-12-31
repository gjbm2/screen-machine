import numpy as np
from aquarium.tools import bigtank_shark as S
m=S.shape('sandtiger'); P=m['points']; fl=m['flat']; sk=m['skin']; z=P[:,2]+S.PIVOT
w=(sk<0)&(fl[:,1]>=1.9999)&(P[:,0]>.02)&(z>.5)&(z<.70)
i=np.where(w)[0]; print(len(i)); 
for q in i[:62:2]: print(np.round([fl[q,0]-1,P[q,0],P[q,1],z[q]-S.PAIRED['sandtiger']['pelvic']],4).tolist())
