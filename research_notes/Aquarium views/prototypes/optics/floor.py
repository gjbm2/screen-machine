import numpy as np,sys
from chain import *
for name,(a,b) in SC.items():
    ideal=np.array(b)+(np.array(a)-np.array(b))*(1-t)**1.5; Li=lin(ideal)@M[0]; e=48
    for lab,m in (("rounded once, no dither",np.round(ideal)),("dithered once at the last 8-bit step",np.floor(ideal+.5+ign(3)[...,None]))):
        L=lin(m)@M[0]; r=np.stack([(G(m[...,c],5)-G(m[...,c],40)-G(ideal[...,c],5)+G(ideal[...,c],40)) for c in range(3)],-1)[e:-e,e:-e]
        c=((G(L,5)-G(L,40)-G(Li,5)+G(Li,40))/G(Li,40))[e:-e,e:-e]
        print(name,lab,np.sqrt((r**2).mean((0,1))).round(3),"rms %.2f%% 99.9 %.2f%%"%(100*c.std(),100*np.quantile(abs(c),.999)))
