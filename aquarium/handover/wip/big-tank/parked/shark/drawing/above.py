"""Half width from above at places along, without the paired fins and eyes: argv[1] save; with argv[2] compare."""
import sys, numpy as np
from aquarium.tools import bigtank_shark as S
out={}
for k in S.KINDS:
    m=S.shape(k,600,30); P=m['points']; s=P[:,2]+S.PIVOT; body=m['skin']>=0; mid=~body&(np.abs(P[:,0])<.02)&(s>.40)
    q=np.arange(.01,1.0,.01); r=[]
    for a in q:
        near=np.abs(s-a)<.006
        r.append([np.abs(P[near&body][:,0]).max() if (near&body).any() else 0, np.abs(P[near&mid][:,0]).max() if (near&mid).any() else 0])
    out[k]=np.array(r)
np.savez(sys.argv[1],**out); print(S.__file__)
if len(sys.argv)>2:
    old=np.load(sys.argv[2])
    for k in out:
        a,b=old[k].max(1),out[k].max(1); a0,b0=old[k][:,0],out[k][:,0]
        ch=(b0/np.maximum(a0,1e-6)-1)*100
        print(k,'body alone, change %% : largest %.1f at %.2f'%(ch[np.argmax(np.abs(ch[:97]))],(np.argmax(np.abs(ch[:97]))+1)/100))
        for i in list(range(4,99,5))+[96,97,98]: print('  %.2f body %.4f -> %.4f | with the upright fins %.4f -> %.4f'%((i+1)/100,a0[i],b0[i],a[i],b[i]))
