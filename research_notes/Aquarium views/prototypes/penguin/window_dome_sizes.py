import numpy as np
exec(__import__("pathlib").Path(__file__).with_name("window_dome.py").read_text().split("print('reproduce")[0])
a=.55*.933; ycr=-.115
def tvx(E,X,a,s):   # screen position on TV of water point X (3,), by minimising
    X=np.array(X,float)
    f=lambda v:np.sum((at(*[q[None] for q in trace1(E,np.array([v[0],v[1],0.]),a,s)],X[2])[0][:2]-X[:2])**2)*1e4
    r=minimize(f,[X[0]*.4,X[1]*.4],method='Nelder-Mead',options=dict(xatol=1e-7,fatol=1e-10,maxiter=2000)); p=r.x
    return (E[:2]+(p-E[:2])*K), r.fun, np.hypot(*p)/a
def trace1(E,p,a,s):
    h,w=trace(E,p[None],a,s); return h[0],w[0]
X,Y=np.meshgrid((np.arange(1650)+.5)/1650*W-W/2,(np.arange(930)+.5)/930*H-H/2)
for rat in (.66,1.):
    s=rat*a
    for ex in (0,.3):
        E=np.array([ex,.2,-D]); print(f'\nbulge {s:.2f} ({rat} of radius), eye {ex} aside, .2 above')
        L=[];sp=[]
        for z in (.7,1,1.5,2,3,4,6):
            if z<s+.1: L.append(None);continue
            A=tvx(E,[-.325,0,z],a,s);B=tvx(E,[.325,0,z],a,s); L.append(round(100*np.linalg.norm(A[0]-B[0]),1) if max(A[1],B[1])<1e-4 else None)
            A=tvx(E,[-.025,0,z],a,s);B=tvx(E,[.025,0,z],a,s); sp.append((z,round(np.linalg.norm(A[0]-B[0])/PX)))
        print(' 65cm bird cm at .7/1/1.5/2/3/4/6:',L,'px a frame 1.5 m/s 30fps:',sp)
        # horizontal reach
        res={}
        for sx in (-1,1):
            h,w=trace1(E,np.array([sx*a*.995,0,0.]),a,s); res[sx]=(h,w)
        el=[np.degrees(np.arctan2(res[k][1][0],res[k][1][2])).round(0) for k in (-1,1)]
        wd=[(z,round(at(res[1][0][None],res[1][1][None],z)[0,0]-at(res[-1][0][None],res[-1][1][None],z)[0,0],2)) for z in (1,1.5,3)]
        print(' side angles',el,'width seen',wd,'crossing s at 1.2 m/s',[(z,round(q/1.2,1)) for z,q in wd])
        # south at x=-1.99 with eye +ex (towards middle, right). its right edge reach; north mirrored
        g=lambda z:3.98-2*at(res[1][0][None],res[1][1][None],z)[0,0]
        zz=np.arange(.8,14,.05); m=[z for z in zz if g(z)<=0]
        print(' inner gap at 1/1.5/2/2.5 m',[round(g(z),2) for z in (1,1.5,2,2.5)],'meet',round(m[0],1) if m else None)
        top=trace1(E,np.array([0,.98*a,0.]),a,s); tvb=-H/2-ycr; pb=max(.2+(tvb-.2)/K,-.98*a); bot=trace1(E,np.array([0,pb,0.]),a,s)
        dist=bot[0][2]+((-.7-bot[0][1])/bot[1][1])*bot[1][2]; sd=top[0][2]+((.8-top[0][1])/top[1][1])*top[1][2]
        print(f' up {np.degrees(np.arcsin(top[1][1])):.0f} surface(+.8) from {sd:.1f} m; down {np.degrees(np.arcsin(bot[1][1])):.0f} floor(-.7) from {dist:.1f} m')
for ex in (0,.3):
    c=np.array([ex*(1-K),.2*(1-K)]); ro=np.hypot(X,Y-ycr)<.55; ri=np.hypot(X-c[0],Y-ycr-c[1])<a*K
    print('eye',ex,'water',(ri&ro).mean(),'rim',(ro&~ri).mean(),'rock',1-ro.mean(),'bore cm top/bottom/near/far',[round(100*v,1) for v in (.55-(c[1]+a*K),.55+c[1]-a*K,.55-(c[0]+a*K),.55+c[0]-a*K)],'pane width on TV cm',200*a*K)
# straight bore of same radius as ring? pane is .933 of ring => slight flare
