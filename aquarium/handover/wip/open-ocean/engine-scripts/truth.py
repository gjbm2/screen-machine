"""truth.py TRUE NAME ...: how far each trial's pictures are from the ones drawn at 200 %, in the school's tiles, and whether two trials are the very same."""
import sys,glob,numpy as np; from PIL import Image
R="/mnt/c/Users/Greg/sm-aquarium/renders/unreal/"; Y=np.array([.2126,.7152,.0722],np.float32)
g=lambda n,i: np.asarray(Image.open(sorted(glob.glob(R+n+"/0*.png"))[i]).convert("RGB"),np.float32)
T={i:g(sys.argv[1],i) for i in (8,16,24)}; first={}
def tiles(a,t=64): h,w=a.shape[0]//t,a.shape[1]//t; return a[:h*t,:w*t].reshape(h,t,w,t).swapaxes(1,2).reshape(-1,t*t)
for n in sys.argv[2:]:
    e=[];b=[];same=True
    for i,t in T.items():
        a=g(n,i); y,ty=a@Y,t@Y; k=tiles(ty).std(1)>12; e.append(np.sqrt((tiles(y-ty)[k]**2).mean())/tiles(ty)[k].std(1).mean()); 
        dx=lambda q: np.abs(np.diff(q,axis=1))[:-1].copy(); b.append(tiles(dx(y))[ :1].mean()*0+np.abs(np.diff(y,axis=1)).mean()/np.abs(np.diff(ty,axis=1)).mean())
        if i in first: same&=bool((first[i]==a).all())
        else: first[i]=a
    print("%-14s off the truth by %.1f %% of the contrast; sharpness %.2f of it; same picture as %s: %s"%(n,100*np.mean(e),np.mean(b),sys.argv[2],same))
print("flicker: how far the change from one picture to the next is from the truth's own change")
for n in sys.argv[2:]:
    v=[]
    for i in (8,16,24):
        d=(g(n,i+1)-g(n,i))@Y-(g(sys.argv[1],i+1)-g(sys.argv[1],i))@Y; t=g(sys.argv[1],i)@Y; s=tiles(t).std(1); q=np.sqrt((tiles(d)**2).mean(1)); v.append((q[s>12].mean(),q[s<=12].mean()))
    v=np.mean(v,0); print("%-14s in the school %.1f, in the water and surface %.2f (of 255)"%(n,v[0],v[1]))
