"""Where the hardest knocks come from: python knocks.py TREE"""
import sys; sys.path.insert(0,sys.argv[1])
import json, numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
from aquarium.tools.bigtank_ahead import Ahead
rocks=json.load(open("/tmp/claude-1000/s/509632751876/scratchpad/ledges/big-tank.json"))["tank"]["rocks"]
DT=1/60; tank={"floor":-1.665,"surface":3.35}; h=len(TS.SHELL)+1; S=TS.STRIPS; deg=np.degrees
starts=[]
for seed in range(1,5):
    r=np.random.default_rng([seed,9]); t=TS.SwimTurtle([r.uniform(-9.5,9.5),r.uniform(-.8,1.5),r.uniform(-20,-2)],r.uniform(-np.pi,np.pi),seed=seed); t.room=(-11.75,11.75,-22.5)
    t.ahead=Ahead([t],-1.665,3.35,rocks); w=TS.Water([t],tank); m,b,p=w.reflex,w.body,w.p; n=15*3600; X=np.zeros((n,3)); F=np.zeros((n,2,3)); C=[]
    for i in range(n):
        ph,he,be=float(b.phase[0]),float(b.held[0]),bool(m.beating[0])
        t.step(DT); w.step(DT); R=w.swim.R[0]; x=w.swim.xi[0,3:]
        X[i]=-x[1],x@R[:,0],x@R[:,2]
        for s in (0,1):
            a,z=h+s*S,h+(s+1)*S-1; v=p.r[z]-p.r[a]; F[i,s]=v/np.linalg.norm(v)
        if m.beating[0] and not be: starts.append((he,(b.phase[0]-ph)%1,bool(m.plunge[0])))
        C.append((t.do,t.stage,round(float(b.phase[0])%1,2),round(float(b.held[0]),3),int(m.beating[0]),int(m.plunge[0]),round(float(m.hz[0]),2),*b.effort[0].round(2),*b.fold[0].round(2),round(float(w.pressed),1),round(float(m.room[0]),2),*t.pos.round(2),round(t.speed,2),round(float(m.low[0]),2),round(float(m.nose[0]),2),*[round(float(q),2) for q in (t.pitch,t.bank)]))
    q=deg(abs(np.diff(X,axis=0))*60); fa=np.zeros((n,2)); fa[1:-1]=deg(np.linalg.norm(F[2:]-2*F[1:-1]+F[:-2],axis=2)*3600)
    for name,v in (("heading",q[:,0]),("pitch",q[:,1]),("roll",q[:,2]),("flipper",fa.max(1)[1:])):
        v=v.copy(); v[:600]=0
        for _ in range(4):
            k=int(np.argmax(v)); print(seed,"%-8s %6.0f at %6.1f s"%(name,v[k],(k+1)*DT),*C[k+1]); v[max(k-90,0):k+90]=0
print("beats begun:",len(starts)); st=np.array([(a,b) for a,b,c in starts]); 
print("held when a beat begins, 10..90%:",np.percentile(st[:,0],(10,25,50,75,90)).round(3),"| begun with .99-.998:",int(((st[:,0]>.99)&(st[:,0]<.998)).sum()),"| dives:",[round(a,3) for a,b,c in starts if c])
print("done",flush=True)
