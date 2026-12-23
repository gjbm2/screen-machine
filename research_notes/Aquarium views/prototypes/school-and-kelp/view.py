"""Crude CPU picture of the school: size on screen, a TAA-U emulation of half-res rendering, and frames for an encode test."""
import numpy as np, math, sys, subprocess, os
os.makedirs('out',exist_ok=True)
from numba import njit, prange, set_num_threads
set_num_threads(2)
from school import School
from PIL import Image
L=0.19
SUN=np.array([0.25,0.93,0.27]); SUN/=np.linalg.norm(SUN)
@njit(fastmath=True)
def env(x,y,z):   # water light by direction: bright window above, dark below, plus the sun
    u=0.5+0.5*y; a=0.02+0.30*u**2.2
    g=max(0.0,x*0.25+y*0.93+z*0.27)
    s=0.9*max(0.0,(y-0.55)/0.45)+22*g**90
    return 0.35*a+0.7*s, 1.0*a+0.95*s, 1.35*a+1.0*s
@njit(parallel=True,fastmath=True,cache=True)
def draw(P,H,U,PP,HH,seed,W,Hh,F,jx,jy,img,dep,vel,frag):
    bg0=np.zeros((Hh,3))
    for y in prange(Hh):
        for x in range(W):
            e=0.5-(y+0.5)/Hh
            k=0.075+0.10*max(e+0.35,0.0)**1.3+0.05*math.exp(-((x/W-0.45)**2*9+(y/Hh+0.1)**2*5))
            img[y,x,0]=0.10*k; img[y,x,1]=0.62*k; img[y,x,2]=1.0*k; dep[y,x]=1e9; vel[y,x,0]=0; vel[y,x,1]=0
    n=len(P)
    for band in prange(4):
        y0b=band*Hh//4; y1b=(band+1)*Hh//4
        for i in range(n):
            z=-P[i,2]
            if z<0.5: continue
            sx=W/2+F*P[i,0]/z; sy=Hh/2-F*P[i,1]/z; s=F/z; hl=L/2*s
            if sy+hl+2<y0b or sy-hl-2>y1b or sx<-hl or sx>W+hl: continue
            ax=H[i,0]*hl; ay=-H[i,1]*hl; al=math.hypot(ax,ay)+1e-6; dx=ax/al; dy=ay/al
            half=0.105*L*s
            zz=-PP[i,2]; px=W/2+F*PP[i,0]/zz; py=Hh/2-F*PP[i,1]/zz; qx=HH[i,0]*L/2*F/zz; qy=-HH[i,1]*L/2*F/zz
            # view-facing frame of the body: u=dorsal vector, side=cross(h,u)
            hx,hy,hz=H[i]; ux,uy,uz=U[i]; bx=hy*uz-hz*uy; by=hz*ux-hx*uz; bz=hx*uy-hy*ux
            # direction to eye
            vx,vy,vz=-P[i,0],-P[i,1],-P[i,2]; l=math.sqrt(vx*vx+vy*vy+vz*vz); vx/=l; vy/=l; vz/=l
            if bx*vx+by*vy+bz*vz<0: bx=-bx; by=-by; bz=-bz
            # screen "across" axis in the world, perpendicular to h and view
            cx=hy*vz-hz*vy; cy=hz*vx-hx*vz; cz=hx*vy-hy*vx; cl=math.sqrt(cx*cx+cy*cy+cz*cz)+1e-6; cx/=cl; cy/=cl; cz/=cl
            if cy<0: cx=-cx; cy=-cy; cz=-cz
            tr=math.exp(-0.105*l); trr=math.exp(-0.32*l)
            ext=max(al,half*0.55); w=int(ext+half)+2
            for y in range(max(y0b,int(sy)-w),min(y1b,int(sy)+w+1)):
                for x in range(max(0,int(sx)-w),min(W,int(sx)+w+1)):
                    rx=x+0.5+jx-sx; ry=y+0.5+jy-sy
                    a=(rx*dx+ry*dy)/ext; b=(rx*(-dy)+ry*dx)
                    if dx<0: b=-b   # b>0 is up the screen? sign fixed so that +across is up
                    b=-b
                    if a>1 or a<-1: continue
                    # outline: snout +1, peduncle -0.72, forked tail
                    if a>-0.72: wd=half*math.sqrt(max(0.0,1-((a-0.14)/0.86)**2))*(0.86 if a<0.14 else 1.0)
                    else:
                        wd=half*0.95*(-0.72-a)/0.28+0.12*half
                        if abs(b)<wd*0.45*(-0.72-a)/0.28*2-0.02*half: continue
                    if abs(b)>wd: continue
                    if l>=dep[y,x]: continue
                    t=b/(wd+1e-6); c=math.sqrt(max(0.0,1-t*t))
                    nx=t*cx+c*vx; ny=t*cy+c*vy; nz=t*cz+c*vz
                    # sardines are flat-sided: pull the normal toward the flank
                    nx=0.45*nx+0.55*bx; ny=0.45*ny+0.55*by; nz=0.45*nz+0.55*bz
                    nx+=0.05*math.sin(a*37+seed[i]*9)*ux; ny+=0.05*math.sin(a*37+seed[i]*9)*uy
                    q=math.sqrt(nx*nx+ny*ny+nz*nz)+1e-6; nx/=q; ny/=q; nz/=q
                    d=nx*vx+ny*vy+nz*vz; r0,r1,r2=2*d*nx-vx,2*d*ny-vy,2*d*nz-vz
                    e0,e1,e2=env(r0,r1,r2)
                    dors=nx*ux+ny*uy+nz*uz; back=min(max((dors-0.25)*3.5,0.0),1.0)
                    m=0.85*(1-back)
                    lit=0.10+0.35*max(0.0,ny)
                    spot=0.35 if (abs(t-0.25)<0.16 and math.sin(a*21)>0.75 and a>-0.5) else 1.0
                    R=(m*e0+(1-m)*lit*0.10)*spot; G=(m*e1+(1-m)*lit*0.22)*spot; B=(m*e2+(1-m)*lit*0.28)*spot
                    bx0=0.10*0.115; 
                    img[y,x,0]=R*trr+0.0115*(1-trr); img[y,x,1]=G*tr+0.072*(1-tr); img[y,x,2]=B*tr+0.115*(1-tr)
                    dep[y,x]=l
                    # previous place of the same body point
                    A=a*ext/al if al>half*0.55 else a
                    ox=px+qx*A+(-dy)*(-b if dx>=0 else b); oy=py+qy*A+dx*(-b if dx>=0 else b)
                    vel[y,x,0]=(x+0.5+jx)-ox; vel[y,x,1]=(y+0.5+jy)-oy
            frag[band]+=1
