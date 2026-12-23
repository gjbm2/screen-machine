import numpy as np
from PIL import Image,ImageDraw
W,H=1.66,.93; X,Y=768,432; SIG=np.array([.20,.085,.055]); VEIL=np.array([.012,.115,.26])
def ell(o,d,c,ax,R):  # R rows=local axes; returns t,n
    oo=(o-c)@R.T/ax; dd=d@R.T/ax
    A=(dd*dd).sum(-1);B=(oo*dd).sum(-1);C=(oo*oo).sum(-1)-1;D=B*B-A*C
    t=np.where(D>0,(-B-np.sqrt(np.maximum(D,0)))/A,np.inf); t=np.where(t>1e-3,t,np.inf)
    p=oo+dd*np.where(np.isfinite(t),t,0)[...,None]; n=(p/ax)@R; n/=np.linalg.norm(n,axis=-1,keepdims=True)+1e-9
    return t,n
def shark(c,L,yaw,wing=1.):
    f=np.array([np.cos(yaw),0,np.sin(yaw)]);u=np.array([0,1,0]);r=np.cross(f,u);R=np.stack([f,u,r]);c=np.array(c,float);S=[]
    S.append((c,np.array([.48,.075,.07])*L,R)); S.append((c-f*.46*L+u*.05*L,np.array([.035,.13,.008])*L,R))
    S.append((c+u*.09*L+f*.03*L,np.array([.05,.07,.006])*L,R))
    for s in(1,-1):
        a=s*1.0; f2=np.cos(a)*r*1+(-.5)*f*s; f2/=np.linalg.norm(f2); fx=np.cross(u,f2)
        S.append((c+f*.16*L+r*s*.15*L-u*.03*L,np.array([.14,.008,.045])*L*np.array([wing,1,1]),np.stack([(r*s*.85-f*.5)/np.linalg.norm(r*s*.85-f*.5),u,np.cross((r*s*.85-f*.5)/np.linalg.norm(r*s*.85-f*.5),u)])))
    return S
def water(o,d,objs,surf,floor=None):
    """shade rays in water: o,d (..,3)"""
    best=np.full(d.shape[:-1],np.inf);col=np.zeros(d.shape)
    ts=np.where(d[...,1]>1e-4,(surf-o[...,1])/np.maximum(d[...,1],1e-4),np.inf)
    p=o+d*np.minimum(ts,200)[...,None]; w=.5+.5*np.sin(p[...,0]*2.1+1.7*np.sin(p[...,2]*1.3))*np.sin(p[...,2]*2.7+p[...,0]*.8)
    win=1/(1+np.exp(-(np.degrees(np.arcsin(np.clip(d[...,1],0,1)))-41)/3)); s=np.array([.25,.62,.78])*(.35+1.1*w)[...,None]*(.45+1.2*win)[...,None]
    m=ts<best;best=np.where(m,ts,best);col=np.where(m[...,None],s,col)
    if floor is not None:
        tf=np.where(d[...,1]<-1e-4,(floor-o[...,1])/np.minimum(d[...,1],-1e-4),np.inf);m=tf<best;best=np.where(m,tf,best);col=np.where(m[...,None],np.array([.42,.46,.42]),col)
    for c,ax,R in objs:
        t,n=ell(o,d,c,ax,R);m=t<best;best=np.where(m,t,best)
        l=np.clip(n[...,1],0,1)[...,None]*np.array([.30,.42,.48])+np.array([.10,.17,.22]); alb=np.where(n[...,1:2]<-.1,.75,.34);col=np.where(m[...,None],l*alb*1.3,col)
    T=np.exp(-SIG*np.minimum(best,300)[...,None]); up=np.clip(.75+1.1*d[...,1:2],.3,2.2)
    return col*T+VEIL*up*(1-T)
def refr(d,n,eta):  # n against d
    c=-(d*n).sum(-1,keepdims=True);k=np.maximum(1-eta*eta*(1-c*c),0);r=eta*d+(eta*c-np.sqrt(k))*n;return r/np.linalg.norm(r,axis=-1,keepdims=True)
def rays(eye,cy):
    x=(np.arange(X)+.5)/X*W-W/2;y=cy+H/2-(np.arange(Y)+.5)/Y*H;gx,gy=np.meshgrid(x,y);P=np.stack([gx,gy,np.zeros_like(gx)],-1);e=np.array(eye,float);d=P-e;return P,d/np.linalg.norm(d,axis=-1,keepdims=True)
def out(c,n):
    c=np.clip(c,0,None);c=c*1.9;c=c/(1+.35*c);Image.fromarray((np.clip(c,0,1)**(1/2.2)*255).astype('uint8')).save(n)
def tunnel(name,eye,cy,axis,R,bench,surf,objs,rib=2.4,tilt=0,yawT=0):
    P,d=rays(eye,cy)
    if tilt:
        a=np.radians(tilt);M=np.array([[1,0,0],[0,np.cos(a),np.sin(a)],[0,-np.sin(a),np.cos(a)]]).T;d=d@M.T;P=np.broadcast_to(np.array(eye,float),d.shape)
    if yawT:
        a=np.radians(yawT);M=np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]]);d=d@M.T;P=np.broadcast_to(np.array(eye,float),d.shape)
    ox,oy=P[...,0],P[...,1]-axis;A=d[...,0]**2+d[...,1]**2;B=ox*d[...,0]+oy*d[...,1];C=ox**2+oy**2-R*R
    t=(-B+np.sqrt(np.maximum(B*B-A*C,0)))/np.maximum(A,1e-9);h=P+d*t[...,None]
    n=np.stack([-(h[...,0])/R,-(h[...,1]-axis)/R,np.zeros_like(t)],-1);dw=refr(d,n,1/1.34);col=water(h,dw,objs,surf,-1.5)
    c=np.clip(-(d*n).sum(-1),0,1);fr=.04+.96*(1-c)**5;col=col*(1-fr)[...,None]+fr[...,None]*np.array([.02,.05,.08])
    z=-h[...,2];r=(np.abs((z%rib)-rib/2)<.05);col=np.where(r[...,None],np.array([.006,.012,.018]),col)
    tf=np.where(d[...,1]<0,-P[...,1]/np.minimum(d[...,1],-1e-5),np.inf);low=(h[...,1]<bench)
    hp=P+d*np.minimum(tf,99)[...,None]; col=np.where(low[...,None],np.array([.004,.008,.012]),col)
    fl=(tf<t);col=np.where(fl[...,None],np.array([.006,.02,.035])*(1+.8*np.sin(hp[...,2]*2))[...,None],col)
    out(col,name)
