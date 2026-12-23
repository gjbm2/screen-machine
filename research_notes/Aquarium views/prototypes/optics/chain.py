import numpy as np, subprocess
from scipy.ndimage import gaussian_filter as G
W,H,N=1280,720,16
B=np.array([0,32,8,40,2,34,10,42,48,16,56,24,50,18,58,26,12,44,4,36,14,46,6,38,60,28,52,20,62,30,54,22,3,35,11,43,1,33,9,41,51,19,59,27,49,17,57,25,15,47,7,39,13,45,5,37,63,31,55,23,61,29,53,21]).reshape(8,8)
bay=lambda h,w:(np.tile(B,(h//8+1,w//8+1))[:h,:w]+.5)/64-.5
yy,xx=np.mgrid[0:H,0:W]
def ign(f): 
    x=xx+5.588238*f; y=yy+5.588238*f
    return np.modf(52.9829189*np.modf(.06711056*x+.00583715*y)[0])[0]-.5
t=(.75*yy/H+.25*np.hypot((xx-W*.6)/W,(yy-H*.2)/H))[...,None]; t=(t-t.min())/(t.max()-t.min())
SC={"moonlit blue":((9,30,52),(2,6,13)),"near black":((9,14,20),(1,2,4)),"jelly blue":((20,70,150),(6,24,78))}
M=np.array([[.2126,.7152,.0722],[-.114572,-.385428,.5],[.5,-.454153,-.045847]])
def toyuv(rgb):   # codes, 8-bit scale, float
    y=16+219/255*(rgb@M[0]); c=rgb.reshape(H//2,2,W//2,2,3).mean((1,3)); return y,128+224/255*(c@M[1]),128+224/255*(c@M[2])
def torgb(y,u,v):
    up=lambda a:np.kron(a,np.ones((2,2))); l=255/219*(y-16);u=255/224*(up(u)-128);v=255/224*(up(v)-128)
    return np.stack([l+1.5748*v,l-.18732*u-.46812*v,l+1.8556*u],-1)
def q(a,bits,d): s=2**(bits-8); return np.clip(np.floor(a*s+.5+d),0,2**bits-1)/s
def codec(fr,bits,mbps,fps,gop):
    fmt="yuv420p" if bits==8 else "yuv420p10le"; s=2**(bits-8); ty=np.uint8 if bits==8 else np.dtype("<u2")
    raw=b"".join((p*s).round().astype(ty).tobytes() for f in fr for p in f)
    com=["nice","-n","19","ffmpeg","-v","error","-f","rawvideo","-pix_fmt",fmt,"-s",f"{W}x{H}","-r",str(fps),"-i","-"]
    r=subprocess.run(com+["-c:v","libx265","-preset","superfast","-tune","zerolatency","-b:v",f"{mbps}M","-x265-params",f"pools=4:log-level=none:keyint={gop}:vbv-maxrate={int(mbps*1250)}:vbv-bufsize={int(mbps*1000)}","-f","hevc","-"],input=raw,capture_output=True)
    d=subprocess.run(["ffmpeg","-v","error","-f","hevc","-i","-","-f","rawvideo","-pix_fmt",fmt,"-"],input=r.stdout,capture_output=True).stdout
    a=np.frombuffer(d,ty).astype(float)/s; n=W*H; a=a.reshape(-1,n*3//2)
    return [(f[:n].reshape(H,W),f[n:n+n//4].reshape(H//2,W//2),f[n+n//4:].reshape(H//2,W//2)) for f in a],len(r.stdout)*8*fps/len(fr)/1e6
def deband(y):    # stand-in for gpu.py: 8-px cells at 720p, within 24 cells... same rule: smooth areas, within 1.6 codes
    s=y
    for _ in range(3): s=G(s,40)*0+box(s,65)
    w=1-np.clip((np.abs(y-s)-.96)/.64,0,1); return y+w*(s-y)
from scipy.ndimage import uniform_filter
box=lambda a,k:uniform_filter(a,k,mode="nearest")
def route(ideal,link,frame,out,dither=True,use=True):
    A=[]
    for f in range(N):
        d=ign(f) if dither else 0; y,u,v=toyuv(ideal)
        A.append((q(y,link,d),q(u,link,d[::2,::2] if dither else 0),q(v,link,-d[::2,::2] if dither else 0)))
    ra=rb=0
    if use: A,ra=codec(A,link,30,60,1000)
    R=[]
    for f in A:
        rgb=torgb(*f); 
        rgb=q(np.clip(rgb,0,255),8,bay(H,W)[...,None]) if frame==8 else rgb
        y,u,v=toyuv(rgb); dy=bay(H,W); dc=bay(H//2,W//2)
        y=deband(y) if dither else y
        R.append((q(y,out,dy),q(u,out,dc),q(v,out,-dc)))
    if use: R,rb=codec(R,out,3.3,30,30)
    # browser: 8-bit rgb, rounded
    return [np.clip(np.round(torgb(*f)),0,255) for f in R],ra,rb
lin=lambda c:(np.clip(c,0,255)/255)**2.2
if __name__=="__main__":
  import sys
  for name,(a,b) in [(sys.argv[1],SC[sys.argv[1]])]:
    ideal=np.array(b)+(np.array(a)-np.array(b))*(1-t)**1.5
    print(name)
    Li=lin(ideal)@M[0]; e=48
    for lab,arg in (("8 link, 8 frame, 8 out, no dither, no codec",(8,8,8,False,False)),("today, no codec",(8,8,8,True,False)),("8 link, 8 frame, 8 out (today)",(8,8,8)),("10 link, 8 frame, 8 out",(10,8,8)),("10 link, 16 frame, 8 out",(10,16,8)),("10 link, 16 frame, 10 out",(10,16,10)),("8 link, 16 frame, 10 out",(8,16,10))):
        fr,ra,rb=route(ideal,*arg); fr=np.array(fr[-8:]); m=fr[-1]
        L=lin(m)@M[0]; r=np.stack([ (G(m[...,c],5)-G(m[...,c],40)-G(ideal[...,c],5)+G(ideal[...,c],40)) for c in range(3)],-1)[e:-e,e:-e]
        c=((G(L,5)-G(L,40)-G(Li,5)+G(Li,40))/G(Li,40))[e:-e,e:-e]
        print("  %-46s band error R %.2f G %.2f B %.2f codes rms; luminance contrast rms %.2f%% 99.9th %.2f%%; flicker %.2f codes; Mbit %.1f %.1f"%(lab,*np.sqrt((r**2).mean((0,1))),100*c.std(),100*np.quantile(abs(c),.999),fr.std(0).mean(),ra,rb),flush=True)