@njit(parallel=True,fastmath=True,cache=True)
def taau(cur,dep,vel,hist,out,jx,jy,scale,alpha):
    h,w=cur.shape[:2]; HH,WW=out.shape[:2]
    for Y in prange(HH):
        lo=np.zeros(3); hi=np.zeros(3); acc=np.zeros(3); hs=np.zeros(3)
        for X in range(WW):
            cx=(X+0.5)/scale-jx; cy=(Y+0.5)/scale-jy; ix=int(math.floor(cx)); iy=int(math.floor(cy))
            lo[:]=1e9; hi[:]=-1e9; acc[:]=0; ws=0.0; best=2e9; vx=vy=0.0; mw=0.0
            for yy in range(iy-1,iy+2):
                for xx in range(ix-1,ix+2):
                    y=min(max(yy,0),h-1); x=min(max(xx,0),w-1)
                    if dep[y,x]<best: best=dep[y,x]; vx=vel[y,x,0]; vy=vel[y,x,1]
                    d=((xx+0.5-cx)**2+(yy+0.5-cy)**2)*scale*scale
                    q=math.exp(-d*0.9); ws+=q; mw=max(mw,math.exp(-d*0.9))
                    for c in range(3):
                        s=cur[y,x,c]; acc[c]+=q*s; lo[c]=min(lo[c],s); hi[c]=max(hi[c],s)
            hx=X+0.5-vx*scale; hy=Y+0.5-vy*scale
            a=alpha*max(mw,0.25)/0.6
            # Catmull-Rom history
            fx=hx-0.5; fy=hy-0.5; gx=int(math.floor(fx)); gy=int(math.floor(fy)); fx-=gx; fy-=gy
            wx=(-0.5*fx+fx*fx-0.5*fx**3,1-2.5*fx*fx+1.5*fx**3,0.5*fx+2*fx*fx-1.5*fx**3,-0.5*fx*fx+0.5*fx**3)
            wy=(-0.5*fy+fy*fy-0.5*fy**3,1-2.5*fy*fy+1.5*fy**3,0.5*fy+2*fy*fy-1.5*fy**3,-0.5*fy*fy+0.5*fy**3)
            hs[:]=0
            for m in range(4):
                yy=min(max(gy-1+m,0),HH-1)
                for n in range(4):
                    xx=min(max(gx-1+n,0),WW-1); q=wx[n]*wy[m]
                    for c in range(3): hs[c]+=q*hist[yy,xx,c]
            for c in range(3):
                v=min(max(hs[c],lo[c]),hi[c]); out[Y,X,c]=v+(acc[c]/(ws+1e-9)-v)*min(a,1.0)
