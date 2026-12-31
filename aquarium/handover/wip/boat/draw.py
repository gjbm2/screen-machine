import numpy as np, sys, os
sys.path.insert(0,'/home/gjbm2/dev/screen-machine')
from numba import njit
from scipy.ndimage import gaussian_filter, map_coordinates
from sea import TILE,TX
import hull
from hull import bottom,halfbeam
from trace import hit,scene
F=dict(fastmath=True,cache=True)
SIG=np.array((0.300,0.150,0.130)); SURF=float(os.environ.get('SURFACE','2.0'))
TINT=np.array((1.02,1.513,1.175)); VT=np.array((0.026,0.200,0.42))*TINT;VM=np.array((0.013,0.052,0.185))*TINT;VL=np.array((0.007,0.028,0.110))*TINT
from aquarium.service import views
_w=views.windows(); WINS={'l':_w['devtest-l'],'r':_w['devtest-r']}

@njit(**F)
def bil(m,u,v):
    n=m.shape[0]; o=np.empty((u.size,m.shape[2]),np.float32)
    for i in range(u.size):
        a=int(u[i]);b=int(v[i]);fx=u[i]-a;fy=v[i]-b;a%=n;b%=n;a1=(a+1)%n;b1=(b+1)%n
        for c in range(m.shape[2]): o[i,c]=(m[b,a,c]*(1-fx)+m[b,a1,c]*fx)*(1-fy)+(m[b1,a,c]*(1-fx)+m[b1,a1,c]*fx)*fy
    return o
@njit(**F)
def one(m,u,v,o):
    n=m.shape[0]; u%=n; v%=n; a=int(u);b=int(v);fx=u-a;fy=v-b;a%=n;b%=n;a1=(a+1)%n;b1=(b+1)%n
    for c in range(m.shape[2]): o[c]=(m[b,a,c]*(1-fx)+m[b,a1,c]*fx)*(1-fy)+(m[b1,a,c]*(1-fx)+m[b1,a1,c]*fx)*fy
@njit(**F)
def patch(m0,m1,m2,T,TXA,wake,wd,sw,swp,bx,by,ex,ey,sa,sb,x0,y0,d,nx,ny):
    """The moved surface on a world grid: height, slopes, calm. wake: eta, slopes x y, calm."""
    G=np.zeros((nx,ny,4),np.float32); a=np.empty(6,np.float32);b=a.copy();c=a.copy();w=np.empty(4,np.float32); n=m0.shape[0]
    fine=1.0 if d<0.05 else 0.6
    for i in range(nx):
        X_=x0+i*d-ex; j0=max(0,int((ey+sa*X_-1.2-y0)/d)); j1=min(ny,int((ey+sb*X_+1.2-y0)/d))
        for j in range(j0,j1):
            x=x0+i*d;y=y0+j*d;px=x;py=y
            if abs(x-bx)<12.8 and abs(y-by)<12.8: one(wake,x/wd-0.5,y/wd-0.5,w)
            else: w[0]=0;w[1]=0;w[2]=0;w[3]=0
            q=1-w[3]
            for it in range(3):
                one(m0,(px*TXA[0,0]+py*TXA[0,1])/T[0]*n,(-px*TXA[0,1]+py*TXA[0,0])/T[0]*n,a)
                one(m1,(px*TXA[1,0]+py*TXA[1,1])/T[1]*n,(-px*TXA[1,1]+py*TXA[1,0])/T[1]*n,b)
                one(m2,(px*TXA[2,0]+py*TXA[2,1])/T[2]*n,(-px*TXA[2,1]+py*TXA[2,0])/T[2]*n,c)
                g=a[5]*b[5]; g1=g*(0.35+0.65*q); g2=g*q*fine
                if it<2: px=x-(a[1]+b[1]*g1+c[1]*g2); py=y-(a[2]+b[2]*g1+c[2]*g2)
            ph=sw[3]*(sw[0]*x+sw[1]*y)-swp; am=sw[2]
            G[i,j,0]=a[0]+b[0]*g1+c[0]*g2+w[0]+am*np.sin(ph)
            k=am*sw[3]*np.cos(ph)
            G[i,j,1]=a[3]+b[3]*g1+c[3]*g2+w[1]+k*sw[0]; G[i,j,2]=a[4]+b[4]*g1+c[4]*g2+w[2]+k*sw[1]; G[i,j,3]=w[3]
    return G
@njit(**F)
def at(G,x0,y0,d,x,y,o):
    u=(x-x0)/d; v=(y-y0)/d; nx,ny=G.shape[0],G.shape[1]
    if u<0 or v<0 or u>=nx-1 or v>=ny-1: return False
    a=int(u);b=int(v);fx=u-a;fy=v-b
    for c in range(4): o[c]=(G[a,b,c]*(1-fy)+G[a,b+1,c]*fy)*(1-fx)+(G[a+1,b,c]*(1-fy)+G[a+1,b+1,c]*fy)*fx
    return True
@njit(**F)
def sst(a,b,x):
    t=min(max((x-a)/(b-a),0.0),1.0); return t*t*(3-2*t)
@njit(**F)
def veil(dx,dy,dz,sun,sky,o):
    a=sst(-0.12,0.12,dz); b=sst(0.08,0.50,dz); h=np.sqrt(dx*dx+dy*dy)+1e-6; s=1+0.44*(dx*sun[0]+dy*sun[1])/h
    for c in range(3):
        v=VL[c]+(VM[c]-VL[c])*a; o[c]=(v+(VT[c]-v)*b)*sky*s
@njit(**F)
def hull_hit(ox,oy,oz,dx,dy,dz,tmax,B,M,turn,st):
    """Nearest of the boat's triangles along a ray. B: x y c s heave pitch roll prop rps. Returns t, 0 nothing 1 boat 2 propeller, triangle, u, v."""
    c,s=B[2],B[3]; X=ox-B[0];Y=oy-B[1]; a0=X*c+Y*s;b0=-X*s+Y*c; a1=dx*c+dy*s;b1=-dx*s+dy*c
    z0=oz-SURF-(B[4]+B[5]*a0+B[6]*b0); z1=dz-B[5]*a1-B[6]*b1
    t0,t1=0.0,tmax
    for o,d,lo,hi in ((a0,a1,-3.25,3.05),(b0,b1,-1.12,1.12),(z0,z1,-0.75,0.75)):
        if abs(d)<1e-9:
            if o<lo or o>hi: return tmax,0,-1,0.0,0.0
            continue
        p=(lo-o)/d;q=(hi-o)/d; t0=max(t0,min(p,q));t1=min(t1,max(p,q))
    if t1<=t0: return tmax,0,-1,0.0,0.0
    t,k,u,v=hit(M[0],M[1],M[2],a0,b0,z0,a1,b1,z1,tmax,False,st); w=1 if k>=0 else 0
    s0=a0+a1*t0;s1=a0+a1*min(t1,t)
    if min(s0,s1)>-2.55 or max(s0,s1)<-2.85: return t,w,k,u,v
    g=B[7]-turn*6.2832*B[8]/60; cg,sg=np.cos(g),np.sin(g); bb=b0;zz=z0+0.37            # the propeller, blurred over a sixtieth of a second
    t2,k2,u2,v2=hit(M[5],M[6],M[7],a0+2.68,bb*cg+zz*sg,-bb*sg+zz*cg,a1,b1*cg+z1*sg,-b1*sg+z1*cg,t,False,st)
    if k2>=0: return t2,2,k2,u2,v2
    return t,w,k,u,v
