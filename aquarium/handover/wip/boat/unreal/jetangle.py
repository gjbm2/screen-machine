"""The angle of the white jet over its first 2 m in the engine's own clip, each 0.1 s: python jetangle.py CLIP.mp4 START SECONDS [pixels a metre]. Boat heading left."""
import subprocess,sys
import numpy as np
from scipy.ndimage import label
c,t0,n=sys.argv[1],float(sys.argv[2]),float(sys.argv[3]); M=float(sys.argv[4]) if len(sys.argv)>4 else 210; W,H=1280,300; M/=2
raw=subprocess.run(['ffmpeg','-v','error','-ss',str(t0),'-t',str(n),'-i',c,'-vf','fps=10,scale=1280:720:flags=area,crop=1280:300:0:0','-threads','2','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True).stdout
F=np.frombuffer(raw,np.uint8).reshape(-1,H,W,3).astype(float); out=[]; last=None
for k,f in enumerate(F):
    white=(f[...,0]>105)&(f[...,1]>175); L,m=label(white)
    if not m: continue
    s=np.bincount(L.ravel()); s[0]=0
    # the jet: the big white body whose left end is nearest to where it was; the surface's glints lie along the top
    best=None
    for i in np.argsort(-s)[:6]:
        if s[i]<250: break
        y,x=np.nonzero(L==i); x0=np.percentile(x,0.5); near=x<x0+0.15*M; y0=y[near].mean()
        if y0<25: continue
        d=0 if last is None else abs(x0-last[0])+abs(y0-last[1])
        if best is None or d<best[0]: best=(d,x0,y0,x,y)
    if best is None: continue
    _,x0,y0,x,y=best; last=(x0,y0); q=(x>x0+0.1*M)&(x<x0+2*M); far=min(x.max()-x0,2*M)/M
    if far<0.6: continue
    cols=np.arange(int(x0+0.1*M),int(x0+far*M)); mid=np.array([y[x==a].mean() if (x==a).any() else np.nan for a in cols]); ok=np.isfinite(mid); out.append((k/10,np.degrees(np.arctan(-np.polyfit(cols[ok],mid[ok],1)[0])),far))
o=np.array(out); print('%s: %d moments; up from level: mean %.0f, sd %.1f, %.0f to %.0f degrees; within 10 of the mean: %.0f%%'%(c.split('/')[-1],len(o),o[:,1].mean(),o[:,1].std(),o[:,1].min(),o[:,1].max(),100*(abs(o[:,1]-o[:,1].mean())<10).mean())); print(' '.join('%.0f'%a for a in o[:,1]))
for name,w in (('only moments with the whole 2 m in the picture',o[:,2]>1.95),('only moments cut by the edge',o[:,2]<=1.95)):
    a=o[w,1]
    if len(a): print('  %s: %d; mean %.0f, sd %.1f, %.0f to %.0f; within 10 of the mean %.0f%%'%(name,len(a),a.mean(),a.std(),a.min(),a.max(),100*(abs(a-a.mean())<10).mean()))
