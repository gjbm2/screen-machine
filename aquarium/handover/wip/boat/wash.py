"""The propeller's wash: the arithmetic of unreal/plugin/Shaders/SMWake.usf (PARCELS, GATHER, SHADE, MARCH) line for line, so that a picture made
here is the one the engine gets. Parcels of bubbles in the trail's own axes: along it, to its right, up from the calm surface (m).
   Jet: Fuehrer and Roemisch's speed behind a propeller, 1.59 n D sqrt(Kt), less what the boat's own way takes from it; it slows as every round jet
does, its speed as one over the distance. Its eddies have 0.9 of its speed (a free round jet: about 0.45; chosen by eye, for a churn that reads through 6 m of water), are as wide as it is, and travel with it at half its speed."""
import numpy as np
from numba import njit
F=dict(fastmath=True,cache=True)
FROM=(-9.0,0.35); PIXEL=0.014; SIZE=(2048,192); HEIGHT=192; LEVELS=5; SLICES=4; DEEP=0.42              # m: a slice's thickness
COUNT=262144; MODES=24; HUB=(-2.68,-0.37); R=0.19; CORE=1.6; GUST=0.03; LETS=3.0; WAVES=64; LIFT=1.1      # m that the jet keeps its speed; the waves' heights along the trail, and how fast they die with depth, 1/m
RISE=np.array((0.012,0.035,0.10,0.21)); LIFE=np.array((13.,10.,30.,30.)); BRIGHT=np.array((1.0,0.9,0.55,0.5)); SHARE=np.array((0.52,0.80,0.93))
LOOK=np.array((1.00,0.155,0.00115,1.0,1.15,0.77,0.08,0.30,0.8,1.2))     # eddies' share of the jet's speed, their growth, m2 of a parcel, its width, how much bubble dims the sun, how much of the shade a row hands on; the grain's share of a parcel; what is too thin to be seen (an optical depth); how far the lumps take to form, m
def modes(seed=7):
    r=np.random.default_rng(seed); k=r.normal(size=(MODES,3)); k/=np.linalg.norm(k,axis=1)[:,None]; n=np.geomspace(2.4,62,MODES); e=np.cross(r.normal(size=(MODES,3)),k); e/=np.linalg.norm(e,axis=1)[:,None]
    return k*n[:,None],e,r.uniform(0,6.283,MODES),n
@njit(**F)
def step(P,dt,KV,EV,PH,KN,rise,life,core,Q):
    """P: along right up age | velocity 3, s at the surface | kind weight run hash. """
    for i in range(len(P)):
        p=P[i]
        if p[3]<=0: continue
        p[3]+=dt; k=int(p[8]); v=np.sqrt(p[4]**2+p[5]**2+p[6]**2)+1e-6
        f=p[10]/(p[10]+v*dt) if p[10]>core else 1.0; p[4]*=f;p[5]*=f;p[6]*=f; v*=f
        size=min(0.10+Q[1]*(p[10]+0.75),0.9); a=0.0;b=0.0;c=0.0;w2=0.0; fold=min(max((p[10]-1.5)/2.5,0.0),1.0)      # near the blades none wider than the jet, for those would bend it as a whole; further on big ones fold it
        for m in range(len(KN)):
            q=KN[m]*size*0.45; q2=q*q; q2=q2*q2*(1-fold)+q2*fold; w=q2/(1+q2)*q**-0.45; w2+=w*w
            s=w*np.sin(KV[m,0]*(p[0]+0.55*p[10])+KV[m,1]*p[1]+KV[m,2]*p[2]+PH[m]); a+=EV[m,0]*s;b+=EV[m,1]*s;c+=EV[m,2]*s
        u=(Q[0]*v+0.025)*min(0.12+p[10]/Q[9],1.0)*1.41/np.sqrt(w2+1e-6)
        p[12]=p[4]+a*u; p[13]=p[6]+c*u; p[0]+=p[12]*dt; p[1]+=(p[5]+b*u)*dt; p[2]+=(p[13]+rise[k]*min(p[3]/0.5,1.0))*dt; p[10]+=-p[4]*dt
        roof=-0.03-0.18*((p[11]*57.31)%1.0)**2
        if p[2]>roof:
            p[2]=2*roof-p[2]; p[6]=-abs(p[6])*0.5                                # the water turns round under the surface, and takes the fine ones down with it
            if k>=2: p[7]+=0.25
            else: p[7]+=0.02
        if p[3]>2.0*life[k]*0.12*np.exp(2.6*(p[8]-k)) or p[7]>=1: p[3]=0.0