def hall(name,eye,cy,G,objs,people,win,surf,fl,rail=True):
    P,d=rays(eye,cy);t=(-G-P[...,2])/d[...,2];h=P+d*t[...,None];n=np.zeros_like(d);n[...,2]=1;dw=refr(d,n,1/1.34);col=water(h,dw,objs,surf,-1.2)
    seam=(np.abs((h[...,0]+1.6)%3.2-1.6)<.02);col=np.where(seam[...,None],col*.75,col)
    inw=(np.abs(h[...,0])<win[0])&(h[...,1]<win[2])&(h[...,1]>win[1]);col=np.where(inw[...,None],col,np.array([.0025,.005,.008]))
    tf=np.where(d[...,1]<0,-P[...,1]/np.minimum(d[...,1],-1e-5),np.inf);hp=P+d*np.minimum(tf,99)[...,None]
    g=np.exp(-np.clip(G+hp[...,2],0,30)/2.2);fm=tf<t;col=np.where(fm[...,None],np.array([.004,.035,.07])*g[...,None]+.0015,col)
    I=np.eye(3)
    for (x,z,ht) in people:
        for c,ax in(((x,ht*.93,z),(.085,.12,.1)),((x,ht*.68,z),(.21,ht*.17,.14)),((x-.09,ht*.28,z),(.085,ht*.30,.1)),((x+.09,ht*.28,z),(.085,ht*.30,.1)),((x-.24,ht*.64,z),(.045,ht*.16,.06)),((x+.24,ht*.64,z),(.045,ht*.16,.06))):
            tt,nn=ell(P,d,np.array(c),np.array(ax),I);m=tt<np.minimum(t,tf+.05);rim=np.clip(1-np.abs(nn[...,2]),0,1)**6;col=np.where(m[...,None],np.array([.002,.03,.06])*rim[...,None]+.0012,col)
    out(col,name)
# tunnels
S=lambda *a,**k:shark(*a,**k)
axis=1.0
sh=S((.4,3.1,-5.2),2.4,.25)+S((-2.6,3.6,-8),2.2,2.6)+S((2.9,2.4,-6.5),2.3,1.2)+S((-.6,4.3,-11),2.5,3.3)
tunnel('A_level.png',(0,1.55,2.75),1.55,axis,1.4,.75,6.,sh)
tunnel('A_low.png',(0,1.2,2.75),2.07,axis,1.4,.75,6.,sh)
sh2=S((.2,3.0,-2.6),2.4,.5)+S((-1.6,3.7,-4),2.2,2.2)+S((1.7,3.9,-4.6),2.4,2.9)
tunnel('C_up35.png',(0,1.2,0),0.465*0+1.2,axis,1.4,.75,6.,sh2,tilt=0) if 0 else None
P=None
def up(name,tilt,yaw,objs):
    e=(0,1.3,0); global rays; old=rays
    def r2(eye,cy):
        x=(np.arange(X)+.5)/X*W-W/2;y=H/2-(np.arange(Y)+.5)/Y*H;gx,gy=np.meshgrid(x,y);d=np.stack([gx,gy,np.full_like(gx,-1.6)],-1);d/=np.linalg.norm(d,axis=-1,keepdims=True);return np.broadcast_to(np.array(e,float),d.shape),d
    rays=r2;tunnel(name,e,0,axis,1.4,.75,6.,objs,tilt=tilt,yawT=yaw);rays=old
up('C_up38.png',38,0,sh2)
rng=np.random.default_rng(4)
ppl=[(-3.4,-10.8,1.72),(-3.0,-10.9,1.15),(-.9,-11.2,1.78),(1.9,-10.2,1.66),(2.35,-10.4,1.8),(3.3,-11.1,1.62)]
ws=S((.3,3.4,-18.5),8.,.18,wing=1.2)+S((3.4,1.9,-20),2.2,2.9)+S((-3.1,4.9,-22),2.2,.3)
fish=[(np.array([-2.6+rng.normal()*.9,1.6+rng.normal()*.35,-17+rng.normal()*1.2]),np.array([.16,.05,.03]),np.eye(3)) for _ in range(45)]
hall('H_mid.png',(0,2.45,2.75),2.45,12.,ws+fish,ppl,(11,.45,7.5),7.2,0)
hall('H_two.png',(0,2.3,2.75),2.45,12.,ws+fish,[(1.7,-10.9,1.75),(2.2,-10.8,1.12)],(3.9,.5,4.75),7.2,0)
ims=['A_level.png','A_low.png','C_up38.png','H_mid.png','H_two.png'];s=Image.new('RGB',(X*2,(Y+18)*3))
for i,n in enumerate(ims):
    q=((i%2)*X,(i//2)*(Y+18));s.paste(Image.open(n),q);ImageDraw.Draw(s).text((q[0]+5,q[1]+Y+3),n,fill='white')
s.save('sheet.png')
