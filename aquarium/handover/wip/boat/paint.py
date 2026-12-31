"""The boat's textures, painted by place: worn antifouling, planks, slime, weed, barnacles. paint.py [size divisor] writes boat_colour.png, boat_orm.png, boat_normal.png."""
import numpy as np
from numba import njit
@njit(cache=True,fastmath=True)
def _h(i,j,k):
    n=(i*73856093)^(j*19349663)^(k*83492791); n=(n^(n>>13))*1274126177; n&=0x7fffffff; n=(n^(n>>16))*1103515245; return ((n>>8)&0xffff)/65535.0
@njit(cache=True,fastmath=True)
def noise(P):
    o=np.empty(len(P))
    for q in range(len(P)):
        x,y,z=P[q]; a,b,c=int(np.floor(x)),int(np.floor(y)),int(np.floor(z)); u,v,w=x-a,y-b,z-c; u=u*u*(3-2*u);v=v*v*(3-2*v);w=w*w*(3-2*w); s=0.0
        for i in range(2):
            for j in range(2):
                for k in range(2): s+=_h(a+i,b+j,c+k)*(u if i else 1-u)*(v if j else 1-v)*(w if k else 1-w)
        o[q]=s
    return o
def fbm(P,n=4,g=0.5):
    P=np.asarray(P,float); s=0;a=1;t=0
    for i in range(n): s=s+a*noise(P*2**i+i*17.3);t+=a;a*=g
    return s/t
@njit(cache=True,fastmath=True)
def cells(P,dens):
    """Distance to the nearest seed over its own size, and that seed's number."""
    o=np.full(len(P),9.0); 
    for q in range(len(P)):
        x,y,z=P[q]; a,b,c=int(np.floor(x)),int(np.floor(y)),int(np.floor(z))
        for i in range(-1,2):
            for j in range(-1,2):
                for k in range(-1,2):
                    A,B,C=a+i,b+j,c+k
                    if _h(A+91,B,C)>dens: continue
                    dx=A+_h(A,B+37,C)-x;dy=B+_h(A,B,C+53)-y;dz=C+_h(A+7,B+5,C)-z; r=0.18+0.32*_h(A,B+11,C+3); d=np.sqrt(dx*dx+dy*dy+dz*dz)/r
                    if d<o[q]: o[q]=d
    return o
