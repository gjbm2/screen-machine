"""crumbs.py A.png[,x,y] ...: how much of a picture is single stray pixels: the mean of |pixel - median of its 3x3| over the school's tiles (those with the most detail),
beside the tiles' own contrast. Side by side at three times their size too (OUT=file)."""
import sys, os, numpy as np
from PIL import Image
def crumbs(im):
    y=np.asarray(im.convert("RGB"),np.float32)@np.array([.2126,.7152,.0722],np.float32)
    p=np.stack([np.roll(np.roll(y,a,0),b,1) for a in(-1,0,1) for b in(-1,0,1)]); r=np.abs(y-np.median(p,0))[2:-2,2:-2]; y=y[2:-2,2:-2]
    t=64; h,w=y.shape[0]//t,y.shape[1]//t; T=lambda a:a[:h*t,:w*t].reshape(h,t,w,t).swapaxes(1,2).reshape(-1,t*t)
    s=T(y).std(1); k=s>12
    return 100*(T(r)[k].mean(1)/s[k]).mean(), 100*(T(r)[k]>16).mean(), int(k.sum())
if __name__=="__main__":
    out=[]
    for a in sys.argv[1:]:
        f,*xy=a.split(","); im=Image.open(f).convert("RGB"); print("%-60s crumbs %.2f %% of contrast, %.2f %% of pixels, %d tiles"%((f[-60:],)+crumbs(im)))
        if xy: x,y=map(int,xy); out.append(im.crop((x,y,x+420,y+300)).resize((1260,900),0))
    if out:
        S=Image.new("RGB",(1260*2,900*((len(out)+1)//2)))
        for i,o in enumerate(out): S.paste(o,(1260*(i%2),900*(i//2)))
        S.save(os.environ.get("OUT",os.path.dirname(os.path.abspath(__file__))+"/crumbs.png"))