@njit(**F)
def splat(P,I,life,bright,side,Q,N,H_,AT,HULL,LETS):
    """I: slices, levels' atlas (288 rows)."""
    Y=(0,192,192,192,192); X=(0,0,1024,1536,1792); W,H=2048,192
    for i in range(len(P)):
        p=P[i]
        if p[3]<=0: continue
        k=int(p[8]); h=p[11]; h2=(h*7919.0)%1.0; own=0.12*np.exp(2.6*(p[8]-k)); h3=(h*131.7)%1.0
        # sizes from fine shreds to rolls, many small ones and few big; and nothing is white at the blades: each comes up over a stretch of its own
        size=0.4*6.0**(h**1.8); wide=Q[3]*(0.008 if k==3 else (0.018+0.015*np.sqrt(p[3]))*size*(1.7 if h<0.08 else 1.0)); g=min(p[10]/(0.20 if h<0.08 else 0.22+0.55*h3),1.0); lump=min(p[10]/Q[8],1.0)
        am=Q[2]*(1+(p[9]-1)*lump)*np.exp(-p[3]/(life[k]*own))*(1-min(p[7],1.0))*bright[k]*g*g*(3-2*g)*(0.12 if k==3 else 1.024*size**1.7)
        u=min(max((p[0]-FROM[0])/28.672*(WAVES-1),0.0),WAVES-1.001); a=int(u); t=min(max((AT-p[0])/LETS,0.0),1.0); t=t*t*(3-2*t); z=p[2]+HULL*(1-t)+t*(H_[a]*(1-u+a)+H_[a+1]*(u-a))*np.exp(LIFT*min(p[2],0.0))      # it hangs in water that goes with the hull at the stern, and with the waves some metres behind
        # the picture ends in clear water: what drifts out of it thins away first
        b=p[0]-FROM[0]; g=min(max(min(b,28.672-b)/1.6,0.0),1.0); am*=g*g*(3-2*g); g=min(max((z-FROM[1]+2.688-0.05)/(0.40+0.55*h2),0.0),1.0); am*=g*g*(3-2*g)
        l=min(max(int(np.floor(np.log2(wide/PIXEL)+h2)),0),LEVELS-1); s=int(np.floor(side*-p[1]/DEEP+SLICES*0.5-0.5+h)); s=min(max(s,0),SLICES-1)
        # the grain: a point of 7 mm, drawn out over the way it went in half a sixtieth of a second
        f=am*(1.0 if k==3 else Q[6]*(0.5+h2)*size**-1.2)*(1-0.22*s)/(3*0.25*PIXEL*PIXEL)
        for m in range(3):
            x=(p[0]-FROM[0]-p[12]*m*0.0042)/PIXEL*2-0.5; y=(FROM[1]-z+p[13]*m*0.0042)/PIXEL*2-0.5; a=int(np.floor(x));b=int(np.floor(y)); fx=x-a;fy=y-b
            for j in range(4):
                e=a+(j&1);g=b+(j>>1)
                if 0<=e<2*W and 0<=g<2*H: N[g,e]+=f*(fx if j&1 else 1-fx)*(fy if j>>1 else 1-fy)
        if k==3: continue
        d=1<<l; x=(p[0]-FROM[0])/PIXEL/d-0.5; y=(FROM[1]-z)/PIXEL/d-0.5; a=int(np.floor(x));b=int(np.floor(y)); fx=x-a;fy=y-b; am/=(PIXEL*d)**2
        for j in range(4):
            e=a+(j&1);g=b+(j>>1)
            if 0<=e<(W>>l) and 0<=g<(H>>l): I[s,Y[l]+g,X[l]+e]+=am*(fx if j&1 else 1-fx)*(fy if j>>1 else 1-fy)
