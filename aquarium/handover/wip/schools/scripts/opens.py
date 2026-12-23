import math,numpy as np,sys
from aquarium.service.world.sim import World
from aquarium.service.world import EVENTS
from aquarium.service.world.terrain import stand_in
from aquarium.service import protocol as P
w=World("",5,terrain=stand_in()); w.programme.next={k:math.inf for k in EVENTS}
p,a=w.programme._visit("river",count=1000),w.animals
print('route z',p.route.p[::20].round(1).tolist())
for _ in range(int((p.route.length*0.55+4)/p.pace*60)): w.step()
k=p.i[p.live]; mid=np.median(a.pos[k],0); print('live',len(k),'mid',mid,'spread',np.percentile(np.abs(a.pos[k]-mid),90,axis=0))
s=w.cast.slots("reef_shark"); a.place(s,mid+[0,0,-4.0],math.pi,.8); a.steered[s],a.pace[s]=True,.8
print('menace',w.school.menace[s],'threats',p._threats())
for n in range(7*60):
    w.step()
    if n%30==0:
        T=p._threats(); k=p.i[p.live]
        body=a.pos[s]+np.linspace(-.45,.45,9)[:,None]*a.L[s]*P.heading(a.yaw[s],a.pitch[s])
        d=np.linalg.norm(a.pos[k][:,None]-body,axis=-1).min(1)
        print('%.1f shark %s d %.2f n<1.4 %d reach %.2f alarmed %d school z %s'%(n/60,a.pos[s][0].round(1),d.min(),(d<1.4).sum(),T[0,7] if len(T) else -1,(p.alarm>0).sum(),np.percentile(a.pos[k][:,2],[5,50,95]).round(1)))
