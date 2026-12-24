"""Simulate and draw. Usage: run.py out_dir t0 t1 fps width [hull=1] [every=1]. World clock 0 is 14 s before the first frame anybody sees; engine starts at ENGINE."""
import sys,os,time
sys.path.insert(0,os.path.dirname(__file__))
import numpy as np
from sea import *; import hull; from draw import bil; from wash import Wash
from PIL import Image
A=dict(a.split('=') for a in sys.argv[2:]); out=sys.argv[1]; os.makedirs(out,exist_ok=True)
T0,T1,FPS=float(A.get('t0',12)),float(A.get('t1',24)),int(A.get('fps',30)); W=int(A.get('w',960)); SHOW=int(A.get('hull',1)); SPP=int(A.get('spp',2)); STILL=float(A.get('step',0))
WIN=A.get('win','l'); ENGINE=float(A.get('engine',26)); BOAT=int(A.get('boat',1))
BOILS=float(A.get('boils',36));BOIL=float(A.get('boil',0.024)); NE=np.zeros((384,384),np.float32); rng=np.random.default_rng(3); sea=Sea(wind=5.2); wk=Wake(n=384,depth=3.2); DT=wk.dt
# the boat: place, heading (towards y, a little into the scene), speed
class B: pass
b=B(); b.x,b.y,b.yaw,b.v=float(A.get('x',7.8)),float(A.get('y',6.6)),np.radians(84),0.0      # yaw from x towards y
b.h=b.p=b.r=0.0; b.dh=b.dp=b.dr=0.0; b.prop=0.0; b.rps=0.0
ss,rr=np.meshgrid(np.linspace(-2.7,2.7,28),np.linspace(-0.85,0.85,10),indexing='ij'); wt=(hull.bottoms(ss,rr)>0.0).astype(float); wt/=wt.sum()
Ip=(wt*ss*ss).sum(); Ir=(wt*rr*rr).sum()
def samp(m,x,y,cols):
    """Tiles 0 and 1 and the swell at points: height only (cols=1)."""
    o=0; g=1
    for i in range(2):
        X=TX[i]; u=((x*X[0]+y*X[1])/TILE[i]*sea.n)%sea.n; v=((-x*X[1]+y*X[0])/TILE[i]*sea.n)%sea.n
        a=bil(m[i],u.ravel(),v.ravel()).reshape(x.shape+(2,)); g=g*a[...,1]
        o=a[...,0] if i==0 else o+a[...,0]*g
    return o
