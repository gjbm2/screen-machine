"""wall.py's rule on a frame of a tape: python wall_ours.py TAPE frame OUT eye..."""
import sys,numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter,distance_transform_edt as D
from aquarium.tools import open_ocean_film as F
import trial
def rule(a,inside,ok,shrink):
    H,W=a.shape[:2]; y,x=np.mgrid[0:H,0:W]; u,v=x/W*2-1,y/H*2-1
    B=np.stack([u**i*v**j for i in range(4) for j in range(4-i)],-1)
    din,dout=D(inside),D(~inside); o=(dout>6)&(dout<140)&ok; core=(din>shrink)&ok
    fit=[np.linalg.lstsq(B[o],a[...,k][o],rcond=None)[0] for k in range(3)]; bg=np.stack([B@f for f in fit],-1)
    d=np.abs(a-bg); s=np.maximum(np.percentile(d[o],80,axis=0),6); w=(d<2*s).all(-1)&core
    b=a.copy(); b[w]=[255,60,60]; b[~core]*=.5
    return w.sum()/core.sum(),s,np.concatenate([a,b],1)
if __name__=="__main__":
    with np.load(sys.argv[1]) as f: tp={k:f[k] for k in f.files}
    eye=tuple(map(float,sys.argv[4:7])); size=(960,540)
    for n in map(int,sys.argv[2].split(",")):
        pic=next(F.frames(tp,("south-screen",),size,[n],1,eye,"open-ocean")).astype(float)
        q=F.Pane("south-screen",size,eye); xy,z=q(tp["p"][n].astype(float)); g=np.zeros((540,960)); on=(z>.5)&(xy>=0).all(1)&(xy[:,0]<960)&(xy[:,1]<540)
        np.add.at(g,(xy[on,1].astype(int),xy[on,0].astype(int)),1); g=gaussian_filter(g,8); inside=g>.12*np.percentile(g[g>.001],90)
        ok=np.ones((540,960),bool)
        r,s,b=rule(pic,inside,ok,45)
        e=q.f[0]
        print("frame",n,"by the rule %.3f"%r,"scatter",s.round(0),"sight lines that meet no fish %.3f"%trial.through(tp["p"][n],tp["h"][n],tp["L"],e))
        Image.fromarray(b.clip(0,255).astype(np.uint8)).save(sys.argv[3]%n)
    # the picture itself, by the same function
    from PIL import ImageDraw
    im=Image.open("/mnt/c/Users/Greg/sm-aquarium/assets/open-ocean/references/owner-bait-ball.png").convert("RGB"); a=np.asarray(im,float)
    m=Image.new("L",im.size); P=[(8,90),(60,45),(150,28),(260,40),(330,30),(430,25),(500,60),(560,120),(598,220),(585,310),(530,370),(440,400),(340,385),(230,375),(110,345),(30,300),(5,200)]
    ImageDraw.Draw(m).polygon(P,fill=1); ok=np.ones(a.shape[:2],bool)
    for x0,y0,x1,y1 in((185,235,275,360),(480,75,632,130),(0,355,240,419)): ok[y0:y1,x0:x1]=False
    r,s,b=rule(a,np.asarray(m)>0,ok,45*14/18); print("the owner's picture %.3f"%r,"scatter",s.round(0))
