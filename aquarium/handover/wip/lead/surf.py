"""share of each window that shows the sea surface nearer than D metres of water (beyond that it is lost in the blue), for
surface heights, and with the rock's top cut: rays against the built reef's distance grid"""
import numpy as np, pathlib
from aquarium.service import views
from aquarium.service.world.terrain import Terrain
T=Terrain.load(pathlib.Path('/mnt/c/Users/Greg/sm-aquarium/scene'))
def rays(w,n=(128,72)):
    e,ll,lr,ul=(np.array(w[k]) for k in('eye','ll','lr','ul'))
    u,v=np.meshgrid((np.arange(n[0])+.5)/n[0],(np.arange(n[1])+.5)/n[1]); u,v=u.ravel()[:,None],v.ravel()[:,None]
    p=ll+u*(lr-ll)+v*(ul-ll); d=p-e; return p,d/np.linalg.norm(d,axis=1)[:,None]
def run(w,Y,top=9.):
    p0,d=rays(w); p=p0.copy(); live=np.ones(len(p),bool); up=np.zeros(len(p),bool); t=np.zeros(len(p))
    for _ in range(200):
        i=np.flatnonzero(live)
        s=np.maximum(T.distance(p[i]),p[i,1]-top); hit=s<0.03; live[i[hit]]=False
        j=i[~hit]; q=np.clip(s[~hit],0.03,0.6); p[j]+=d[j]*q[:,None]; t[j]+=q
        o=live&(p[:,1]>=Y); up|=o; live&=~o&(t<40)
        if not live.any(): break
    return [100*(up&(t<D)).mean() for D in (10,14,18,40)]
w=views.windows()
old={'eye':[-1.7,-.56,3.46],'ll':[-4.8,-.8,0],'lr':[-1.6,-.8,0],'ul':[-4.8,.8,0]}
print('surface seen, %: within 10 m, 14 m, 18 m, any'); f=lambda r:' '.join('%5.1f'%x for x in r)
print('left, before tonight        ',f(run(old,3.0)))
for k in('devtest-l','devtest-r'):
    for Y in(3.0,2.4,2.0,1.6): print(k,'surface at %.1f         '%Y,f(run(w[k],Y)))
    for Y in(3.0,2.0): print(k,'surface %.1f, rock below 0.2'%Y,f(run(w[k],Y,.2)))
    x=dict(w[k]); x['eye']=[x['eye'][0],x['eye'][1]-.4,x['eye'][2]]
    print(k,'surface 2.0, eye .25 m lower',f(run(x,2.0)))
