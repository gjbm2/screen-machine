import numpy as np, time
from aquarium.tools import bigtank_turtle as U, bigtank_turtle_behave as V, bigtank_tank as TK
_,floor=TK.panes(); P=U.shape(.45)['points']; print('floor',floor,'pts',len(P),flush=True)
for name,plan,T in (('glass',[(0,'glass',(-1.99,1)),(45,'glass',(1.99,-1))],85),('breathe',[(0,'breathe',None)],60),('rest',[(0,'rest',(1.,-6.5,15.))],70)):
    a=V.Turtle((-4,.1,-5),1.2,plan=plan); t0=time.time(); last=None; w=[9,9,9]; sp=[]; g=0; J=0; v0=None; vis=0
    for i in range(int(T*48)):
        o=a.pos.copy(); a.step(1/48); v=(a.pos-o)*48
        if v0 is not None: J=max(J,np.abs(v-v0).max()*48)
        v0=v; sp.append(a.speed); g+=a.gliding
        if (a.do,a.stage)!=last: last=(a.do,a.stage); print(name,round(a.t,1),last,a.pos.round(2),'yaw',round(np.degrees(a.yaw)),'v',round(a.speed,2))
        if i%8==0:
            Q=a.body(P); w=[min(w[0],-Q[:,2].max()),min(w[1],Q[:,1].min()-floor),min(w[2],3.35-Q[P[:,3]==0,1].max())]
    print(name,'nearest glass/sand/surface',np.round(w,3),'speed',np.round([min(sp),np.mean(sp),max(sp)],2),'gliding',round(g/len(sp),2),'max accel',round(J,2),'s',round(time.time()-t0,1),flush=True)
