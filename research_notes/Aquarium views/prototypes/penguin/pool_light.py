import sys, math, numpy as np
sys.path.insert(0,str(__import__("pathlib").Path(__file__).resolve().parents[4])+'/aquarium/unreal/Python')
import aq_waves
# 1. how good is the reef's one-step caustic for a shallow pool? forward trace of the same waves is the truth.
def field(W,p,t=0.):
    g=np.zeros(p.shape); h=np.zeros(p.shape[:-1]+(3,))
    for kx,ky,a,w,ph in W:
        q=kx*p[...,0]+ky*p[...,1]-w*t+ph; c=np.cos(q)*a; s=np.sin(q)*a
        g[...,0]+=kx*c; g[...,1]+=ky*c
        h[...,0]-=kx*kx*s; h[...,1]-=kx*ky*s; h[...,2]-=ky*ky*s
    return g,h
def short(W,d,blur):       # the shader's filter
    return [(kx,ky,a*math.exp(-0.5*(kx*kx+ky*ky)*blur*blur),w,ph) for kx,ky,a,w,ph in W]
def compare(name,W,depth):
    L,n=4.0,300; blur=0.012+0.004*depth+2.5*0.0009
    x=(np.arange(n)+.5)/n*L; P=np.stack(np.meshgrid(x,x),-1)
    Wb=short(W,depth,blur); b=0.25*depth
    s=P-b*field(Wb,P)[0]; h=field(Wb,s)[1]
    det=(1+b*h[...,0])*(1+b*h[...,2])-b*b*h[...,1]**2
    c=1/np.sqrt(det*det+0.30**2)
    rng=np.random.default_rng(1); m=700_000; H=np.zeros((n,n))
    for _ in range(2):
        q=(rng.random((m,2))*(L+2)-1).astype('f4'); g=sum(np.cos(kx*q[:,0]+ky*q[:,1]+ph)[:,None]*np.array([kx*a,ky*a],'f4') for kx,ky,a,w,ph in W); land=q+b*g+rng.normal(0,0.012+0.002*depth,(m,2))
        H+=np.histogram2d(land[:,1],land[:,0],bins=n,range=((0,L),(0,L)))[0]
    H/=H[30:-30,30:-30].mean(); c/=c.mean()
    a=c[30:-30,30:-30]; e=H[30:-30,30:-30]
    neg=(det<0).mean()
    print(f"{name:26s} depth {depth:.1f} m: match {np.corrcoef(a.ravel(),e.ravel())[0,1]:.2f}, contrast shader {a.std():.2f} true {e.std():.2f}, 99.5% level {np.percentile(a,99.5):.1f}/{np.percentile(e,99.5):.1f}, folded {neg*100:.0f}% of the floor")
    return a,e
from PIL import Image
out=[]
for nm,kw,ds in (("reef waves",{},(4.2,)),
              ("pool, calm",dict(n=20,shortest=.10,longest=1.2,slope=.05),(1.5,2.5)),
              ("pool, birds stirring",dict(n=20,shortest=.10,longest=1.2,slope=.10),(1.5,2.5))):
    W=aq_waves.waves(**kw)
    for d in ds:
        a,e=compare(nm,W,d)
        if nm!="reef waves" and d==1.5: out.append(np.hstack([a,e]))
Image.fromarray((np.clip(np.vstack(out)/4,0,1)**.45*255).astype('uint8')).save('caustic_check.png')
# 2. recess
e=2.75
print()
for r in (0.42,0.5):
  for t in (0.2,0.4,0.6):
    a=e+t; on=r*e/a
    k=1.34; 
    print(f"clear radius {r} at {t} m behind the TV: drawn radius {on*1000:.0f} mm, straight tunnel shows {(r-on)*1000:.0f} mm of rim ({(r-on)/on*100:.0f}% of drawn radius); 1 m step aside should slide window {t/a*1000:.0f} mm; circle area {math.pi*on*on/(1.65*.928)*100:.0f}% of picture; flat pane: moved eye {k*a:.2f} m, tunnel built {k*t:.2f} m deep; near plane {k*e:.2f} m")
# 3. budgets
print()
def tot(f,views,fog=True,shadow=(2.7,3.0),extra=0.):
    s=(f/50)**2; per=(0.6*fog+1.9+1.9)*s+2.0
    return (shadow[0] if views==1 else shadow[1])+views*(per+extra*s)
for f in (50,60,67,75):
    print(f, "as gaps note: %.1f %.1f | no volumetric fog: %.1f %.1f | + new work 0.6 ms/view at 50%%: %.1f %.1f"%(tot(f,1),tot(f,2),tot(f,1,False),tot(f,2,False),tot(f,1,False,extra=.6),tot(f,2,False,extra=.6)))
# 4. Schwarz: angles
print("critical elevation for Snell's window", math.degrees(math.acos(1/1.333)))
# 5. bubbles: on-screen size, life size at glass
for d in (1,3,10): print(d,"mm bubble", round(d/1000/(1.65/2560)*0.67,2),"internal px at 67% of 2560")
# flipper tip speed
for f_,A,L in ((2.5,45,.18),(3.5,45,.18)):
    v=2*math.pi*f_*math.radians(A)*L; print("flipper tip %.1f Hz +/-%d deg, %.2f m: peak %.2f m/s = %.0f mm = %.0f px (2560) a frame at 30, %.1f frames a beat"%(f_,A,L,v,v/30*1000,v/30/(1.65/2560),30/f_))
# 6. overlap of two windows 3.98 m apart
for nm,ang in (("flat",7),("cap .25r",13),("cap .5r",20),("hemisphere",33)): print(nm,"views meet at", round((3.98-1.04)/2/math.tan(math.radians(ang)),1),"m into the pool")