def tone(x): 
    x=x*4.2; x=x*(2.51*x+0.03)/(x*(2.43*x+0.59)+0.14); return np.clip(x,0,1)**(1/2.2)
def halton(i,b):
    f=1;r=0
    while i: f/=b; r+=f*(i%b); i//=b
    return r
def frame_state(s,cam):
    P=s.p.copy(); P[:,2]-=cam; P[:,1]+=0.1
    up=np.array([0,1.,0]); H=s.h/np.linalg.norm(s.h,axis=1)[:,None]
    S=np.cross(H,up); S/=np.linalg.norm(S,axis=1)[:,None]+1e-9; U=np.cross(S,H)
    r=s.roll+0.10*np.sin(s.sa*1.3); U=U*np.cos(r)[:,None]+S*np.sin(r)[:,None]
    return P,H,U
def run(N,cam,frames,spacing=1.8,name='a',shark=False,warm=600,enc=True,ref_spp=8,mode='wide'):
    s=School(N,spacing=spacing); F=3084.0
    for _ in range(warm): s.step()
    if shark: s.shark[:]=[s.mill[3]+1.6,0,s.mill[3]*.95]; s.sh[:]=[-1,0,0]; s.R=2.0; [s.step() for _ in range(150)]
    print(name,N,s.stats(),flush=True)
    W,Hh=2560,1440; w,h=W//2,Hh//2
    files={}
    if enc:
        for k in ('ref','half'): files[k]=open(f'out/{name}_{k}.rgb','wb')
    img=np.zeros((Hh,W,3)); dep=np.zeros((Hh,W)); vel=np.zeros((Hh,W,2)); i2=np.zeros((h,w,3)); d2=np.zeros((h,w)); v2=np.zeros((h,w,2)); fr=np.zeros(4)
    hist=None; out=np.zeros((Hh,W,3)); prev=frame_state(s,cam); s.step()
    masks=[]
    for f in range(frames):
        P,H,U=frame_state(s,cam); ref=np.zeros((Hh,W,3))
        if f>=16 or not enc:
          for j in range(ref_spp):
            jx,jy=halton(j+1,2)-.5,halton(j+1,3)-.5; draw(P,H,U,prev[0],prev[1],s.sa*0+np.arange(N)*1.7,W,Hh,F,jx,jy,img,dep,vel,fr); ref+=img
          ref/=ref_spp
        if enc:
            k=f%16+1; jx,jy=halton(k,2)-.5,halton(k,3)-.5
            draw(P,H,U,prev[0],prev[1],np.arange(N)*1.7,w,h,F/2,jx,jy,i2,d2,v2,fr)
            c2=i2/(1+i2.max(2,keepdims=True)*4)   # weigh highlights down, as a real one does
            if hist is None: hist=np.repeat(np.repeat(c2,2,0),2,1)
            taau(c2,d2,v2,hist,out,jx,jy,2,0.10); hist=out.copy()
            hd=out/np.maximum(1-out.max(2,keepdims=True)*4,0.02)
            if f>=16:
                files['ref'].write((tone(ref)*255+.5).astype(np.uint8).tobytes()); files['half'].write((tone(hd)*255+.5).astype(np.uint8).tobytes())
        prev=(P,H,U); s.step()
    if enc: [x.close() for x in files.values()]
    if f>=16 or not enc: Image.fromarray((tone(ref)*255+.5).astype(np.uint8)).save(f'out/{name}_ref.png')
    if enc: Image.fromarray((tone(hd)*255+.5).astype(np.uint8)).save(f'out/{name}_half.png')
if __name__=='__main__':
    for N in (1500,3000,5000): run(N,10.0,1,name=f'n{N}',enc=False)
    run(1500,10.0,1,spacing=0.95,name='tight1500',enc=False)
    run(5000,10.0,1,name='shark5000',enc=False,shark=True)