@njit(**F)
def foot(x,y,B):
    X=x-B[0];Y=y-B[1]
    if X*X+Y*Y>9: return False
    return bottom(X*B[2]+Y*B[3],-X*B[3]+Y*B[2])>0
@njit(**F)
def noise2(x,y):
    a=np.floor(x);b=np.floor(y);fx=x-a;fy=y-b;fx=fx*fx*(3-2*fx);fy=fy*fy*(3-2*fy)
    h=lambda i,j:(np.sin(i*127.1+j*311.7)*43758.5453)%1.0
    return (h(a,b)*(1-fx)+h(a+1,b)*fx)*(1-fy)+(h(a,b+1)*(1-fx)+h(a+1,b+1)*fx)*fy
@njit(**F)
def hull_light(px,py,pz,w,tri,u,v,dirx,diry,dirz,B,sun,sunl,sky,G1,g1,tmp,M,o,st):
    """The light that leaves the boat at p: its painted colour times what falls there."""
    c,s=B[2],B[3]; X=px-B[0];Y=py-B[1];sa=X*c+Y*s;ra=-X*s+Y*c;za=pz-SURF-(B[4]+B[5]*sa+B[6]*ra); q=1-u-v
    A=M[3][tri] if w==1 else M[8][tri]; mt=M[4][tri] if w==1 else 3
    ns=A[0]*q+A[3]*u+A[6]*v;nr=A[1]*q+A[4]*u+A[7]*v;nz=A[2]*q+A[5]*u+A[8]*v
    if w==2: cg,sg=np.cos(B[7]),np.sin(B[7]); nr,nz=nr*cg-nz*sg,nr*sg+nz*cg
    l=np.sqrt(ns*ns+nr*nr+nz*nz)+1e-9;ns/=l;nr/=l;nz/=l; nx=ns*c-nr*s;ny=ns*s+nr*c
    if nx*dirx+ny*diry+nz*dirz>0.05 and mt!=5: nx,ny,nz,ns,nr=-nx,-ny,-nz,-ns,-nr
    tx=M[10]; H,W=tx.shape[0],tx.shape[1]; U=(A[9]*q+A[11]*u+A[13]*v)*W-0.5; V=(A[10]*q+A[12]*u+A[14]*v)*H-0.5; i=min(max(int(U),0),W-2);j=min(max(int(V),0),H-2);fu=min(max(U-i,0.0),1.0);fv=min(max(V-j,0.0),1.0)
    rs=(max(abs(ra),halfbeam(min(max(sa,-2.79),2.75)))+0.10)*(1.0 if ra>0 else -1.0); at(G1,g1[0],g1[1],g1[2],B[0]+sa*c-rs*s,B[1]+sa*s+rs*c,tmp); dep=max(tmp[0]-(pz-SURF),0.0)          # below the water as it is here now
    nl=max(nx*sun[0]+ny*sun[1]+nz*sun[2],0.0); lit=0.0
    if nl>0.01:
        t,k,uu,vv=hit(M[0],M[1],M[2],sa+ns*.004,ra+nr*.004,za+nz*.004,sun[0]*c+sun[1]*s,-sun[0]*s+sun[1]*c,sun[2],1.2,True,st)
        if k<0:
            fx=px+sun[0]*dep;fy=py+sun[1]*dep;e=0.045; at(G1,g1[0],g1[1],g1[2],fx+e,fy,tmp);a1=tmp[1];at(G1,g1[0],g1[1],g1[2],fx-e,fy,tmp);a2=tmp[1];at(G1,g1[0],g1[1],g1[2],fx,fy+e,tmp);a3=tmp[2];at(G1,g1[0],g1[1],g1[2],fx,fy-e,tmp);a4=tmp[2]
            lit=1.15*nl*min(1/max(abs(1+0.25*dep*(a1-a2+a3-a4)/(2*e)),0.22),4.0)            # the sun, gathered and spread by the waves above
    glow=0.9*np.exp(-dep/0.018)                                                       # skylight at the very edge of the water
    for k in range(3):
        al=(tx[j,i,k]*(1-fu)+tx[j,i+1,k]*fu)*(1-fv)+(tx[j+1,i,k]*(1-fu)+tx[j+1,i+1,k]*fu)*fv
        o[k]=al*((A[15+k]*q+A[18+k]*u+A[21+k]*v)*sky+sunl*lit*np.exp(-SIG[k]*dep)+glow*sky*(0.8,1.0,1.05)[k])
@njit(**F)
def tri3(O,x,y,z):
    """The table of how much daylight the boat keeps off: along, across (one side), depth."""
    a=(x+5)*4;b=abs(y)*4;c=z*5
    if a<0 or b<0 or c<0 or a>=O.shape[0]-1 or b>=O.shape[1]-1 or c>=O.shape[2]-1: return 0.0
    i=int(a);j=int(b);k=int(c);f=a-i;g=b-j;h=c-k; r=0.0
    for p in range(2):
        for q in range(2):
            for s in range(2): r+=O[i+p,j+q,k+s]*(f if p else 1-f)*(g if q else 1-g)*(h if s else 1-h)
    return r
def shade_table():
    """Share of the light from above, half of it sun and half sky through the window over the water, that the hull stops at each point under it."""
    rng=np.random.default_rng(0); n=600; ct=1-(1-0.6613)*np.random.default_rng(1).random(n); ph=rng.uniform(0,6.283,n); st=np.sqrt(1-ct*ct); dx=st*np.cos(ph)/ct;dy=st*np.sin(ph)/ct; sx,sy=rng.normal(0,0.10,(2,n))
    S_,R_,Z_=np.meshgrid(np.arange(41)/4-5,np.arange(17)/4,np.arange(20)/5,indexing='ij'); O=np.zeros(S_.shape,np.float32)
    for m in range(n):
        for ax,ay in ((dx[m],dy[m]),(sx[m],sy[m])): O+=(hull.bottoms((S_+ax*Z_).reshape(-1,1),(R_+ay*Z_).reshape(-1,1)).reshape(S_.shape)>0)*0.5/n
    return O
