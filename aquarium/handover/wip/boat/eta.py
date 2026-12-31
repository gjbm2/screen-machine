import numpy as np,hull,glob,sys
from sea import Wake
wk=Wake(n=384); r1=[];r2=[];r3=[]
for f in sorted(glob.glob(sys.argv[1]+'/*.npz'))[0:420:20]:
    z=np.load(f); b=z['b']; e=z['eta'].astype(float); x,y=np.broadcast_arrays(*wk.rel(b[0],b[1])); c,s=np.cos(b[2]),np.sin(b[2]); S=x*c+y*s;R=-x*s+y*c
    d=hull.bottoms(S,R); ins=d>0; ring=(~ins)&(np.abs(S)<2.6)&(np.abs(R)<1.25); out=(np.hypot(x,y)>4)&(np.hypot(x,y)<9)
    r1.append((e[ring].mean(),e[ring].std()));r2.append(e[out].std());r3.append((e[ins].mean(),b[4]))
print('beside the hull: mean, spread',np.round(np.mean(r1,0),3),'swing of the mean',np.round(np.std([q[0] for q in r1]),3)); print('4-9 m off: rms',np.round(np.mean(r2),4)); print('under the hull',np.round(np.mean(r3,0),3))
