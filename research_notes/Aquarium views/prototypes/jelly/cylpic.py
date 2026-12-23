# CPU sketch only: moon-jelly stand-ins in a round tank, a wide round tank and a flat window, same animals, true refraction.
import numpy as np, sys
from PIL import Image
W,H=960,540; SW,SH=1.66,.934; D=2.75; NW,NP=1.34,1.49
def norm(v): return v/np.linalg.norm(v,axis=-1,keepdims=True)
def refr(d,n,r):
    c=-(d*n).sum(-1,keepdims=True); n=np.where(c<0,-n,n); c=abs(c)
    return r*d+(r*c-np.sqrt(np.maximum(1-r*r*(1-c*c),0)))*n
X,Y=np.meshgrid((np.arange(W)+.5)/W*SW-SW/2,SH/2-(np.arange(H)+.5)/H*SH)
def cylhit(p,d,R,far=False):          # axis vertical at origin; z towards viewer
    a=d[...,0]**2+d[...,2]**2; b=p[...,0]*d[...,0]+p[...,2]*d[...,2]; c=p[...,0]**2+p[...,2]**2-R*R
    q=b*b-a*c; s=(-b+(1 if far else -1)*np.sqrt(np.maximum(q,0)))/a
    return s,q>0
def bells(rng,n,R,box=None):
    out=[]; k=0
    while len(out)<n and k<9000:
        k+=1
        if box: p=np.array([rng.uniform(-box[0],box[0]),rng.uniform(-.55,.55),rng.uniform(-box[1],0)])
        else:
            r=R*.80*np.sqrt(rng.random()); a=rng.uniform(0,6.283); p=np.array([r*np.cos(a),rng.uniform(-.55,.55),r*np.sin(a)])
        if all(np.linalg.norm(p-o[0])>.17 for o in out):
            ax=norm(rng.normal(0,.55,3)+[0,1,0]*np.array(1.)); out.append((p,ax,rng.uniform(.055,.095)))
    return out
def tankpic(kind,R,n,lamp,wallc,seed=4):
    rng=np.random.default_rng(seed); eye=np.array([0,0,D+(R+.03 if kind=='cyl' else 0)])
    front=(R+.03) if kind=='cyl' else 0
    P=np.stack([X,Y,np.full_like(X,front)],-1); d=norm(P-eye); o=np.broadcast_to(eye,d.shape).copy()
    img=np.zeros((H,W,3)); lamp=np.array(lamp); 
    if kind=='cyl':
        s,ok=cylhit(o,d,R+.03); p=o+s[...,None]*d; n1=p*[1,0,1]/(R+.03); F=.02+.98*(1-np.clip(-(d*n1).sum(-1),0,1))**5
        d1=refr(d,n1,1/NP); s,ok2=cylhit(p,d1,R); p=p+s[...,None]*d1; d2=refr(d1,p*[1,0,1]/R,NP/NW); s,_=cylhit(p,d2,R,True); L=s; ok=ok&ok2
    else:
        p=P; d2=refr(d,np.array([0,0,1.]),1/NW); L=(-.9-p[...,2])/d2[...,2]; ok=np.ones((H,W),bool); F=np.full((H,W),.02)
    # water glow: lamps above, falling off downward
    m=p+d2*(L*.5)[...,None]
    glow=np.exp((m[...,1]-.6)*1.5)*np.clip(L/ (2*R if kind=='cyl' else .9),0,1.2)
    img+=glow[...,None]*lamp*.30
    T=np.ones((H,W)); J=np.zeros((H,W,3))
    for c,ax,r in sorted(bells(rng,n,R,None if kind=='cyl' else (1.0,.8)),key=lambda b:b[0][2]):
        # shell between two spheres, squashed along ax, upper part only, plus four rings
        S=np.eye(3)-np.outer(ax,ax)*(1-1/.62)
        q=(p-c)@S.T; e=d2@S.T; a=(e*e).sum(-1); b=(q*e).sum(-1)
        dens=np.zeros((H,W))
        for Rr,sg in ((r,1),(r*.93,-1)):
            disc=b*b-a*((q*q).sum(-1)-Rr*Rr); h=np.sqrt(np.maximum(disc,0))/a
            for t in ((-b/a-h),(-b/a+h)):
                pt=q+t[...,None]*e; up=pt@(ax*1.0)
                dens+=np.where((disc>0)&(up>-.18*r),sg*np.where(t<-b/a,-t,t),0)
        dens=np.clip(dens/r,0,1.6)
        t0=-((p-c)@ax)/np.where(abs(d2@ax)<.02,.02,d2@ax); g=p+t0[...,None]*d2-c
        u=norm(np.cross(ax,[.3,.1,1.])); v=np.cross(ax,u); gu,gv=g@u/r,g@v/r; ring=0
        for k in range(4):
            a0=k*np.pi/2+.6; ring=ring+np.exp(-((np.hypot(gu-.36*np.cos(a0),gv-.36*np.sin(a0))-.17)/.05)**2)
        dens=dens*.9+ring*.35
        light=np.exp((c[1]-.6)*.9); k=1-np.exp(-dens*.9); img=img*(1-.25*k[...,None])+k[...,None]*(lamp*.75+.12)*light
    wall=np.array(wallc)*np.exp(-((X/1.3)**2+((Y-.1)/.8)**2))[...,None]
    img=np.where(ok[...,None],img*(1-F[...,None])+F[...,None]*np.array([.25,.25,.28]),wall)
    return np.clip(img,0,1)
enc=lambda x:(255*np.where(x<.0031308,12.92*x,1.055*np.maximum(x,1e-9)**(1/2.4)-.055)).astype(np.uint8)
blue=(.05,.22,.95); viol=(.42,.10,.85)
S=Image.new('RGB',(W*2+8,H*2+8),'white')
for k,a in enumerate((('cyl',.42,13,blue,(.004,.006,.02)),('cyl',.42,13,viol,(.16,.045,.26)),('cyl',.72,30,blue,(.02,.05,.16)),('flat',.9,26,blue,(0,0,0)))):
    S.paste(Image.fromarray(enc(tankpic(*a))),((k%2)*(W+8),(k//2)*(H+8)))
S.save('cylpic.png')
