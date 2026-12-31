"""hop.py ROOT SEED secs-per-event [limit] : the test's long run on the reef, naming who moves most in a tick and why"""
import sys; R=sys.argv[1]; sys.path.insert(0,R)
import numpy as np, collections
from aquarium.tools.common import workspace
from aquarium.service import protocol as P
from aquarium.service.world import EVENTS
from aquarium.service.world.sim import World,DT
import aquarium; assert aquarium.__path__[0].startswith(R)
w=World(workspace()/"scene",int(sys.argv[2])); a=w.animals; ev=list(EVENTS); per=int(sys.argv[3]); lim=float(sys.argv[4]) if len(sys.argv)>4 else .045
name=np.array([s['name'] for s in w.cast.species])[w.cast.sp]; M=w.brain
pos=a.pos.copy(); act=a.active.copy(); base=a.base.copy(); worst=[]
for n in range(per*60*len(ev)+300):
    if ev and n%(per*60)==60: e=ev.pop(0); print(n,e,w.event(e),flush=True)
    b4=[a.room.copy(),a.dart.copy(),a.v.copy(),a.pitch.copy()]
    w.step()
    h=np.linalg.norm(a.pos-pos,axis=1)*(a.active&act)
    for i in np.flatnonzero(h>lim):
        d=(a.pos-pos)[i]; nose=P.heading(a.yaw[i:i+1],a.pitch[i:i+1])[0]
        worst.append((round(h[i],4),n,i,name[i],'mode',int(M.mode[i]),'L',round(a.L[i],3),'v/L',round(a.v[i]/a.L[i],2),'v*dt',round(a.v[i]*DT,4),'along',round(float(d@nose),4),'d',d.round(3).tolist(),'dart',bool(a.dart[i]),'steer',bool(a.steered[i]),'room',round(b4[0][i],3),round(a.room[i],3),'state',int(a.state[i]),'peak',round(a.peak[i]/a.L[i],1),'z',round(a.pos[i,2],2),'dbase',round(float(np.linalg.norm(a.base[i]-base[i])),4)))
    pos=a.pos.copy(); act=a.active.copy(); base=a.base.copy()
worst.sort(reverse=True,key=lambda q:q[0])
print(len(worst)); c=collections.Counter((q[3],q[13+0] if 0 else q[5]) for q in worst); print(c.most_common(12))
for q in worst[:25]: print(*q)
