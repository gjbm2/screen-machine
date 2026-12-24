import numpy as np, sys, collections
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60
for seed in [int(x) for x in sys.argv[1].split(",")]:
    r=np.random.default_rng([seed,9]); t=TS.SwimTurtle([r.uniform(-8.5,8.5),r.uniform(-.8,1.5),r.uniform(-13,-2)],r.uniform(-np.pi,np.pi),seed=seed)
    w=TS.Water([t],{"floor":t.floor,"surface":t.surface}); past=collections.deque(maxlen=600); said=-99; top=0; downs=[]; b=0; near=-9
    for i in range(int(float(sys.argv[2])*3600)):
        t.step(DT); w.step(DT); T=i*DT; sl=float(w.swim.xi[0,:3]@t.A[:,0])
        if t.do=="breathe" and t.stage==2: b+=1
        elif b: downs.append(round(b*DT,1)); b=0
        near=max(near,t.pos[2])
        past.append("   %6.1f %s%d z %.2f x %.1f yaw %4.0f speed %.2f slide %.2f w %.2f want %.2f veer %.0f side %.0f bank %.0f"%(T,t.do,t.stage,t.pos[2],t.pos[0],np.degrees(t.yaw),t.speed,sl,t.w,t.want["turn"],t.veer,t.side,np.degrees(t.bank)))
        if abs(sl)>.25 and T-said>20:
            said=T; print("seed",seed); print("\n".join(list(past)[::150]+[past[-1]]),flush=True)
    print("seed",seed,"done; seconds from the air down:",downs,"nearest the glass %.2f"%near,flush=True)
