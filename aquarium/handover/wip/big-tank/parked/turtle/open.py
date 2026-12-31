import numpy as np
from aquarium.tools import bigtank_turtle_swim as TS, bigtank_turtle as T
DT=1/60; who=np.array([0])
def run(look=0.,rud=0.,eff=(1.,1.),glide=False,bank=0.,slide=0.,up=.08,secs=3.0,hz=.238,start=.95):
    p,bo,w,m=TS.alone(); w.righting[:]=w.righting
    s,c=np.sin(bank),np.cos(bank)             # bank>0: leaning right (right side down)
    w.R[0]=np.array([[c,s,0],[-s,c,0],[0,0,1.]])
    w.start(np.array([[slide,0,-.48]])); m.sense(w,who,DT); w.sink[:]=0; bo.phase[:]=start; bo.held[:]=1. if glide else 0.; bo.rudder[:]=0; out=[]
    for i in range(int(secs/DT)):
        if not glide: bo.phase[:]+=hz*DT
        k=min(i*DT/.5,1); bo.look[0]=(look*k,up); bo.rudder[:]=rud*k; bo.effort[0]=(1+(eff[0]-1)*k,1+(eff[1]-1)*k)
        bo.shape(w,who,DT); m.sense(w,who,DT); w.step(DT,push=m.push())
        R=w.R[0]; out.append((np.degrees(np.arcsin(-R[1,0])),np.degrees(np.arctan2(-R[0,2],R[2,2])),w.xi[0,:3]@R[:,0],np.degrees(np.arcsin(-R[1,2])),w.X[0,0],w.X[0,1]))
    a=np.array(out); return "  ".join("t%.0f lean R %+5.1f head R %+5.1f slide %+.2f nose %+4.1f x %+.2f y %+.2f"%((t,)+tuple(a[int(t/DT)-1])) for t in (1,2,3))
for g in (True,False):
    n="glide " if g else "beat  "
    print(n+"nothing        ",run(glide=g)); print(n+"look R .3      ",run(.3,glide=g)); print(n+"rudder +.3     ",run(rud=.3,glide=g)); print(n+"slide R .1     ",run(slide=.1,glide=g)); print(n+"lean R 30      ",run(bank=.52,glide=g)); print(n+"lean R 30 up .3",run(bank=.52,up=.3,glide=g),flush=True)
print("beat  right stroke .6",run(eff=(1.,.6))); print("done",flush=True)
