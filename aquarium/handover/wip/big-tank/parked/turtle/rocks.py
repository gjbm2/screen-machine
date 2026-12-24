import json, numpy as np
from aquarium.tools import bigtank_turtle_swim as TS
from aquarium.tools.bigtank_ahead import Ahead
tank=json.load(open("/tmp/claude-1000/s/509632751876/scratchpad/turtle/scene/big-tank.json"))["tank"]; R=np.array(tank["rocks"]); tk={"floor":-1.665,"surface":3.35}; DT=1/60
for seed in range(1,5):
    r=np.random.default_rng(seed); t=TS.SwimTurtle([r.uniform(-9,9),.5,r.uniform(-20,-4)],r.uniform(-3,3),seed=seed); t.room=(-11.75,11.75,-22.5); w=TS.Water([t],tk)
    t.ahead=Ahead([t],-1.665,3.35,tank["rocks"]); worst=0; where=None; rests=[]; last=None; asked=0; begun=None; took=[]; inside=0; n=0
    for i in range(int(600/DT)):
        if t.do=="cruise" and i*DT-asked>20: t.tell("rest"); t.air=1.0
        if t.do=="rest": asked=i*DT
        if t.do=="rest" and t.stage==2 and t.since>5: t.tired=0
        t.step(DT); w.step(DT)
        if (t.do,t.stage)!=last:
            last=(t.do,t.stage)
            if last==("rest",0): begun=i*DT
            if last==("rest",2): rests.append(np.round(t.pos,1).tolist()); took.append(round(i*DT-begun))
        if i%12: continue
        h=t.hull()[:,:3]; n+=1; d=np.minimum(h[:,None]-R[None][:,:,[0,2,4]],R[None][:,:,[1,3,5]]-h[:,None]).min(2); d[h[:,1]<-1.6]=np.minimum(d[h[:,1]<-1.6],9); m=d.max()
        inside+=m>0
        if m>worst: worst=m; where=(t.do,t.stage,round(i*DT),np.round(t.pos,1).tolist())
    print("seed",seed,"rests",len(rests),"seconds to settle",took,"| inside a rock's box %.1f %% of the time, deepest %.0f mm"%(100*inside/n,worst*1000),where,flush=True)
