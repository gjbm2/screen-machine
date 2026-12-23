# single-scatter picture of lamps in sea water, seen from inside a sphere. numpy only, one core.
import numpy as np, sys
from PIL import Image, ImageDraw
np.random.seed(3)
W,H=480,270; HF=np.tan(np.radians(29)); GLASS=0.9
A=np.array([0.22,0.050,0.012])          # absorption 1/m at about 600, 545, 455 nm (Pope and Fry)
def phase(c,g=0.92,back=0.03):
    hg=(1-g*g)/(4*np.pi*(1+g*g-2*g*c)**1.5); return (1-back)*hg+back/(4*np.pi)
def spot(P,lp,ax,half):
    d=P-lp; r2=(d*d).sum(-1); r=np.sqrt(r2); ax=np.array(ax,float); ax/=np.linalg.norm(ax)
    c=(d@ax)/r; I=np.exp(-0.5*(np.degrees(np.arccos(np.clip(c,-1,1)))/half)**2*1.386)   # half = angle of half brightness
    return d/r[...,None],r,I
x=(np.arange(W)+.5)/W*2-1; y=1-(np.arange(H)+.5)/H*2
R=np.stack(np.broadcast_arrays(x[None,:]*HF,y[:,None]*HF*H/W,-1.0),-1); R/=np.linalg.norm(R,axis=-1,keepdims=True)
def light(P,V,lamps,b):
    """radiance scattered toward the eye per metre at P, and irradiance"""
    E=np.zeros(P.shape); S=np.zeros(P.shape)
    for lp,ax,half,pw in lamps:
        u,r,I=spot(P,np.array(lp,float),ax,half)
        e=pw*(I/np.maximum(r*r,.02))[...,None]*np.exp(-(A+b)*r[...,None])
        E+=e; S+=e*phase((u*V).sum(-1)*-1.0)[...,None]*b
    return S,E
def render(lamps,b,name,gain=1.0,haze=1.0,fish=((0.15,0.05,2.6,.30,.10),(-1.6,.4,6.0,.30,.10)),snow=900,amb=(0,0,0)):
    n=44; far=30.0; t0=GLASS/-R[...,2]
    e=np.linspace(0,1,n+1)**2.0; L=np.zeros((H,W,3)); first=np.zeros((H,W,3))
    for i in range(n):
        ta=t0+(far-t0)*e[i]; tb=t0+(far-t0)*e[i+1]; tm=.5*(ta+tb); P=R*tm[...,None]
        S,_=light(P,R,lamps,b); path=(tm-t0)[...,None]
        L+=haze*S*np.exp(-(A+b)*path)*(tb-ta)[...,None]
        if i==30: pass
    # reference: white card facing the eye at 3 m
    P=np.array([[0,0,-3.0]]); _,E=light(P,P/3.0,lamps,b); card=E[0]/np.pi*np.exp(-(A+b)*(3.0-GLASS))
    img=L+np.array(amb)*card[1]
    # snow: small white grains, lit
    ps=np.random.uniform([-6,-3.6,-11],[6,3.6,-.95],(snow*14,3)); dz=-ps[:,2]
    px=(ps[:,0]/dz/HF+1)/2*W; py=(1-ps[:,1]/dz/(HF*H/W))/2*H; ok=(px>1)&(px<W-2)&(py>1)&(py<H-2); ps,px,py,dz=ps[ok],px[ok],py[ok],dz[ok]
    r=0.0006*np.exp(np.random.normal(0,.55,len(ps))); d=np.linalg.norm(ps,axis=1); _,E=light(ps,ps/d[:,None],lamps,b)
    c=.5*E/np.pi*np.exp(-(A+b)*(d-GLASS/ (dz/d))[:,None]); half=HF*dz/ (W/2); cov=np.pi*(r/half)**2
    for k in range(len(ps)): img[int(py[k]),int(px[k])]+=c[k]*min(cov[k],1.0)
    yy,xx=np.mgrid[0:H,0:W]
    for fx,fy,fz,a,bb in fish:
        cx=(fx/fz/HF+1)/2*W; cy=(1-fy/fz/(HF*H/W))/2*H; ra=a/2/fz/HF*W/2; rb=bb/2/fz/HF*W/2*1.3
        q=((xx-cx)/ra)**2+((yy-cy)/rb)**2; m=q<1
        P=np.array([[fx,fy,-fz]]); _,E=light(P,P/fz,lamps,b); sh=np.sqrt(np.clip(1-q,0,1))
        dd=np.linalg.norm(P); T=np.exp(-(A+b)*(dd-GLASS)); veil=L[int(cy),int(cx)]*0
        for i in range(n):          # veil between glass and the fish
            t=GLASS+(dd-GLASS)*(i+.5)/n; Pp=P/dd*t; S,_=light(Pp,P/dd,lamps,b); veil=veil+haze*S[0]*np.exp(-(A+b)*(t-GLASS))*(dd-GLASS)/n
        img[m]=(0.10*E[0]/np.pi*T)*(.35+.65*sh[m][:,None])*np.array([1,.86,.75])+veil
    k=0.30/card[1]*gain                              # exposure: the white card at 3 m = 0.30 linear in green
    wb=np.array([1.0,1,1]); v=np.clip(img*k*wb,0,None); v=1-np.exp(-v*1.15)
    s=np.where(v<=.0031308,12.92*v,1.055*np.clip(v,1e-9,None)**(1/2.4)-.055)
    im=Image.fromarray((np.clip(s+np.random.uniform(-.5,.5,s.shape)/255,0,1)*255+.5).astype('uint8'))
    a=np.asarray(im); g=lambda X,Y:tuple(int(q) for q in np.median(a[int(Y*H)-8:int(Y*H)+8,int(X*W)-8:int(X*W)+8].reshape(-1,3),0))
    print(f'{name:34s} centre {g(.75,.45)} centre-top {g(.5,.15)} left {g(.06,.5)} right {g(.94,.5)} bottom {g(.5,.9)} corner {g(.05,.92)} card@3m rel green {card/card[1]}')
    ImageDraw.Draw(im).text((5,5),name,fill=(255,255,255)); return im

key=[((-1.8,1.1,.2),(.50,-.28,-1),18,3.0),((1.7,-.7,.2),(-.30,.12,-1),18,0.9)]
mast=[((6.5,4.2,-9.),(-1,-.42,-.10),34,26.)]
F=((0.15,0.05,2.6,.30,.12),(-1.7,.5,6.5,.9,.16),(2.3,.55,8.5,1.6,.22))
ims=[render(key,.10,'1 key lamps, white card 0.30',fish=F),
 render(key,.10,'2 same, camera 12x more open',12,fish=F),
 render(key,.10,'3 haze x8, 1.6x open',1.6,8,fish=F),
 render(key+mast,.10,'4 key + side mast lamp',1.6,1,fish=F),
 render(key+mast,.10,'5 key + mast, haze x3',1.6,3,fish=F),
 render(mast,.10,'6 mast alone, haze x3',1.6,3,fish=F)]
S=Image.new('RGB',(W*2,H*3))
for i,im in enumerate(ims): S.paste(im,((i%2)*W,(i//2)*H))
S.save('lamps2.png')
