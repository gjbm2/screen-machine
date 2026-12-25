"""Does the wash end on a straight line? python edges.py CLIP.mp4 ENGINE_AT [OUT.png]     ENGINE_AT: s into the clip at which the engine starts
Every 0.25 s for 10 s, and then every second: the picture less the one before the engine started (the middle of six), so that the reef drops out. A straight edge is a
step that stands at one place all along a line: the light 3 to 14 pixels to one side of it less that on the other (of a picture 960 wide), the middle value (median)
of all that lies along the line, over at least a third of the picture's height (upright lines) or a quarter of its width (level ones, tilted by up to 1.5 degrees; over the reef and the sand only the
light on them changes, so the lowest 30% are left out).
A lobe's rim is as steep, but nowhere straight for so long. Printed: the worst upright and the worst level step, in levels of 255, and where."""
import sys,subprocess,numpy as np
from scipy.ndimage import uniform_filter1d as uni, uniform_filter as box
W,H=960,540
def frames(f):
    """Four pictures a second."""
    q=subprocess.run(['ffmpeg','-v','error','-threads','1','-i',f,'-vf','fps=4,scale=%d:%d:flags=area,format=rgb24'%(W,H),'-f','rawvideo','-'],capture_output=True).stdout
    return np.frombuffer(q,np.uint8).reshape(-1,H,W,3)
def step(D,near=3,wide=11):
    """D (rows, along): at each place along, the mean over near+1..near+wide on the right less the left."""
    c=np.cumsum(np.pad(D,((0,0),(1,0))),1); n=D.shape[1]; x=np.arange(n); a=lambda i,j:(c[:,np.clip(j,0,n)]-c[:,np.clip(i,0,n)])/wide
    s=a(x+near,x+near+wide)-a(x-near-wide,x-near); s[:,:near+wide+2]=0; s[:,n-near-wide-2:]=0; return s
def water(B):
    """Where the picture is open water: blue, and smooth. The rim of a coral in front of a bright cloud is a step too, but not the cloud's."""
    g=B.mean(2); rough=np.sqrt(np.maximum(box(g*g,13)-box(g,13)**2,0)); return (B[...,2]-B[...,0]>60)&(rough<7)
def worst(D,M,long_,tilts):
    """The strongest straight step across the rows of D, over a stretch of long_ rows: the median along it, so that a rim that wanders does not count."""
    S=np.where(np.abs(step(M.astype(np.float32)))+(1-uni(M.astype(np.float32),29,1))<0.02,step(D),np.nan); best=(0,0,0)
    for t in tilts:
        Q=S if t==0 else np.stack([np.roll(r,int(round(t*(i-len(S)/2)))) for i,r in enumerate(S)])
        for i in range(0,len(S)-long_+1,max(long_//6,1)):
            q=Q[i:i+long_:3]; q=np.where(np.isfinite(q).mean(0)>0.8,q,0); m=np.nanmedian(q,0); j=int(np.argmax(np.abs(m)))
            if abs(m[j])>abs(best[0]): best=(float(m[j]),j,i+long_//2)
    return best
if __name__=='__main__':
    f,at=sys.argv[1],float(sys.argv[2]); F=frames(f); frame=lambda _,t:F[round(4*t)].astype(np.float32) if 0<=round(4*t)<len(F) else None; base=[x for x in (frame(f,at-0.25*(i+1)) for i in range(6)) if x is not None]; base=np.median(base,0)
    M=water(base); rows=[]
    for t in [-0.75,-0.5]+[0.25*i for i in range(1,41)]+list(range(11,25)):
        x=[y for y in (frame(f,at+t+k) for k in (-.25,0,.25)) if y is not None]          # three together: a fish moves on, an edge stands
        if len(x)<3: continue
        x=np.mean(x,0)
        D=(x-base).mean(2); D=uni(D,3,0); D=uni(D,3,1)
        up=worst(D[8:-8],M[8:-8],H//3,(0,)); lv=worst(D[:int(0.7*H)].T[8:-8:2],M[:int(0.7*H)].T[8:-8:2],W//8,(-.052,-.034,-.018,0,.018,.034,.052)); rows.append((t,up,lv,x))
    noise=[r for r in rows if r[0]<0]; print('%s\n  before the engine: upright %.1f, level %.1f'%(f.split('/')[-1],max(abs(r[1][0]) for r in noise),max(abs(r[2][0]) for r in noise)))
    for k,n in ((1,'upright'),(2,'level')):
        o=sorted((r for r in rows if r[0]>0),key=lambda r:-abs(r[k][0]))[:4]; print('  %-7s worst: '%n+'; '.join('%.1f at %.2f s, %s'%(r[k][0],r[0],'x %d of %d'%(r[k][1],W) if k==1 else 'y %d of %d'%(r[k][1],H)) for r in o))
