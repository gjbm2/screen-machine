"""How fast a wash changes, seen from beside it: the correlation of its brightness (coarse detail only, slow drift taken out) with itself t seconds later, in a window fixed to the boat."""
import numpy as np,subprocess,sys,glob
from PIL import Image
from scipy.ndimage import gaussian_filter as g
def real(p,box,fps=30):
    r=subprocess.run(['ffmpeg','-v','error','-i',p,'-vf','fps=%d,scale=640:360'%fps,'-f','rawvideo','-pix_fmt','gray','-'],capture_output=True).stdout
    v=np.frombuffer(r,np.uint8).reshape(-1,360,640).astype(np.float32); x0,y0,x1,y1=box; return v[:,y0:y1,x0:x1]
def mine(d,a,b,box):
    x0,y0,x1,y1=box; return np.stack([np.asarray(Image.open(d+'/%04d.png'%i).convert('L'),np.float32)[y0:y1,x0:x1] for i in range(a,b)])
def rate(v,s1,s2,lags):
    q=np.stack([g(f,s1)-g(f,s2) for f in v]); q-=q.mean(0); o=[]
    for k in lags:
        a,b=q[:len(q)-k],q[k:]; o.append((a*b).sum()/np.sqrt((a*a).sum()*(b*b).sum()))
    return np.array(o),q.std()/max(v.mean(),1)
L=[1,3,6,9,15,24]
print('lag s      ',[round(k/30,2) for k in L])
r=real('refs/ref/sb/001.mp4',(400,130,640,300)); o,c=rate(r,3,20,L); print('real inboard',o.round(2),'contrast %.3f'%c)
if len(sys.argv)>1:
    # mine: 1108 px = 554*1.4 cm = 7.76 m, so 143 px a metre; the window 0.3 to 2 m behind the blades
    n=len(glob.glob(sys.argv[1]+'/*.png'))
    for a,b in ((60,150),(150,240)):
        m=mine(sys.argv[1],a,min(b,n),(270,14,520,150)); o,c=rate(m,1.0,6.4,L); print('mine %.0f-%.0f s '%(a/30,b/30),o.round(2),'contrast %.3f'%c)
