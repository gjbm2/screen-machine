"""who turns or hops most in a tick: jerk.py secs ev@t ..."""
import sys,numpy as np
sys.path.insert(0,sys.path[1]+'/aquarium/service/tests')
from rec import world
from aquarium.service.world.animals import wrap
from aquarium.service.world.school import ESCAPE
flat=len(sys.argv)>2 and sys.argv[2]=='flat'; ter=None
from aquarium.service.world.sim import World
if flat:
    import inspect,aquarium.service.tests.test_world as T
    f=T.flat; g=getattr(f,'__wrapped__',None) or getattr(f,'__pytest_wrapped__').obj; ter=g()
    w=World('',11,terrain=ter); w.programme.next={k:1e9 for k in w.programme.next}
else: w=world(11)
ev=sorted((float(e.split('@')[1]),e.split('@')[0]) for e in sys.argv[2+flat:]); a=w.animals; nm=np.array([s['name'] for s in w.cast.species])[w.cast.sp]; top={}
wy=a.yaw.copy(); wp=a.pos.copy(); wa=a.active.copy(); wf=a.phase.copy()
for n in range(int(float(sys.argv[1])*60)):
    while ev and ev[0][0]*60<=n: print(ev[0],w.event(ev[0][1]),flush=True); ev.pop(0)
    w.step(); b=a.active&wa
    y=np.where(b&(a.state!=ESCAPE)&~a.dart,abs(wrap(a.yaw-wy)),0); h=np.where(b,np.linalg.norm(a.pos-wp,axis=1),0); f=np.where(b,np.mod(a.phase-wf,1)/(a.f_high/60),0)
    for what,x,lim in (('yaw',y,.25),('hop',h,.05),('phase',f,1.001)):
        j=int(np.argmax(x))
        if x[j]>top.get((what,nm[j]),lim): top[what,nm[j]]=x[j]; print('%.1f %s %.3f %s flown %d v %.2f rock %.3f pitch %.2f z %.2f'%(w.t,what,x[j],nm[j],a.flown[j],a.v[j],w.terrain.distance(a.pos[j:j+1])[0],a.pitch[j],a.pos[j,2]),flush=True)
    wy=a.yaw.copy(); wp=a.pos.copy(); wa=a.active.copy(); wf=a.phase.copy()
print('done',top)