S=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def mix(c,d,w): w=np.clip(w,0,1)[:,None]; return c+(np.asarray(d,float)-c)*w
def paint(p,n,mat,a):
    """p (s r z), normal, material, a (shell: plank number + how far up it, s). Returns linear colour, roughness, height in mm."""
    N=len(p); s,r,z=p.T; sg=np.sign(r)*3; Q=np.c_[s,sg,z]; col=np.zeros((N,3)); ro=np.full(N,.8); h=np.zeros(N)
    big=fbm(Q*(1.3,1,3.2)+7,4); mid=fbm(Q*(6,1,14)+31,4); fin=fbm(Q*(30,1,60)+3,3); grain=fbm(Q*(9,1,150)+77,3); run=fbm(Q*(14,1,2.2)+51,4)
    sh=mat==0; k=np.floor(a[:,0]); v=a[:,0]-k; tone_=np.array([_h(int(i),int(q>0),9) for i,q in zip(k,r)]) if N<5e4 else _tone(k,r)
    # the paint: blue antifouling gone chalky, red primer and bare wood where it has worn
    c=np.repeat([[.022,.060,.092]],N,0); c=mix(c,(.26,.36,.37),S(.515,.555,.5*big+.3*mid+.2*run)*.85); c*=(.35+1.30*tone_)[:,None]; c*=(.80+.4*fin)[:,None]
    wear=.5*mid+.3*big+.2*grain; edge=np.where(sh,np.exp(-(v/.07)**2)*.13+np.exp(-((1-v)/.05)**2)*.05,0); edge=np.where(mat==1,.10,edge); edge=np.where(mat==2,.09,edge); w=wear+edge
    c=mix(c,(.115,.026,.016),S(.535,.565,w)); c=mix(c,np.c_[.20*(.6+.8*grain),.150*(.6+.8*grain),.105*(.6+.8*grain)],S(.60,.625,w)); h+=-.5*S(.545,.575,w)-.5*S(.60,.625,w)+.35*grain*S(.60,.625,w)
    # butts and nail heads, the dark line under each lap
    if sh.any():
        butt=np.abs((s+_off(k,r))%1.9-.95); c*=(1-.6*np.exp(-(butt/.003)**2)*sh)[:,None]; h-=1.0*np.exp(-(butt/.003)**2)*sh
        nx=(s%.14)-.07; nv=(v-.06)*.14; nail=np.exp(-((nx**2+nv**2)/.0045**2))*sh; c=mix(c,(.16,.075,.03),nail*.7); streak=np.exp(-(nx/.006)**2)*S(.55,.7,run)*sh*(v<.5)*.35; c=mix(c,(.13,.055,.02),streak)
        c*=(1-.80*np.exp(-((1-v)/.085)**2)*sh)[:,None]
        lip=np.exp(-((v-.10)/.045)**2)*sh*S(.44,.56,.6*mid+.4*run); c=mix(c,(.36,.38,.34),lip*.8)
    # slime: a brown film, streaked aft and down, thickest near the light
    film=S(.40,.66,.55*fbm(Q*(2.2,1,7)+19,4)+.30*run+.25*np.exp(z/.22)-.02); film*=np.where(z<.02,1,0); c=mix(c,np.c_[.034+.02*mid,.034+.02*mid,.014+.008*mid],film*.72); ro+=-.25*film
    pale=S(.53,.63,.7*fbm(Q*(1.5,1,6)+90,4)+.3*run)*(z<-.03); c=mix(c,np.c_[.25,.29,.26]*(.5+.9*fin)[:,None],pale*.45)            # silt and coralline crust
    # the green belt at the waterline and the boot-top above
    belt=np.exp(-((z+.055)/.055)**2)*S(.30,.55,fbm(Q*(4,1,6)+5,4)+.15*np.exp(-((z+.05)/.04)**2)); boot=S(-.032,-.020,z+.030*(mid-.5))
    c=mix(c,np.c_[.52,.57,.55]*(.72+.5*fin)[:,None],boot); c=mix(c,(.045,.085,.020),belt*.92*np.where(boot>.5,S(.52,.66,fbm(Q*(5,1,5)+40,4)),1)); h+=1.2*belt*fin
    top=S(.075,.085,z); c=mix(c,np.array((.030,.115,.200))*(.8+.4*fin)[:,None],top); c=mix(c,(.42,.42,.38),top*S(.60,.66,mid)*.6)
    # barnacles
    d=np.minimum(cells(p*70,.30),cells(p*140+9,.25)); b=(1-S(.75,1,d))*S(.50,.60,fbm(Q*(3,1,5)+63,3)+np.where((mat==1)|(mat==2),.06,0))*(z<-.02); c=mix(c,np.c_[.50,.47,.40]*(.55+.5*np.clip(d,0,1))[:,None],b); h+=3*b*np.sqrt(np.clip(1-d*d,0,1))
    col[:]=c
    g=mat==2                                            # rudder: grey-white old paint over red, as on the boat in the reference film
    if g.any():
        q=mix(np.repeat([[.33,.34,.31]],N,0)*(.75+.5*fin)[:,None],(.19,.045,.022),S(.50,.54,.55*mid+.45*fbm(Q*(4,1,3)+12,4)+.06*S(.24,.34,np.abs(s+2.81)))); q=mix(q,(.060,.060,.024),film*.65); q=mix(q,(.045,.085,.02),belt*.8); q=mix(q,(.50,.47,.40),b); col[g]=q[g]
    g=mat==3; q=mix(np.repeat([[.36,.135,.035]],N,0),(.10,.115,.055),S(.45,.62,fbm(p*22,3))); q=mix(q,(.55,.30,.10),S(.75,1,a[:,0])*.5); col[g]=q[g]; ro[g]=.5
    g=mat==4; col[g]=(np.array((.17,.085,.045))*(.6+.8*fin)[:,None])[g]
    g=mat==6; col[g]=(np.array((.42,.43,.42))*(.7+.6*fin)[:,None])[g]
    g=mat==5; col[g]=(np.array((.030,.066,.016))*(.55+.9*a[:,1:2]*.5+.6*a[:,:1])+np.array((.05,.03,0))*(a[:,:1]>.8))[g]
    g=mat==7; col[g]=.3
    return np.clip(col,.004,.8),np.clip(ro,.3,1),h