wash=Wash(); trail=None; lay=wk.rel; m0=m1=None; frame=0; nxt=T0; eta0=wk.eta.copy(); t=0.0; tm=-1
k=0; ts=time.time(); log=[]
while t<T1:
    if k%2==0: m0=m1 if m1 is not None else sea.heights(t); m1=sea.heights(t+2*DT); f=0.0
    else: f=0.5
    on=max(0.0,t-ENGINE); go=np.clip(on/2.5,0,1)
    b.rps=(4.0*np.clip(on/1.0,0,1)+5.0*np.clip((on-1.5)/4,0,1)) if on>0 else 0; b.prop+=2*np.pi*b.rps*DT
    vt=1.8*np.clip((on-1.0)/3,0,1); b.v+=(vt-b.v)*DT/2.6 if on>0 else (0.04-b.v)*DT
    b.yaw+=DT*np.radians(0.5)*np.sin(t*0.21) if on<=0 else 0
    c,s=np.cos(b.yaw),np.sin(b.yaw); b.x+=b.v*c*DT; b.y+=b.v*s*DT
    hts=lambda x,y,tt:(samp(m0,x,y,1)*(1-f)+samp(m1,x,y,1)*f)+sea.swell(x,y,tt)[0]
    if BOAT:
        X=b.x+ss*c-rr*s; Y=b.y+ss*s+rr*c; e=hts(X,Y,t); mean=(wt*e).sum(); pit=(wt*e*ss).sum()/Ip; rol=(wt*e*rr).sum()/Ir
        for n,(dn,force,T,z) in dict(h=('dh',mean,1.7,0.28),p=('dp',pit,1.6,0.30),r=('dr',rol*0.9,2.4,0.10)).items():
            w=2*np.pi/T; a=w*w*(force-getattr(b,n))-2*z*w*getattr(b,dn); setattr(b,dn,getattr(b,dn)+a*DT); setattr(b,n,getattr(b,n)+getattr(b,dn)*DT)
        MY=min(b.y,11.0); rx,ry=wk.rel(b.x,b.y); RX,RY=np.broadcast_arrays(rx,ry); near=(np.abs(RX)<3.4)&(np.abs(RY)<3.4)
        xi=RX[near];yi=RY[near]; sb=xi*c+yi*s; rb=-xi*s+yi*c; d=hull.bottoms(sb[None],rb[None])[0]; ins=np.clip(d/0.12,0,1)
        target=0.5*(b.h+b.p*sb+b.r*rb-hts(b.x+xi,b.y+yi,t))-d*0.7; target=np.where(ins>0,target,0)
        E=wk.eta[near]; ve=(E-eta0[near])/DT; vh=b.dh+b.dp*sb+b.dr*rb
        press=np.zeros_like(wk.eta); grow=min(1,t/4)
        press[near]=ins*np.clip((MY+9-b.y)/2,0,1)*(-target*grow+0.4*(E-target*grow)+0.8/G*ve)
        eta0=wk.eta
        mx,my=wk.rel(b.x,MY); r=np.maximum(np.abs(mx),np.abs(my)); keep=(1-0.08*np.clip((r-10.6)/2.2,0,1)**2).astype(np.float32)
        # the boils of the wash, and the short waves that the hull and the churned water put down
        wk.calm*=np.float32(1-DT/45)*keep.astype(np.float32)**0.5
        lee=NE*0; NX,NY=RX[near],RY[near]; lee[near]=np.exp(-(np.maximum(np.abs(NX*c+NY*s)-2.0,0)/0.7)**2-(np.maximum(np.abs(-NX*s+NY*c)-0.8,0)/1.2)**2)*0.75
        wk.calm+=(np.maximum(lee.astype(np.float32),wk.calm)-wk.calm)*np.float32(DT/0.6)
        if on>0:
            if trail is None: trail=(round(b.x*64)/64,round(b.y*64)/64,c,s)
            if b.y<17: wash.emit((b.x-trail[0])*trail[2]+(b.y-trail[1])*trail[3],b.rps,b.prop,b.v,b.h-2.68*b.p,on,DT)
            wash.step(DT)
            for q in range(rng.poisson(BOILS*go*DT) if b.y<18 else 0):
                back=2.9+rng.exponential(2.2); side=rng.normal(0,0.22+0.07*back); px=b.x-back*c-side*s; py=b.y-back*s+side*c
                gx,gy=wk.rel(px,py); R=rng.uniform(0.14,0.42); wk.phi+=np.float32(rng.normal(0,BOIL))*(np.exp(-gx**2/(2*R*R))*np.exp(-gy**2/(2*R*R))*np.exp(-(back-2.9)/4)).astype(np.float32)
            for back,wide in ((2.6,0.55),(3.4,0.65),(4.4,0.8)) if b.y<20 else ():
                gx,gy=wk.rel(b.x-back*c,b.y-back*s); wk.calm+=(np.maximum(0.88*go*np.exp(-(gx**2+gy**2)/wide**2).astype(np.float32),wk.calm)-wk.calm)*np.float32(min(1,DT*8))
        wk.step(press,keep)
    t+=DT;k+=1
    if t>=nxt-1e-9 and t>=T0:
        w=dict(pic=np.zeros((1,1,3),np.float16)) if trail is None else dict(zip(('pic','all','trail','side'),(*[q.astype(np.float16) for q in wash.picture(True)],np.array(trail),1.0 if trail[3]>0 else -1.0)))
        np.savez('%s/%04d.npz'%(out,frame),t=t,eta=wk.eta.astype(np.float16),calm=wk.calm.astype(np.float16),b=np.array([b.x,b.y,b.yaw,b.v,b.h,b.p,b.r,b.prop,b.rps,b.x,min(b.y,11.0)]),**w); frame+=1; nxt+=STILL or 1/FPS
        if frame%30==1: print('t %.1f frame %d  %.0fs  boat x %.2f y %.2f v %.2f heave %.3f pitch %.1f roll %.1f  eta %.3f %.3f parcels %d'%(t,frame,time.time()-ts,b.x,b.y,b.v,b.h,np.degrees(b.p),np.degrees(b.r),wk.eta.min(),wk.eta.max(),(wash.P[:,3]>0).sum()),flush=True)
