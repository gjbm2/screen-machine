"""Do sleepers stay in their beds? How far from it they are, in body lengths, over 70 s of a night (flat stand-in reef)."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[4]))
import numpy as np
from aquarium.service.world.sim import World
from aquarium.service.world.terrain import stand_in
w=World("",3,terrain=stand_in(),night=1.0); N,a,b=w.night,w.animals,w.brain
for s in range(0,71):
    if s in(0,1,3,6,12,20,40,70):
        k=N.sleeps; d=np.linalg.norm(a.base-N.bed,axis=1)/a.L; dp=np.linalg.norm(a.pos-a.base,axis=1)/a.L
        z=k&a.asleep
        print(s,"awake",(k&~a.asleep).sum(),"asleep d/L pct 50 90 98 max",np.round(np.percentile(d[z],[50,90,98,100]),2),"pos-base",np.round(np.percentile(dp[z],[50,98]),2),"over .35:",((d*a.L>0.03+.35*a.L)&z).sum())
    for _ in range(60): w.step()