DIM=0.6                 # of the water's own light at a place, the share that came straight down to it
@njit(**F)
def plume(W,H,eye,ll,lr,ul,B,O,D0,sun):
    """What the picture loses because the water under the boat stands in its shade."""
    o=np.zeros((H,W,3),np.float32); v=np.empty(3); c,s=B[2],B[3]
    for iy in range(H):
        for ix in range(W):
            u=(ix+0.5)/W;w=1-(iy+0.5)/H; gx=ll[0];gy=ll[1]+(lr[1]-ll[1])*u;gz=ll[2]+(ul[2]-ll[2])*w; dx=gx-eye[0];dy=gy-eye[1];dz=gz-eye[2];l=np.sqrt(dx*dx+dy*dy+dz*dz);dx/=l;dy/=l;dz/=l
            X=gx-B[0];Y=gy-B[1]; a0=X*c+Y*s;b0=-X*s+Y*c;a1=dx*c+dy*s;b1=-dx*s+dy*c; t0,t1=0.0,min(D0[iy,ix],24.0)
            for p,q,h in ((a0,a1,5.0),(b0,b1,3.9)):
                if abs(q)<1e-6: continue
                m=(-h-p)/q;n=(h-p)/q; t0=max(t0,min(m,n));t1=min(t1,max(m,n))
            if t1<=t0: continue
            veil(dx,dy,dz,sun,1.0,v); dt=(t1-t0)/24; j=((ix*7+iy*13)%16+0.5)/16
            for i in range(24):
                t=t0+(i+j)*dt; z=SURF-(gz+dz*t)
                if z<0.0: continue
                q=tri3(O,a0+a1*t,b0+b1*t,z)
                if q>0:
                    for k in range(3): o[iy,ix,k]+=v[k]*SIG[k]*np.exp(-SIG[k]*t)*q*dt
    return o
