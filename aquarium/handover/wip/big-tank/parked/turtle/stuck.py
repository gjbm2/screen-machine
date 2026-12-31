import numpy as np, sys
from aquarium.tools import bigtank_turtle_swim as TS
DT=1/60
for seed in [int(x) for x in sys.argv[1].split(",")]:
    r=np.random.default_rng([seed,9]); t=TS.SwimTurtle([r.uniform(-8.5,8.5),r.uniform(-.8,1.5),r.uniform(-13,-2)],r.uniform(-np.pi,np.pi),seed=seed)
    w=TS.Water([t],{"floor":t.floor,"surface":t.surface}); slow=0; said=-99; was=None; since=0
    print("seed",seed)
    for i in range(int(float(sys.argv[2])*3600)):
        t.step(DT); w.step(DT); T=i*DT
        slow = slow+1 if t.speed<.12 and t.do!="rest" else 0
        if (t.do,t.stage)!=was:
            if was and (T-since>60 and was[0] in("breathe","glass")): print("  %6.1f s left %s after %.0f s"%(T,was,T-since))
            was,since=(t.do,t.stage),T
        if (slow>900 or t.air<.05 or t.pos[2]<-15.05) and T-said>40:
            said=T; W=t.want
            print("  %6.1f s %s %d for %.0f s, slow %.0f s, air %.2f tired %.2f, at (%.1f %.2f %.1f) yaw %.0f pitch %.0f bank %.0f speed %.2f w %.2f | wants turn %.2f climb %.2f speed %.2f room %.2f lift %.1f | veer %.0f effort %s held %.2f lungs %.2f beat %s sink %.3f nose %.2f"%(T,t.do,t.stage,T-since,slow/60,t.air,t.tired,*t.pos,np.degrees(t.yaw),np.degrees(t.pitch),np.degrees(t.bank),t.speed,t.w,W["turn"],W["climb"],W["speed"],W["room"],W["lift"],t.veer,np.round(t.effort,2),t.held,w.reflex.air[0],w.reflex.beating[0],w.swim.xi[0,1],t.nose),flush=True)
