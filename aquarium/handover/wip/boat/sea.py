"""The plug-in's sea (SMSea.usf) in numpy, and the boat's own wave map (Tessendorf's eWave). Metres, x into the scene, y right, z up."""
import numpy as np
from scipy import fft as sf
G=9.81
TILE=(23.0,7.3,2.4); TX=((1.0,0.0),(0.7986,0.6018),(0.9336,-0.3584))
FROM=(0.2,5.2,16.0); TO=(5.2,16.0,300.0)

class Sea:
    def __init__(s,wind=7.0,angle=35.0,fetch=4000.0,chop=1.4,n=128,depth=3.5,seed=5,swell=(0.35,0.94,0.20,0.1366)):
        rng=np.random.default_rng(seed); s.n=n; s.chop=chop; s.depth=depth
        a=0.076*(wind*wind/(fetch*G))**0.22; pk=22*(G*G/(wind*fetch))**(1/3); ang=np.radians(angle)
        s.kv=[];s.h0=[];s.w=[]
        for t in range(3):
            i=(np.arange(n)-n//2)*2*np.pi/TILE[t]; kx,ky=np.meshgrid(i,i)      # [y,x]
            X=TX[t]; KX=kx*X[0]-ky*X[1]; KY=kx*X[1]+ky*X[0]; k=np.hypot(KX,KY)+1e-9
            A=k*depth; B=np.tanh(A); w=np.sqrt(G*k*B); slow=0.5*G*(B+A*np.maximum(1-B*B,0))/w
            p=w/pk; th=np.arctan2(KY,KX)-ang
            S=np.where(w<=pk,6.97*p**4.06,9.77*p**(-2.33-1.45*(wind*pk/G-1.17)))+16*np.tanh(pk/w)*0.45**2
            q=np.sqrt(S); nrm=np.where(S<0.4,0.5/np.pi+S*(0.220636+S*(-0.109+S*0.09)),(q*0.5+0.0625/q)/np.sqrt(np.pi))
            lh=nrm*np.maximum(np.abs(np.cos(th/2)),1e-6)**(2*S); way=lh*0.8+0.2*0.5/np.pi
            sg=np.where(w<=pk,0.07,0.09); r=np.exp(-(w-pk)**2/(2*(sg*pk)**2))
            tm=a*G*G/w**5*np.exp(-1.25*(pk/w)**4)*3.3**r; H=np.minimum(w*np.sqrt(depth/G),2)
            tm*=np.where(H<=1,0.5*H*H,1-0.5*(2-H)**2)
            E=tm*way*slow/k*(2*np.pi/TILE[t])**2*np.exp(-(0.012*k)**2)
            E[(k<FROM[t])|(k>=min(TO[t],0.95*np.pi*n/TILE[t]))]=0
            g=(rng.standard_normal((n,n))+1j*rng.standard_normal((n,n)))*0.5*np.sqrt(E)
            s.kv.append((KX,KY,k)); s.h0.append(g); s.w.append(np.sqrt((G*k+7.4e-5*k**3)*np.tanh(np.minimum(k*depth,20))))
        s.swell_=swell; s.sw_amp=swell[2]*np.tanh(swell[3]*depth); s.sw_w=np.sqrt(G*swell[3]*np.tanh(swell[3]*depth))
        s.noise=[rng.uniform(-1,1,(5,5)),rng.uniform(-1,1,(3,3))]
    def heights(s,t):
        """Tiles 0 and 1 only, height and gust, for the hull: the last column is the gust, as in maps()."""
        n=s.n; out=[]
        if not hasattr(s,'sgn'):
            s.sgn=((-1.0)**np.add.outer(np.arange(n),np.arange(n))).astype(np.float32); s.m_=[np.roll(np.conj(h[::-1,::-1]),(1,1),(0,1)).astype(np.complex64) for h in s.h0]; s.h_=[h.astype(np.complex64) for h in s.h0]; s.w_=[w.astype(np.float64) for w in s.w]
        for i in range(2):
            e=np.exp(-1j*s.w_[i]*t).astype(np.complex64); H=s.h_[i]*e+s.m_[i]*np.conj(e)
            out.append(np.stack([np.real(sf.ifft2(H))*s.sgn*n*n,s.gust(i,t)],-1).astype(np.float32))
        return out
    def gust(s,i,t):
        n=s.n;c=(5,3)[i]; u=(np.arange(n)/n-0.02*t*(1,1.4)[i]/ (4,2)[i])*c; j=np.floor(u).astype(int); fr=u-j; fr=fr**3*(fr*(fr*6-15)+10)
        N=s.noise[i]; J=j%c; K=(j+1)%c; a=N[J][:,J]*(1-fr)+N[J][:,K]*fr; b=N[K][:,J]*(1-fr)+N[K][:,K]*fr
        return 1+(0.6,0.35)[i]*(a*(1-fr)[:,None]+b*fr[:,None])
    def maps(s,t):
        """Per tile: [n,n,6] height, dx, dy, slope x, slope y (of the moved surface), gust."""
        out=[]; n=s.n; sgn=(-1.0)**np.add.outer(np.arange(n),np.arange(n))
        for i in range(3):
            KX,KY,k=s.kv[i]; e=np.exp(-1j*s.w[i]*t); h0=s.h0[i]
            m=np.roll(np.conj(h0[::-1,::-1]),(1,1),(0,1)); H=h0*e+m*np.conj(e); I=1j*H
            f=lambda F:np.real(sf.ifft2(sf.ifftshift(F)))*n*n
            X=f(I*KX/k)*s.chop;Y=f(I*KY/k)*s.chop;h=f(H);hx=f(I*KX);hy=f(I*KY)
            XX=f(-H*KX*KX/k)*s.chop;YY=f(-H*KY*KY/k)*s.chop;XY=f(-H*KX*KY/k)*s.chop
            fold=(1+XX)*(1+YY)-XY*XY; d=np.maximum(fold,0.15)
            g=np.ones((n,n))
            if i<2:
                c=(5,3)[i]; u=(np.arange(n)/n-0.02*t*(1,1.4)[i]/ (4,2)[i])*c; j=np.floor(u).astype(int); fr=u-j; fr=fr**3*(fr*(fr*6-15)+10)
                N=s.noise[i]; J=j%c; K=(j+1)%c; a=N[J][:,J]*(1-fr)+N[J][:,K]*fr; b=N[K][:,J]*(1-fr)+N[K][:,K]*fr
                g=1+(0.6,0.35)[i]*(a*(1-fr)[:,None]+b*fr[:,None])
            out.append(np.stack([h,X,Y,(hx*(1+YY)-hy*XY)/d,(hy*(1+XX)-hx*XY)/d,g],-1).astype(np.float32))
        return out
    def swell(s,x,y,t):
        dx,dy,_,k=s.swell_; a=k*(dx*x+dy*y)-s.sw_w*t
        return s.sw_amp*np.sin(a), s.sw_amp*k*np.cos(a)

class Wake:
    """Height eta and potential phi on a square of side L that wraps round, fixed to the world. x along axis 1."""
    def __init__(s,n=512,L=25.6,depth=4.2,dt=1/60):
        s.n,s.L,s.dt,s.d=n,L,dt,L/n
        k1=2*np.pi*sf.fftfreq(n,s.d); kr=2*np.pi*sf.rfftfreq(n,s.d); s.kx,s.ky=np.meshgrid(kr,k1); k=np.hypot(s.kx,s.ky); s.k=k
        th=np.tanh(np.minimum(k*depth,20)); w=np.sqrt((G*k+7.4e-5*k**3)*th); s.kt=k*th
        sm=np.exp(-dt*(2.0*(k*s.d/1.6)**6+0.0*k))       # only what the grid cannot carry is taken out
        s.c=np.cos(w*dt)*sm; s.a=np.where(k>0,s.kt/np.maximum(w,1e-9)*np.sin(w*dt),0)*sm; s.b=np.where(k>0,w/np.maximum(s.kt,1e-9)*np.sin(w*dt),0)*sm
        s.eta=np.zeros((n,n),np.float32); s.phi=np.zeros((n,n),np.float32); s.c,s.a,s.b,s.kt=[q.astype(np.float32) for q in (s.c,s.a,s.b,s.kt)]; s.calm=np.zeros((n,n),np.float32)
        s.x=(np.arange(n)+0.5)*s.d
    def rel(s,cx,cy):
        """Each cell's place relative to (cx,cy), the nearest copy of it."""
        f=lambda c:(s.x-c+s.L/2)%s.L-s.L/2
        return f(cx)[None,:],f(cy)[:,None]
    def step(s,press,keep):
        """press: the head p/(rho g) that pushes the water down (m). keep: 1, less where waves are taken out."""
        s.phi-=(s.dt*G*press).astype(np.float32)
        E,P=sf.rfft2(s.eta),sf.rfft2(s.phi); P[0,0]=0
        s.eta=sf.irfft2(s.c*E+s.a*P,(s.n,s.n))*keep; s.phi=sf.irfft2(s.c*P-s.b*E,(s.n,s.n))*keep
        s.w=None
    def vertical(s):
        return sf.irfft2(s.kt*sf.rfft2(s.phi),(s.n,s.n))