@njit(cache=True)
def _tone(k,r):
    o=np.empty(len(k))
    for i in range(len(k)): o[i]=_h(int(k[i]),1 if r[i]>0 else 0,9)
    return o
@njit(cache=True)
def _off(k,r):
    o=np.empty(len(k))
    for i in range(len(k)): o[i]=1.9*_h(int(k[i]),3 if r[i]>0 else 5,21)
    return o
@njit(cache=True,fastmath=True)
def raster(W,H,uv,f,A,out,got):
    for t in range(len(f)):
        i,j,k=f[t]; x0,y0,x1,y1,x2,y2=uv[i,0]*W,uv[i,1]*H,uv[j,0]*W,uv[j,1]*H,uv[k,0]*W,uv[k,1]*H; d=(x1-x0)*(y2-y0)-(x2-x0)*(y1-y0)
        if abs(d)<1e-9: continue
        for y in range(max(0,int(min(y0,y1,y2)-1.5)),min(H,int(max(y0,y1,y2)+2.5))):
            for x in range(max(0,int(min(x0,x1,x2)-1.5)),min(W,int(max(x0,x1,x2)+2.5))):
                a=((x1-x-.5)*(y2-y-.5)-(x2-x-.5)*(y1-y-.5))/d;b=((x2-x-.5)*(y0-y-.5)-(x0-x-.5)*(y2-y-.5))/d;c=1-a-b; m=min(a,b,c)
                if m<-0.0:
                    e=1.6/ max(1.0,np.sqrt(abs(d)));
                    if m<-e or got[y,x]>=1 : continue
                    g=0.5
                else: g=1.0
                if g>=got[y,x]:
                    got[y,x]=g
                    for q in range(A.shape[1]): out[y,x,q]=A[i,q]*a+A[j,q]*b+A[k,q]*c
if __name__=='__main__':
    import sys; from PIL import Image; from scipy.ndimage import distance_transform_edt
    D=int(sys.argv[1]) if len(sys.argv)>1 else 1; W,H=4096//D,2048//D; z=np.load('boat.npz'); out=np.zeros((H,W,9),np.float32);got=np.zeros((H,W),np.float32)
    for q in 'hp': raster(W,H,z[q+'_uv'],z[q+'_f'].astype(np.int64),np.c_[z[q+'_v'],z[q+'_n'],z[q+'_mat'],z[q+'_a']].astype(np.float32),out,got)
    x0,y0,w,h_=[q//D for q in (3850,1664,240,380)]; yy,xx=np.mgrid[0:h_,0:w]; X=xx/w;Y=yy/h_; m=np.where(Y<.6,np.where(X<.45,4,6),np.where(Y<.86,5,7)); t=out[y0:y0+h_,x0:x0+w]      # metal, zinc, weed, deck
    t[...,0]=X*.3;t[...,1]=.1;t[...,2]=-.3+Y*.3;t[...,6]=m;t[...,7]=(X-.05)/.9;t[...,8]=np.clip((Y-.62)/.2,0,1); got[y0:y0+h_,x0:x0+w]=1
    k=got>0; A=out[k].astype(float); c,ro,h=paint(A[:,:3],A[:,3:6],np.rint(A[:,6]).astype(int),A[:,7:9])
    C=np.zeros((H,W,3));R=np.full((H,W),.8);T=np.zeros((H,W)); C[k]=c;R[k]=ro;T[k]=h; ij=distance_transform_edt(~k,return_distances=False,return_indices=True); C=C[ij[0],ij[1]];R=R[ij[0],ij[1]];T=T[ij[0],ij[1]]
    np.savez('boat_tex.npz',c=C.astype(np.float32)); Image.fromarray(np.uint8(np.where(C<.0031308,12.92*C,1.055*C**(1/2.4)-.055)*255+.5)).save('boat_colour.png')
    Image.fromarray(np.uint8(np.stack([np.ones_like(R),R,np.zeros_like(R)],-1)*255)).save('boat_orm.png')
    mm=5800/4096*D; gx=(np.roll(T,-1,1)-np.roll(T,1,1))/(2*mm);gy=(np.roll(T,-1,0)-np.roll(T,1,0))/(2*mm); n=np.stack([-gx,-gy,np.ones_like(gx)],-1);n/=np.linalg.norm(n,axis=2)[...,None]; Image.fromarray(np.uint8(n*127.5+128)).save('boat_normal.png'); print('texels painted %.0f%%'%(100*k.mean()))