@njit(**F)
def gather(I):
    Y=(0,192,192,192,192); X=(0,0,1024,1536,1792); up=None; S=I.shape[0]
    up=np.zeros((S,1,1),np.float32)
    for l in range(LEVELS-1,-1,-1):
        h,w=192>>l,2048>>l; o=np.zeros((S,h,w),np.float32)
        for s in range(S):
            for y in range(h):
                for x in range(w):
                    t=0.0
                    for j in range(-1,2):
                        if not 0<=y+j<h: continue
                        for i in range(-1,2):
                            if 0<=x+i<w: t+=I[s,Y[l]+y+j,X[l]+x+i]*(2-abs(i))*(2-abs(j))/16
                    if l<LEVELS-1:
                        u=min(max((x+.5)*.5-.5,0),w//2-1.001);v=min(max((y+.5)*.5-.5,0),h//2-1.001);a=int(u);b=int(v);f=u-a;g=v-b
                        t+=(up[s,b,a]*(1-f)+up[s,b,a+1]*f)*(1-g)+(up[s,b+1,a]*(1-f)+up[s,b+1,a+1]*f)*g
                    o[s,y,x]=t
        up=o
    return up
@njit(**F)
def shade(G,keep):
    """Down each column, at a quarter of the size, how much bubble the sun has come through. The light spreads on its way: each row takes a little from beside it.
    What a row hands on fades (keep): bubbles scatter, and light comes in from all round, so a lobe is shaded by the 30 cm above it and not by the whole cloud."""
    S,H,W=G.shape; h,w=H//4,W//4; o=np.zeros((S,h,w),np.float32); D=np.zeros((S,h,w),np.float32)
    for s in range(S):
        for y in range(h):
            for x in range(w):
                t=0.0
                for j in range(4):
                    for i in range(4): t+=G[s,4*y+j,4*x+i]
                D[s,y,x]=t/16*4*PIXEL/DEEP
    for y in range(h):
        for s in range(S):
            for x in range(w):
                if y==0: q=0.0
                else:
                    l,r=max(x-1,0),min(x+1,w-1); f,b=max(s-1,0),min(s+1,S-1)
                    v=lambda e,c:o[e,y-1,c]+0.5*D[e,y-1,c]
                    q=0.60*v(s,x)+0.15*(v(s,l)+v(s,r))+0.05*(v(f,x)+v(b,x))
                o[s,y,x]=q*keep+0.5*D[s,y,x]
    return o
@njit(**F)
def march(G,sun,Q,N):
    """From the viewer's side through the slices. Out: cover, sunlit, skylit (both times cover)."""
    S,H,W=G.shape; o=np.zeros((2*H,2*W,3),np.float32); h,w=H//4,W//4
    for y in range(2*H):
        gv=min(max((y+.5)*.5-.5,0),H-1.001); gb=int(gv); gg=gv-gb
        for x in range(2*W):
            T=1.0; gu=min(max((x+.5)*.5-.5,0),W-1.001); ga=int(gu); gf=gu-ga
            u=min(max((x+.5)*.125-.5,0),w-1.001);v=min(max((y+.5)*.125-.5,0),h-1.001);a=int(u);b=int(v);f=u-a;g=v-b
            for s in range(S):
                d=(G[s,gb,ga]*(1-gf)+G[s,gb,ga+1]*gf)*(1-gg)+(G[s,gb+1,ga]*(1-gf)+G[s,gb+1,ga+1]*gf)*gg
                g2=max(gb-3,0); up=(G[s,g2,ga]*(1-gf)+G[s,g2,ga+1]*gf)*(1-gg)+(G[s,g2+1,ga]*(1-gf)+G[s,g2+1,ga+1]*gf)*gg; rel=(d-up)/(d+up+0.15)      # a fold is bright where there is less above it, 4 cm up, and dull where there is more
                d=d*d/(d+Q[7])                                              # what is thin is clear water with a few bubbles, and those are in the grain
                if s==0: d+=N[y,x]
                if d<=1e-4: continue
                q=(sun[s,b,a]*(1-f)+sun[s,b,a+1]*f)*(1-g)+(sun[s,b+1,a]*(1-f)+sun[s,b+1,a+1]*f)*g
                q=q*(1-0.85*rel)+0.5*max(-rel,0.0)
                if s==0: q/=1+2*min(N[y,x],1.0)                              # and the bubbles in front catch the light
                e=np.exp(-d); c=T*(1-e); o[y,x,0]+=c; o[y,x,1]+=c*(0.7*np.exp(-Q[4]*q)+0.3*np.exp(-0.18*Q[4]*q))**1.6; o[y,x,2]+=c*(0.55+0.45*np.exp(-0.25*q)); T*=e
    return o
class Wash:
    def __init__(s,seed=5,look=None):
        s.Q=LOOK if look is None else np.array(look)
        s.r=np.random.default_rng(seed); s.P=np.zeros((COUNT,14)); s.at=0; s.g=0.0; s.gs=np.zeros(3); s.owed=0.0; s.T=0.0; s.K,s.E,s.F,s.N=modes(); s.side=1.0; s.stern=(0.0,0.0); s.H=np.zeros(WAVES)      # H: the sea's height along the trail, now
    def emit(s,boat,rps,turn,v,h,on,dt,pitch=0.0):
        """boat: how far along the trail; h: how high the shaft rides."""
        r=s.r; s.g+=-s.g*dt/0.18+r.normal()*np.sqrt(2*dt/0.18)*0.30; s.gs+=-s.gs*dt/0.35+r.normal(0,1,3)*np.sqrt(2*dt/0.35)
        loaded=1.0 if on<4 else max(0.7,1-(on-4)/12); s.owed+=19000*min(on/0.8,1)*loaded*np.exp(s.g-0.05)*dt; n=int(s.owed); s.owed-=n
        if n<1: return
        back=r.uniform(0,1,n)*dt; what=r.uniform(0,1,n); G=r.normal(size=(n,4)); blade=r.integers(0,3,n)*2.0944-(turn-2*np.pi*rps*back)
        tip=what<0.15; hub=what>0.93; a=blade+np.where(tip,0.16,1.0)*G[:,0]; q=np.where(tip,0.97+0.06*G[:,1],np.where(hub,0.15,0.42*np.sqrt(r.uniform(0.02,1,n))))*R
        z0=HUB[1]; s.stern=(boat+HUB[0],h); jet=max(0.357*rps-1.1*v,0.45)*(1.12-0.35*q/R); sw=0.22*jet
        P=np.zeros((n,14)); P[:,0]=boat+HUB[0]-0.05-v*-0-(v+jet)*back*0-jet*back-0.0; P[:,1]=q*np.cos(a); P[:,2]=z0+q*np.sin(a); P[:,3]=1e-3+back
        P[:,4]=-jet; fan=np.where(tip,0.0,0.33)*jet*q/R; P[:,5]=-sw*np.sin(a)*q/R+fan*np.cos(a); P[:,6]=sw*np.cos(a)*q/R+fan*np.sin(a)-0.13*jet        # it leaves narrow, and widens
        P[:,6]-=pitch*jet; P[:,4:7]+=np.where(tip,0.01,0.03)[:,None]*jet[:,None]*G[:,1:4]+GUST*jet[:,None]*s.gs
        k=np.where(tip,0,np.searchsorted(SHARE,r.uniform(0,1,n))); th=turn-2*np.pi*rps*back; P[:,8]=k+np.clip(0.5+0.30*np.sin(0.15*th)+0.24*np.sin(0.045*th+1)+0.16*np.sin(0.45*th+a+1)+0.06*G[:,3],0,0.98); P[:,9]=r.uniform(0.5,1.5,n)*np.where(tip,0.5,np.maximum(1+0.7*np.sin(0.61*th+a)+0.8*np.sin(1.37*th-2*a),0.05)); P[:,11]=r.uniform(0,1,n); w=k==3; P[w,4:7]+=0.25*jet[w,None]*r.normal(size=(w.sum(),3))
        P[tip,11]*=0.08; P[:,10]=jet*back
        i=(s.at+np.arange(n))%COUNT; s.P[i]=P; s.at=(s.at+n)%COUNT
    def step(s,dt):
        s.T+=dt; step(s.P,dt,s.K,s.E,s.F+1.1*s.N**0.67*s.T,s.N,RISE,LIFE,CORE,s.Q)
    def picture(s,both=False):
        I=np.zeros((SLICES,288,2048),np.float32); N=np.zeros((384,4096),np.float32); splat(s.P,I,LIFE,BRIGHT,s.side,s.Q,N,s.H,s.stern[0],s.stern[1],LETS); G=gather(I); sun=shade(G,s.Q[5]); D=G.reshape(SLICES,HEIGHT,-1,4).mean(3).sum(1)*PIXEL/DEEP; o=march(G,sun,s.Q,N); return (o,D) if both else o