@njit(**F)
def pixels(FAR,W,H,spp,seed,eye,ll,lr,ul,G1,g1,G2,g2,B,show,sun,sunl,sky,K,mir,steep,soft,hmin,hmax,M):
    np.random.seed(seed)
    sk=np.empty(96,np.int32); img=np.zeros((H,W,4),np.float32); v=np.empty(3);r3=np.empty(3);o=np.empty(4,np.float32);tmp=np.empty(4,np.float32); L=np.empty(3)
    for iy in range(H):
        for ix in range(W):
            done=0; p0=0.0;p1=0.0;p2=0.0
            for q in range(spp):
                u=(ix+((q*2+q//2)%spp+np.random.random())/spp)/W; w=1-(iy+(q%2+np.random.random())*0.5)/H
                gx=ll[0]+(lr[0]-ll[0])*u+(ul[0]-ll[0])*w;gy=ll[1]+(lr[1]-ll[1])*u+(ul[1]-ll[1])*w;gz=ll[2]+(lr[2]-ll[2])*u+(ul[2]-ll[2])*w
                dx=gx-eye[0];dy=gy-eye[1];dz=gz-eye[2];l=np.sqrt(dx*dx+dy*dy+dz*dz);dx/=l;dy/=l;dz/=l
                hit=0;t=60.0; T=60.0; rock=K[iy,ix,3]; top=(SURF+hmin-gz)/max(dz,1e-6) if dz>0 else 60.0
                if dz>0.02 and top<rock:
                    ta=(SURF+hmin-gz)/dz; tb=(SURF+hmax-gz)/dz; tb=min(tb,60.0); st=0.12/max(dz,0.05)*0.25; t=ta; prev=ta
                    while t<tb:
                        x=gx+dx*t;y=gy+dy*t
                        ok=at(G1,g1[0],g1[1],g1[2],x,y,o)
                        if not ok: ok=at(G2,g2[0],g2[1],g2[2],x,y,o)
                        if not ok: o[0]=0;o[1]=0;o[2]=0;o[3]=0
                        if gz+dz*t-SURF>=o[0] and not (show and foot(x,y,B)):
                            a=prev;b=t
                            for i in range(5):
                                m=0.5*(a+b);x=gx+dx*m;y=gy+dy*m
                                if not at(G1,g1[0],g1[1],g1[2],x,y,o):
                                    if not at(G2,g2[0],g2[1],g2[2],x,y,o): o[0]=0;o[1]=0;o[2]=0;o[3]=0
                                if gz+dz*m-SURF>=o[0]: b=m
                                else: a=m
                            T=b;hit=1;break
                        prev=t;t+=st
                what=0
                if show and rock>2.5:
                    turn=np.random.random(); th,what,ti,tu,tv=hull_hit(gx,gy,gz,dx,dy,dz,T,B,M,turn,sk)
                    if what: T=th
                if what:
                    hull_light(gx+dx*T,gy+dy*T,gz+dz*T,what,ti,tu,tv,dx,dy,dz,B,sun,sunl,sky,G1,g1,tmp,M,L,sk)
                elif hit:
                    x=gx+dx*T;y=gy+dy*T;sx=o[1]*steep;sy=o[2]*steep;n=1/np.sqrt(1+sx*sx+sy*sy);nx=-sx*n;ny=-sy*n;nz=n
                    ci=max(dx*nx+dy*ny+dz*nz,0.0); side=np.sqrt(max(1-ci*ci,1e-6)); rx=dx-2*ci*nx;ry_=dy-2*ci*ny;rz=min(dz-2*ci*nz,-0.03)
                    l=np.sqrt(rx*rx+ry_*ry_+rz*rz);rx/=l;ry_/=l;rz/=l
                    f=0.012*(T+3.6)/9*1.0; sg=np.sqrt(((1-np.exp(-f*f*6))*0.0054+(1-np.exp(-f*f*90))*0.0046+(1-np.exp(-f*f*1400))*0.0058)*steep*steep+soft*soft)
                    zz=(ci-0.6613)/(sg*side); inside=1/(1+np.exp(-1.7*min(max(zz,-8),8)))
                    hw=0
                    if show:
                        hz=o[0]+SURF; q1=o[1]*1.15;q2=o[2]*1.15;m1=1/np.sqrt(1+q1*q1+q2*q2);cj=(-dx*q1-dy*q2+dz)*m1;hx=dx+2*cj*q1*m1;hy=dy+2*cj*q2*m1;hw_=min(dz-2*cj*m1,-0.02)
                        ht,hw,ti,tu,tv=hull_hit(x,y,min(hz,SURF+0.3)-0.004,hx,hy,hw_,14.0,B,M,np.random.random(),sk)
                    if hw: hull_light(x+hx*ht,y+hy*ht,hz+hw_*ht,hw,ti,tu,tv,hx,hy,hw_,B,sun,sunl,sky,G1,g1,tmp,M,r3,sk); dist=ht
                    veil(rx,ry_,rz,sun,sky,v)
                    pt=3.4/-rz; hx=x+rx*pt;hy=y+ry_*pt; pa=0.5+0.5*np.sin(hx*2.1+1.7*np.sin(hy*1.3))*np.sin(hy*2.7+1.3*np.sin(hx*0.9));pa*=pa
                    c2=min(max(ci,0.6613),1.0); ct=np.sqrt(max(1-1.777*(1-c2*c2),0))
                    rs=(1.333*c2-ct)/(1.333*c2+ct);rp=(1.333*ct-c2)/(1.333*ct+c2);thr=inside*(1-0.5*(rs*rs+rp*rp))
                    ax=(dx-ci*nx)/side;ay=(dy-ci*ny)/side;az=(dz-ci*nz)/side;sq=np.sqrt(max(1-ct*ct,0)); mu=(ax*sq+nx*ct)*sun[0]*1.333+(ay*sq+ny*ct)*sun[1]*1.333+(az*sq+nz*ct)*np.sqrt(max(1-1.777*(sun[0]**2+sun[1]**2),0.04)); mu=max(mu,0)
                    for k in range(3):
                        TT=np.exp(-SIG[k]*pt); reef=(0.08,0.07,0.045)[k]+((0.42,0.38,0.30)[k]-(0.08,0.07,0.045)[k])*pa; vm=v[k]*mir*(2.5-2.3*np.sqrt(sst(0.02,0.62,-rz))); mr=vm+(reef*0.9-vm)*TT
                        if hw: e=np.exp(-SIG[k]*dist); mr=r3[k]*e+v[k]*(1-e)
                        ab=(0.62,0.85,1.0)[k]*1.7*sky*(0.22+1.68*sst(0.05,0.85,ct)); ds=1.7*sunl*(0.8*mu**3+3*mu**24+18*mu**400)
                        L[k]=mr+(ab+ds-mr)*thr
                else:
                    for k in range(3): L[k]=0
                img[iy,ix,3]+=min(T,60.0); done+=1; e0=0.0;e1=0.0;e2=0.0
                veil(dx,dy,dz,sun,sky,v)
                for k in range(3):
                    TT=np.exp(-SIG[k]*T); e=L[k]*TT+v[k]*(1-TT+FAR*max(np.exp(-SIG[k]*NEAR_M)-TT,0.0)); img[iy,ix,k]+=e
                    if k==0: e0=e
                    elif k==1: e1=e
                    else: e2=e
                if q==1 and abs(e1-p1)<0.02*(e1+p1) and abs(e2-p2)<0.02*(e2+p2): break        # two looks agree: enough
                p0=e0;p1=e1;p2=e2
            for k in range(4): img[iy,ix,k]/=done
    return img

class Wash:
    """Parcels of propeller wash: x y z, velocity, age, bubble class, weight."""
    RISE=np.array((0.02,0.06,0.11,0.21)); SHARE=np.array((0.34,0.36,0.22,0.08)); LIFE=np.array((40.,18.,60.,60.))
    def __init__(s,rng):
        s.r=rng; s.p=np.empty((0,3));s.v=np.empty((0,3));s.a=np.empty(0);s.c=np.empty(0,int);s.w=np.empty(0);s.up=np.empty(0)
        k=rng.normal(size=(40,3));k/=np.linalg.norm(k,axis=1)[:,None];s.k=k*np.geomspace(3,45,40)[:,None]; s.g=0.0;s.gs=np.zeros(3)
        e=np.cross(rng.normal(size=(40,3)),s.k);s.e=e/np.linalg.norm(e,axis=1)[:,None]*(3/np.linalg.norm(s.k,axis=1)[:,None])**0.33*0.62;s.f=rng.uniform(0,6.3,40)
    def emit(s,b,on,dt):
        s.g+=-s.g*dt/0.12+s.r.normal(0,1)*np.sqrt(2*dt/0.12)*0.9; s.gs+=-s.gs*dt/0.35+s.r.normal(0,1,3)*np.sqrt(2*dt/0.35)
        rate=2000*np.clip(on/2.5,0,1)*(1.0 if on<4 else max(0.45,1-(on-4)/8))*np.exp(s.g-0.4); n=s.r.poisson(rate*dt); c,q=np.cos(b.yaw),np.sin(b.yaw)
        a=s.r.choice(3,n)*2.094-b.prop+s.r.normal(0,0.35,n);R=0.19*np.sqrt(s.r.uniform(0.25,1,n)); side=R*np.cos(a);z=-0.36+R*np.sin(a)+b.h-b.p*2.7
        back=2.8+s.r.uniform(0,0.1,n); p=np.stack([b.x-back*c-side*q,b.y-back*q+side*c,SURF+z],1)
        jet=0.55+0.55*np.clip(on/4,0,1); v=np.empty((n,3)); sw=0.28; j=jet*(1.15-0.5*R/0.17)-b.v*0.35
        v[:,0]=-j*c+sw*np.sin(a)*q;v[:,1]=-j*q-sw*np.sin(a)*c;v[:,2]=sw*np.cos(a)-0.06; v+=s.r.normal(0,0.05,(n,3))+s.gs*0.07
        s.p=np.vstack([s.p,p]);s.v=np.vstack([s.v,v]);s.a=np.r_[s.a,np.zeros(n)];s.c=np.r_[s.c,s.r.choice(4,n,p=s.SHARE)];s.w=np.r_[s.w,s.r.uniform(0.5,1.5,n)];s.up=np.r_[s.up,np.zeros(n)]
    def step(s,dt):
        if not len(s.p): return
        s.a+=dt; s.v*=np.exp(-dt/(0.9+0.5*s.a))[:,None]
        ph=s.p@s.k.T+s.f-0.8*s.a[:,None]; tv=np.sin(ph)@s.e; amp=0.15/(1+s.a/2.0)
        s.p+=(s.v+tv*amp[:,None])*dt; s.p[:,2]+=s.RISE[s.c]*dt*np.clip(s.a/0.5,0,1)
        top=s.p[:,2]>SURF-0.03; s.p[top,2]=SURF-0.03; s.up[top]+=dt
        k=(s.a<s.LIFE[s.c]*1.2)&(s.up<4); s.p,s.v,s.a,s.c,s.w,s.up=s.p[k],s.v[k],s.a[k],s.c[k],s.w[k],s.up[k]
    def layers(s,eye,ll,lr,ul,W,H,hts):
        """Two pictures of how much bubble stands in the way, direct and mirrored in the surface, by three sizes of blur."""
        out=[np.zeros((H,W),np.float32),np.zeros((H,W),np.float32)]
        if not len(s.p): return out
        small=(np.arange(len(s.a))%3==0); rad=np.where(small,0.010+0.010*np.sqrt(s.a),0.030+0.036*np.sqrt(s.a)); wt=s.w*np.exp(-s.a/s.LIFE[s.c])*np.clip(1-s.up/4,0,1)*np.array((0.9,0.8,0.5,0.35))[s.c]*0.00015*np.clip(s.a/0.15,0.2,1)
        w_=lr-ll;h_=ul-ll
        for m in (0,1):
            P=s.p.copy()
            if m: P[:,2]=2*(SURF+hts)-P[:,2]
            d=P-eye; f=(ll[0]-eye[0])/d[:,0]; u=((eye[1]+d[:,1]*f)-ll[1])/w_[1]*W; v=H-((eye[2]+d[:,2]*f)-ll[2])/h_[2]*H
            pix=W/abs(w_[1])*f; sg=rad*pix
            for lo,hi in ((0,1.2),(1.2,2.2),(2.2,3.5),(3.5,5.5),(5.5,9),(9,40)):
                k=(sg>=lo)&(sg<hi)&(u>-40)&(u<W+40)&(v>-40)&(v<H+40)
                if not k.any(): continue
                q=max(1,int(lo/2)); sig=float(np.median(sg[k])); pad=int(4*sig+3*q+3)
                a0=max(-40,(int(np.floor(u[k].min()))-pad)//q*q); a1=min(W+40,int(u[k].max())+pad+1); b0=max(-40,(int(np.floor(v[k].min()))-pad)//q*q); b1=min(H+40,int(v[k].max())+pad+1)
                a0=-40+(a0+40)//q*q; b0=-40+(b0+40)//q*q; hh,ww=(b1-b0)//q+2,(a1-a0)//q+2; iu=((u[k]-a0)/q).astype(int);iv=((v[k]-b0)/q).astype(int)
                g=np.bincount(iv*ww+iu,weights=wt[k]*pix[k]**2/q**2,minlength=hh*ww).reshape(hh,ww).astype(np.float32); g=gaussian_filter(g,sig/q)
                x0,x1,y0,y1=max(a0,0),min(a1,W),max(b0,0),min(b1,H)
                if x1<=x0 or y1<=y0: continue
                if q>1: g=bigger(g,y1-y0,x1-x0,(y0-b0)/q,(x0-a0)/q,1.0/q)
                else: g=g[y0-b0:y1-b0,x0-a0:x1-a0]
                out[m][y0:y1,x0:x1]+=g
        return out

@njit(**F)
def bigger(g,h,w,y0,x0,d):
    """Straight-line enlarging, as map_coordinates(order=1): one value every d of g's cells, from (y0, x0)."""
    o=np.empty((h,w),np.float32); H,W=g.shape
    for i in range(h):
        y=y0+i*d; a=min(max(int(y),0),H-2); f=y-a
        for j in range(w):
            x=x0+j*d; b=min(max(int(x),0),W-2); e=x-b
            o[i,j]=(g[a,b]*(1-e)+g[a,b+1]*e)*(1-f)+(g[a+1,b]*(1-e)+g[a+1,b+1]*e)*f
    return o
@njit(**F)
def near3(g,h,w,q):
    """Enlarged q times, straight lines between the middles of the cells, the edge kept."""
    H,W=g.shape[:2]; o=np.empty((h,w,3),np.float32)
    for i in range(h):
        y=min(max((i+0.5)/q-0.5,0.0),H-1.0); a=min(int(y),H-2); f=y-a
        for j in range(w):
            x=min(max((j+0.5)/q-0.5,0.0),W-1.0); b=min(int(x),W-2); e=x-b
            for k in range(3): o[i,j,k]=(g[a,b,k]*(1-e)+g[a,b+1,k]*e)*(1-f)+(g[a+1,b,k]*(1-e)+g[a+1,b+1,k]*e)*f
    return o
def beams(G1,g1,B,show,wash=None):
    """The light that the surface focuses, 3 m down, on G1's grid of surface feet, as sun_light.hlsl makes shafts of it; the hull stops it."""
    nx,ny=G1.shape[:2]; i,j=np.mgrid[0:nx,0:ny]; k=0.25*3.0/g1[2]
    a=np.rint(i-G1[...,1]*k).astype(int);b=np.rint(j-G1[...,2]*k).astype(int); ok=(a>=0)&(a<nx)&(b>=0)&(b<ny)
    lit=np.ones((nx,ny)); 
    if show:
        X=g1[0]+i*g1[2]-B[0];Y=g1[1]+j*g1[2]-B[1]; lit=(hull.bottoms(X*B[2]+Y*B[3],-X*B[3]+Y*B[2])<=0).astype(float)
    thr=under_bubbles(g1[0]+i*g1[2],g1[1]+j*g1[2],wash)
    m=np.bincount((a*ny+b)[ok],lit[ok],nx*ny).reshape(nx,ny)
    s=gaussian_filter(m,0.17/g1[2]);w=gaussian_filter(m,0.28/g1[2])
    sh=gaussian_filter(lit,0.08/g1[2])                                       # the hull's shadow keeps its edge; the light bends a little into it
    return (np.clip((s*w-1.0)*1.6,0,4)*sh*thr+BASE*sh).astype(np.float32), m.astype(np.float32)
NEAR_M=8.5; FAR_GAIN=1.738       # open water beyond this many metres is a little brighter in the engine than the plain sum says (fit2.py)
BASE=0.0; REEF=int(os.environ.get('REEF','1'))
@njit(**F)
def veils(W,H,eye,ll,lr,ul,sun):
    o=np.empty((H,W,3)); v=np.empty(3)
    for iy in range(H):
        for ix in range(W):
            dx=ll[0]-eye[0];dy=ll[1]+(lr[1]-ll[1])*(ix+0.5)/W-eye[1];dz=ll[2]+(ul[2]-ll[2])*(1-(iy+0.5)/H)-eye[2];l=np.sqrt(dx*dx+dy*dy+dz*dz); veil(dx/l,dy/l,dz/l,sun,1.0,v)
            for k in range(3): o[iy,ix,k]=v[k]
    return o
@njit(**F)
def shafts(W,H,eye,ll,lr,ul,R,g,sun,n,D0):
    o=np.zeros((H,W,3),np.float32); A=(0.08,0.60,0.95);D=(0.42,0.34,0.32)
    for iy in range(H):
        for ix in range(W):
            u=(ix+0.5)/W;w=1-(iy+0.5)/H; gx=ll[0];gy=ll[1]+(lr[1]-ll[1])*u;gz=ll[2]+(ul[2]-ll[2])*w
            dx=gx-eye[0];dy=gy-eye[1];dz=gz-eye[2];l=np.sqrt(dx*dx+dy*dy+dz*dz);dx/=l;dy/=l;dz/=l
            end=min(22.0,D0[iy,ix])
            if dz>0.01: end=min(end,(SURF-gz)/dz)
            if dz<-0.01: end=min(end,(-1.2-gz)/dz)
            dt=end/n; j=((ix*7+iy*13)%16+0.5)/16
            for i in range(n):
                t=(i+j)*dt; x=gx+dx*t;y=gy+dy*t;z=gz+dz*t; dep=SURF-z; qx=x+sun[0]*dep/sun[2];qy=y+sun[1]*dep/sun[2]
                a=(qx-g[0])/g[2];b=(qy-g[1])/g[2]; v=0.55
                if a>=0 and b>=0 and a<R.shape[0]-1 and b<R.shape[1]-1: v=R[int(a),int(b)]
                for k in range(3): o[iy,ix,k]+=A[k]*np.exp(-dep*D[k]-SIG[k]*t)*SIG[2]*v*dt
    return o
def reef_dist():
    z=np.load('/tmp/claude-1000/s/275215689325/scratchpad/boat2/reefnew/reef_sdf.npz'); return z['dist'].astype(np.float32),z['origin'].astype(float),float(z['cell'])
RD,RO,RC=reef_dist()
@njit(**F)
def sd(D,O,c,X,Y,Z):
    a=(Y-O[0])/c;b=(Z-O[1])/c;e=(-X-O[2])/c; n,m,l=D.shape
    a=min(max(a,0),n-1.001);b=min(max(b,0),m-1.001);e=min(max(e,0),l-1.001); i=int(a);j=int(b);k=int(e);f=a-i;g=b-j;h=e-k
    q=lambda p,r,t:D[i+p,j+r,k+t]
    return ((q(0,0,0)*(1-f)+q(1,0,0)*f)*(1-g)+(q(0,1,0)*(1-f)+q(1,1,0)*f)*g)*(1-h)+((q(0,0,1)*(1-f)+q(1,0,1)*f)*(1-g)+(q(0,1,1)*(1-f)+q(1,1,1)*f)*g)*h
@njit(**F)
def rocks(W,H,eye,ll,lr,ul,D,O,c,sun):
    """Distance along each pixel's ray to rock or sand (60: none) and its plain light."""
    o=np.zeros((H,W,4),np.float32)
    for iy in range(H):
        for ix in range(W):
            u=(ix+0.5)/W;w=1-(iy+0.5)/H; gy=ll[1]+(lr[1]-ll[1])*u;gz=ll[2]+(ul[2]-ll[2])*w; dx=ll[0]-eye[0];dy=gy-eye[1];dz=gz-eye[2];l=np.sqrt(dx*dx+dy*dy+dz*dz);dx/=l;dy/=l;dz/=l
            t=0.05;hit=False
            for i in range(140):
                z=gz+dz*t; d=min(sd(D,O,c,ll[0]+dx*t,gy+dy*t,z),z+1.2) if t<27 else z+1.2
                if d<0.012: hit=True;break
                t+=max(d*0.85,0.02)
                if t>45 or z>SURF+0.5: break
            o[iy,ix,3]=t if hit else 60.0
            if hit:
                x=ll[0]+dx*t;y=gy+dy*t;z=gz+dz*t;e=0.06
                nx=sd(D,O,c,x+e,y,z)-sd(D,O,c,x-e,y,z);ny=sd(D,O,c,x,y+e,z)-sd(D,O,c,x,y-e,z);nz=sd(D,O,c,x,y,z+e)-sd(D,O,c,x,y,z-e)
                if z<-1.02: nx=0;ny=0;nz=1
                n=np.sqrt(nx*nx+ny*ny+nz*nz)+1e-6; q=0.10+0.5*max((nx*sun[0]+ny*sun[1]+nz*sun[2])/n,0)*min(max(sd(D,O,c,x+0.4*sun[0],y,z+0.4)/0.35,0.15),1); q*=0.75+0.5*noise2(x*9+z*5,y*9)
                for k in range(3): o[iy,ix,k]=q*((0.42,0.34,0.26) if z>-1.02 else (0.75,0.72,0.62))[k]*np.exp(-(SURF-z)*(0.10,0.05,0.045)[k])
    return o
_RC={};_M=None;_O=None
def cv(p): return np.array((-p[2],p[0],p[1]))
SUN=np.array((-0.12,0.07,0.0)); SUN[2]=np.sqrt(1-SUN@SUN)
LUT=dict(gain=2.5,sun=0.379)         # fit2.py: against sea_e_070, 3.6 of 255 off on average; a shaded pillar 8.2 m off within 3. What the fit gave each colour beyond 2.5 is the water's (TINT)
_SR=np.uint8(np.where(np.arange(65537)/65536<0.0031308,12.92*np.arange(65537)/65536,1.055*np.power(np.maximum(np.arange(65537)/65536,1e-6),1/2.4)-0.055)*255+0.5)
def srgb(x): return _SR[(x*65536+0.5).astype(np.int32)]
@njit(**F)
def _tone3(x,gain,lut):
    # Hill's fit of ACES, as Unreal's default film curve is close to it; gain set against a still from the engine
    H,W=x.shape[:2]; o=np.empty((H,W,3),np.uint8)
    for i in range(H):
        for j in range(W):
            r,g,b=x[i,j,0]*gain,x[i,j,1]*gain,x[i,j,2]*gain
            p=0.59719*r+0.35458*g+0.04823*b;q=0.07600*r+0.90834*g+0.01566*b;s=0.02840*r+0.13383*g+0.83777*b
            p=(p*(p+0.0245786)-0.000090537)/(p*(0.983729*p+0.4329510)+0.238081);q=(q*(q+0.0245786)-0.000090537)/(q*(0.983729*q+0.4329510)+0.238081);s=(s*(s+0.0245786)-0.000090537)/(s*(0.983729*s+0.4329510)+0.238081)
            r=1.60475*p-0.53108*q-0.07367*s;g=-0.10208*p+1.10813*q-0.00605*s;b=-0.00327*p-0.07276*q+1.07602*s
            o[i,j,0]=lut[int(min(max(r,0.0),1.0)*65536+0.5)];o[i,j,1]=lut[int(min(max(g,0.0),1.0)*65536+0.5)];o[i,j,2]=lut[int(min(max(b,0.0),1.0)*65536+0.5)]
    return o
def tone(x):
    assert np.ndim(LUT['gain'])==0; return _tone3(x,float(LUT['gain']),_SR)
import time as _t
CLK={}
def clk(n,f,*a):
    c=_t.process_time(); r=f(*a); CLK[n]=CLK.get(n,0)+_t.process_time()-c; return r
def draw(sea,wk,b,ms,t,W,spp,show,wash,win,raw=False):
    w=WINS[win]; eye,ll,lr,ul=[cv(w[k]) for k in ('eye','ll','lr','ul')]; H=int(W*9/16)
    e=wk.eta
    if show:
        from scipy.ndimage import distance_transform_edt
        x_,y_=wk.rel(b.x,b.y); x_,y_=np.broadcast_arrays(x_,y_); c_,s_=np.cos(b.yaw),np.sin(b.yaw); near=(np.abs(x_)<3.4)&(np.abs(y_)<3.4)
        ins=np.zeros(e.shape,bool); S_=x_[near]*c_+y_[near]*s_;R_=-x_[near]*s_+y_[near]*c_; ins[near]=hull.bottoms(S_[None]*0.985,R_[None]*0.93)[0]>0
        k=int(round((b.x-b.mx)/wk.d)); sh=(e.shape[0]//2-int(b.y%wk.L/wk.d),e.shape[0]//2-int(b.x%wk.L/wk.d)); E_=np.roll(e,sh,(0,1));I_=np.roll(ins,sh,(0,1))
        ij=distance_transform_edt(I_,return_distances=False,return_indices=True); F_=E_[ij[0],ij[1]]; F2=gaussian_filter(F_,2.0); F_=np.where(I_,F2,F_); e=np.roll(F_,(-sh[0],-sh[1]),(0,1))
    sx=(np.roll(e,-1,1)-np.roll(e,1,1))/(2*wk.d); sy=(np.roll(e,-1,0)-np.roll(e,1,0))/(2*wk.d)
    MC=(b.mx,b.my); rx,ry=wk.rel(*MC); far=np.clip((11.0-np.maximum(np.abs(rx),np.abs(ry)))/1.5,0,1); WK=np.stack([e*far,sx*far,sy*far,np.clip(wk.calm,0,1)*far],-1).astype(np.float32); sw=np.array((*sea.swell_[:2],sea.sw_amp,sea.swell_[3])); T=np.array(TILE); XA=np.array(TX)
    mid=eye[1]+(0.5*(ll[1]+lr[1])-eye[1])*4; g1=(4.0,min(mid,b.y if show else mid)-11,0.03); s0=-1 if win=='l' else 1
    y1=(-17.5 if win=='l' else 0.0); g1=(2.7,y1,0.03); G1=clk("patch",patch,*ms,T,XA,WK,wk.d,sw,sea.sw_w*t,MC[0],MC[1],eye[0],eye[1],(ll[1]-eye[1])/-eye[0],(lr[1]-eye[1])/-eye[0],*g1,500,680)
    g2=(17.4,(-42. if win=='l' else 0.),0.10); G2=clk("patch",patch,*ms,T,XA,WK,wk.d,sw,sea.sw_w*t,MC[0],MC[1],eye[0],eye[1],(ll[1]-eye[1])/-eye[0],(lr[1]-eye[1])/-eye[0],*g2,270,500)
    B=np.array((b.x,b.y,np.cos(b.yaw),np.sin(b.yaw),b.h,b.p,b.r,b.prop,getattr(b,'rps',0.0)))
    global _M,_O
    if _M is None: _M=scene(int(os.environ.get('MIP','4')));_O=shade_table()
    if win not in _RC: _RC[win]=rocks(W,H,eye,ll,lr,ul,RD,RO,RC,SUN)
    K=_RC[win]
    img=clk("pixels",pixels,FAR_GAIN,W,H,spp,int(t*1000),eye,ll,lr,ul,G1,g1,G2,g2,B,bool(show),SUN,1.0,1.0,(K if REEF else K*0+60),1.25,1.9,0.07,float(min(G1[...,0].min(),G2[...,0].min()))-0.01,float(max(G1[...,0].max(),G2[...,0].max()))+0.01,_M)
    dist=img[...,3]; img=img[...,:3]
    if win not in _RC: _RC[win]=rocks(W,H,eye,ll,lr,ul,RD,RO,RC,SUN)
    K=_RC[win]; gap=np.clip((dist-K[...,3])/0.05,0,1)[...,None] if REEF else 0; vv=img[int(H*0.62):int(H*0.66)].mean((0,1)) 
    if REEF:
        T_=np.exp(-SIG*np.minimum(K[...,3:],60)); img=img*(1-gap)+gap*(K[...,:3]*under(W,H,eye,ll,lr,ul,K,B,show,wash)*T_+clk("veils",veils,W,H,eye,ll,lr,ul,SUN)*(1-T_+FAR_GAIN*np.maximum(np.exp(-SIG*NEAR_M)-T_,0))); dist=np.minimum(dist,K[...,3])
    R,_=clk("beams",beams,G1,g1,B,bool(show),wash); q=4; S=clk("shafts",shafts,W//q,H//q,eye,ll,lr,ul,R,g1,SUN,36,dist[q//2::q,q//2::q]); S=gaussian_filter(S,(0.8,0.8,0)); 
    S=clk('big',near3,S.astype(np.float32),H,W,q)
    if show:
        P=gaussian_filter(clk('plume',plume,W//q,H//q,eye,ll,lr,ul,B,_O,dist[q//2::q,q//2::q],SUN),(0.8,0.8,0)); img=img-DIM*clk('big',near3,P.astype(np.float32),H,W,q)
    if raw: return img,S
    img=img+LUT['sun']*S*TINT
    if wash is not None:
        import wash as WA
        P,TR=wash['pic'],wash['trail']; o=wash_layers(P,TR,WA.FROM,WA.PIXEL,W,H,eye,ll,lr,ul,SURF,(b.x-TR[0])*TR[2]+(b.y-TR[1])*TR[3]+WA.HUB[0])       # direct, mirrored: cover, sun, sky, way
        gz_=ll[2]+(ul[2]-ll[2])*(1-(np.arange(H)+0.5)/H); hor=int((gz_-eye[2]>0.01).sum()); yy,xx=np.mgrid[0:hor,0:W].astype(np.float32); off=clk('shift',surface_shift,G1,g1,eye,ll,lr,ul,W,H,hor)
        m=np.zeros((H,W,3),np.float32)
        for k in range(3): m[:hor,:,k]=map_coordinates(o[:hor,:,4+k],[yy+off[0],xx+off[1]],order=1,mode='nearest')*off[2]
        vis=np.zeros((H,W),np.float32); vis[:hor]=(dist[:hor]>np.maximum(off[3]-0.7,0))           # what is drawn here is the surface itself, not hull or rock before it
        for q_,way,see,k in ((m,o[...,7],vis,0.8),(o[...,:3],o[...,3],(dist>o[...,3]).astype(np.float32),1.0)):
            c=(q_[...,0]*see*k)[...,None]; tt=np.exp(-SIG*way[...,None]); lit=(q_[...,1:2]*LSUN+q_[...,2:3]*LSKY)/np.maximum(q_[...,:1],1e-4); img=img*(1-c)+c*(lit*tt+img*(1-tt))
    img=img.astype(np.float64)
    return img if raw else tone(img)
def under(W,H,eye,ll,lr,ul,K,B,show,wash=None):
    """How much of its daylight each rock or patch of sand keeps when the boat is above."""
    if not show: return 1.0
    yy,xx=np.mgrid[0:H,0:W]; dy=ll[1]+(lr[1]-ll[1])*(xx+.5)/W-eye[1]; dz=ll[2]+(ul[2]-ll[2])*(1-(yy+.5)/H)-eye[2]; dx=ll[0]-eye[0]; l=np.sqrt(dx*dx+dy*dy+dz*dz); t=K[...,3]; X=ll[0]+dx/l*t-B[0];Y=eye[1]+dy+dy/l*t-B[1];Z=SURF-(eye[2]+dz+dz/l*t)
    X=X+SUN[0]*Z;Y=Y+SUN[1]*Z; q=map_coordinates(_O,[(X*B[2]+Y*B[3]+5)*4,np.abs(-X*B[3]+Y*B[2])*4,np.clip(Z,0,3.7)*5],order=1,mode='constant'); return ((1-0.9*np.where(t<40,q,0))*np.where(t<40,under_bubbles(X+B[0],Y+B[1],wash),1))[...,None]
LSUN=np.array((0.74,0.99,1.09))*np.array((1.0,0.94,0.85));LSKY=np.array((0.08,0.21,0.26))         # SMWakeSample.ush SMWashLight
@njit(**F)
def wash_layers(P,TR,FR,px,W,H,eye,ll,lr,ul,surf,stern):
    """The sheet that the wash hangs in (TR: a point of it, its way), seen straight and in the level mirror over it."""
    o=np.zeros((H,W,8),np.float32); ax,ay=TR[2],TR[3]; nx,ny=-ay,ax
    if nx>0: nx,ny=-nx,-ny
    qx=TR[0]+0.25*nx;qy=TR[1]+0.25*ny; h_,w_=P.shape[:2]
    for i in range(H):
        for j in range(W):
            dx=ll[0]-eye[0];dy=ll[1]+(lr[1]-ll[1])*(j+0.5)/W-eye[1];dz=ll[2]+(ul[2]-ll[2])*(1-(i+0.5)/H)-eye[2]; den=dx*nx+dy*ny
            f=((qx-eye[0])*nx+(qy-eye[1])*ny)/den
            if f<1: continue
            l=np.sqrt(dx*dx+dy*dy+dz*dz)*(f-1); X=eye[0]+dx*f;Y=eye[1]+dy*f;Z=eye[2]+dz*f-surf; u=((X-TR[0])*ax+(Y-TR[1])*ay-FR[0])/px-0.5
            for m in range(2):
                z=-Z if m else Z; v=(FR[1]-z)/px-0.5; o[i,j,4*m+3]=l
                if u<0 or v<0 or u>=w_-1 or v>=h_-1: continue
                a=int(u);b=int(v);p=u-a;q=v-b
                e=min(max((stern-0.1-(u+0.5)*px-FR[0])/0.9,0.0),1.0) if m else 1.0; e=e*e*(3-2*e)          # its double comes up behind the stern, not on a line
                for k in range(3): o[i,j,4*m+k]=e*((P[b,a,k]*(1-p)+P[b,a+1,k]*p)*(1-q)+(P[b+1,a,k]*(1-p)+P[b+1,a+1,k]*p)*q)
    return o
def under_bubbles(x,y,wash):
    """The share of the sun that comes through the wash above (x, y): sun_light.hlsl."""
    import wash as WA
    if wash is None: return np.ones(np.shape(x))
    T=wash['trail']; a=(x-T[0])*T[2]+(y-T[1])*T[3]; c=-(x-T[0])*T[3]+(y-T[1])*T[2]; q=map_coordinates(wash['all'],[1.5-wash['side']*c/WA.DEEP,(a-WA.FROM[0])/WA.PIXEL/4-0.5],order=1,mode='constant')
    return 0.25+0.75*np.exp(-0.6*q)
def cv_pt(b,wash): return wash.p.mean(0)
def surface_shift(G1,g1,eye,ll,lr,ul,W,H,hor=None):
    """For pixels that see the surface: how far aside the mirrored picture is thrown by the slope there."""
    return _shift(G1,g1[0],g1[1],g1[2],eye,ll,lr,ul,W,H,hor or H)
@njit(**F)
def _lin(G,c,u,v):
    A,B=G.shape[0]-1,G.shape[1]-1
    if not (u>=0 and v>=0 and u<=A and v<=B): return 0.0
    a=min(int(u),A-1);b=min(int(v),B-1);f=u-a;e=v-b
    return (G[a,b,c]*(1-e)+G[a,b+1,c]*e)*(1-f)+(G[a+1,b,c]*(1-e)+G[a+1,b+1,c]*e)*f
@njit(**F)
def _shift(G,gx,gy_,gd,eye,ll,lr,ul,W,H,hor):
    a=np.zeros((hor,W),np.float32);b=np.zeros((hor,W),np.float32);on=np.zeros((hor,W),np.float32);g=np.zeros((hor,W),np.float32); dx=ll[0]-eye[0]; w_=W/abs(lr[1]-ll[1])
    for i in range(hor):
        dz=ll[2]+(ul[2]-ll[2])*(1-(i+0.5)/H)-eye[2]
        for j in range(W):
            dy=ll[1]+(lr[1]-ll[1])*(j+0.5)/W-eye[1]; f=(SURF-eye[2])/max(dz,0.01) if dz>0.01 else 1e3
            for k in range(2):
                h=_lin(G,0,(eye[0]+dx*f-gx)/gd,(eye[1]+dy*f-gy_)/gd); f=(SURF+h-eye[2])/max(dz,0.01) if dz>0.01 else 1e3
            X=eye[0]+dx*f; u=(X-gx)/gd;v=(eye[1]+dy*f-gy_)/gd; sx=_lin(G,1,u,v)*1.6;sy=_lin(G,2,u,v)*1.6; o=1.0 if f<40 else 0.0; pix=w_*dx/(X-eye[0])        # the wash lies about half a metre from its mirror's surface point
            on[i,j]=o; a[i,j]=min(max(2*sx*0.6*0.5*pix,-60),60)*o; b[i,j]=min(max(2*sy*0.6*0.5*pix,-60),60)*o; g[i,j]=np.sqrt(dx*dx+dy*dy+dz*dz)*(f-1)
    return a,b,on,g
