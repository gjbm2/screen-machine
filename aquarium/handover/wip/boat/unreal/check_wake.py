"""The arithmetic of plugin/Shaders/SMWake.usf, line for line in numpy, against the offline model that the owner approved. No engine, no compiler.
Run in the scratch folder's w/ (it needs sea.py, hull.py, draw.py):  ../go.sh <this file>"""
import sys; sys.path.insert(0,'.')
import numpy as np
from sea import Wake
import hull
N=256; L=25.6; CELL=L/N; G=9.81; D=3.2
def fft_lines(F):                       # FftCS along axis 1
    line=F.copy(); col=np.arange(N)
    for stage in range(8):
        stride=1<<stage; I=col>>(stage+1); J=col&(stride-1)
        up=line[:,stride*I+J]; low=line[:,stride*I+J+N//2]
        tw=np.exp(1j*np.pi*J/stride)*np.where(col&stride,-1,1); line=up+low*tw
    return line
T=lambda F: fft_lines(fft_lines(F).T).T
def travel(W,dt):
    o=(N-np.arange(N))%N; Z=np.conj(W); O=W[o][:,o]; E=0.5*(Z+O); H=0.5*(Z-O); P=H.imag-1j*H.real
    i=np.arange(N); k=(i-N*(i>=N//2))*2*np.pi/L; K=np.hypot(k[None],k[:,None]); K0=np.where(K>0,K,1)
    th=np.tanh(np.minimum(K0*D,6)); w=np.sqrt((G*K0+7.4e-5*K0**3)*th); s,c=np.sin(w*dt),np.cos(w*dt)
    E1=np.where(K>0,c*E+K0*th/w*s*P,E); P1=np.where(K>0,c*P-w/(K0*th)*s*E,0)
    return (E1+1j*P1)*np.exp(-dt*2*(K*CELL/1.6)**6)/N**2
rng=np.random.default_rng(1); dt=1/30; wk=Wake(n=N,depth=D,dt=dt); from scipy.ndimage import gaussian_filter as gf
wk.eta=gf(rng.normal(size=(N,N)),3,mode='wrap').astype(np.float32); wk.phi=gf(rng.normal(size=(N,N)),3,mode='wrap').astype(np.float32)
e,p=wk.eta.astype(float),wk.phi.astype(float)
assert np.allclose(fft_lines(e[:4]+0j),np.fft.ifft(e[:4],axis=1)*N)
for i in range(30):
    wk.step(np.zeros((N,N)),1.0); z=T(travel(T(e-1j*p),dt)); e,p=z.real,z.imag
print('a second of free waves, shader against the model: height off by %.2e of %.3f, potential by %.2e of %.3f'%(abs(e-wk.eta).max(),wk.eta.std(),abs(p-p.mean()-wk.phi+wk.phi.mean()).max(),wk.phi.std()))
# the hull's formula against hull.py
def beam(s):
    u=(s+2.8)/5.6; return np.where((u<0)|(u>=1),0,np.where(u<.42,.93*(1-.36*((.42-u)/.42)**2),.93*(1-np.maximum((u-.42)/.58,0)**2.1)))
def draught(s):
    u=(s+2.8)/5.6; return np.where((u<0)|(u>=1),0,np.where(u<.45,.09+.25*(1-((.45-u)/.45)**2),.34*np.maximum(1-np.maximum((u-.45)/.55,0)**3,0)**.6))
s,r=np.meshgrid(np.linspace(-3,3,121),np.linspace(-1.1,1.1,45),indexing='ij'); b=beam(s); q=abs(r)/np.maximum(b,1e-3); m=np.where((b<=1e-3)|(q>=1),0,draught(s)*np.maximum(1-np.minimum(q,1)**2.3,0)**.62)
print('hull formula off by %.1e m'%abs(m-hull.bottoms(s,r)).max())
from draw import shade_table
O=shade_table(); S,R,Z=np.meshgrid(np.arange(41)/4-5,np.arange(17)/4,np.arange(20)/5,indexing='ij'); X=abs(S+.15); h=lambda a:.5+.5*np.tanh(a)
Q=np.clip(.638*h((2.674-X)/(.05+.171*Z))*h((.767-R)/(.05+.149*Z))/(1+.056*Z*Z)+.401*h((1.832-X)/(.05+.541*Z))*h((1.064-R)/(.05+.550*Z)),0,1)
print('shade formula off by %.3f on average (rms) of at most 1'%(Q-O)[Z>.25].std())
# the wash: every parcel's bubble lands in the picture once, whatever its size
def put(img,at,level,amount):
    x=at/2**level-.5; f=x-np.floor(x); c=np.floor(x).astype(int); a=(.01*2**level)**2
    for j in range(4):
        o=np.array((j&1,j>>1)); w=np.where(o,f,1-f); img[level][tuple((c+o)[::-1])]+=amount/a*w.prod()
from scipy.ndimage import convolve,map_coordinates
for wide in (.012,.03,.09,.15):
    img=[np.zeros((256>>l,2048>>l)) for l in range(5)]; lev=np.clip(np.log2(wide/.01),0,3.999); a=np.array((900.3,130.7)); f=lev%1
    put(img,a,int(lev),1e-4*(1-f)); put(img,a,int(lev)+1,1e-4*f); up=None
    for l in range(4,-1,-1):
        g=convolve(img[l],np.outer((1,2,1),(1,2,1))/16,mode='constant')
        if up is not None:
            yy,xx=np.mgrid[0:g.shape[0],0:g.shape[1]]; g=g+map_coordinates(up,[(yy+.5)/2-.5,(xx+.5)/2-.5],order=1,mode='nearest')
        up=g
    x=(np.arange(2048)+.5)*.01; px=up.sum(0); mx=(px*x).sum()/px.sum(); sd=np.sqrt((px*(x-mx)**2).sum()/px.sum())
    print('a parcel %.3f m wide: total %.4f of what was put in, %.3f m wide in the picture, middle off by %.1f mm'%(wide,up.sum()*1e-4/1e-4,sd,1000*(mx-9.003)))
