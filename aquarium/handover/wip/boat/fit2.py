import sys;sys.path.insert(0,'.')
import numpy as np, draw as D
from sea import *; from PIL import Image
z=np.load('../reefold/reef_sdf.npz'); D.RD,D.RO,D.RC=z['dist'].astype(np.float32),z['origin'].astype(float),float(z['cell'])
class B: pass
b=B();b.x,b.y,b.yaw,b.h,b.p,b.r,b.prop=40,7,1.36,0,0,0,0;b.mx,b.my=40,7
sea=Sea(wind=5.2);wk=Wake();ws=D.Wash(np.random.default_rng(0)); W,H=640,360; rows=[]
for win,f,xs in (('r','../ref/e_r.png',(0.05,0.60)),('l','../ref/e_l.png',(0.42,0.60))):
    out=[]
    for far in (0.,1.):
        im=0;sh=0
        for t in (3.,9.,15.):
            D.FAR_GAIN=far; a,s=D.draw(sea,wk,b,sea.maps(t),t,W,1,False,ws,win,raw=True); im=im+a/3;sh=sh+s/3
        out.append((im,sh))
    img=out[0][0];S0=out[0][1];FA=out[1][0]-img; K=D._RC[win][...,3]
    w=D.WINS[win]; eye,ll,lr,ul=[D.cv(w[k]) for k in ('eye','ll','lr','ul')]; V=D.veils(W,H,eye,ll,lr,ul,D.SUN); T=np.exp(-D.SIG*np.minimum(K,60)[...,None]); BLK=V*(1-T)
    o=np.asarray(Image.open(f).convert('RGB').resize((W,H),Image.BOX)).astype(float)
    a,c=int(xs[0]*W),int(xs[1]*W)
    for y in range(0,int(H*0.2),12): rows.append((np.median(img[y:y+12,a:c],(0,1)),S0[y:y+12,a:c].mean((0,1)),np.median(FA[y:y+12,a:c],(0,1)),o[y:y+12,a:c].mean((0,1)),1.0,win+' ceil %.2f'%(y/H)))
    if win=='r':
        for y in (100,110,120,130,140,150):
            q=(slice(y-2,y+2),slice(232,235)); rows.append((BLK[q].mean((0,1)),S0[y-2:y+2,190:260].mean((0,1)),np.zeros(3),o[q].mean((0,1))-3,1.5,'pillar %d'%y))
            q=(slice(y-2,y+2),slice(188,200)); rows.append((img[q].mean((0,1)),S0[y-2:y+2,160:230].mean((0,1)),FA[q].mean((0,1)),o[q].mean((0,1)),1.0,'water %d'%y))

    if win=='r':
        from scipy.ndimage import maximum_filter,minimum_filter
        flat=(maximum_filter(K,7)-minimum_filter(K,7))<0.3; yy=np.arange(H)[:,None]
        for d0 in (2.5,3.,3.5,4.,4.5,5.,5.5):
            k=(K>=d0)&(K<d0+.5)&flat&(yy<H*0.62)
            if k.sum()<100: continue
            gg=o[k].sum(1);qq=np.argsort(gg)[len(gg)//100:len(gg)//30+3]; rows.append((BLK[k][qq].mean(0),S0[k].mean(0),np.zeros(3),o[k][qq].mean(0)-4,0.6,'rock %.1f m'%d0))
V,S0,S1,O=[np.array([r[i] for r in rows]) for i in range(4)]; wt=np.array([r[4] for r in rows])[:,None]
def run(bs,label):
    best=(1e9,)
    for g in np.geomspace(1.5,8,60):
        D.LUT['gain']=g
        for s in np.r_[0,np.geomspace(0.05,20,50)]:
            for bb in bs:
                e=(np.abs(D.tone(V+s*S0+bb*S1).astype(float)-O)*wt*(1,1,1)).mean()
                if e<best[0]: best=(e,g,s,bb)
    print(label,best); return best
np.savez('../fit2.npz',V=V,S0=S0,S1=S1,O=O,wt=wt,n=np.array([r[5] for r in rows]))
from scipy.optimize import minimize
D.LUT['gain']=1.0
def pred(p): return D.tone((V+p[3]*S0+p[4]*S1)*np.exp(np.array(p[:3])))
M=lambda x:np.asarray(x)
def soft(x):
    M_=np.array([[0.59719,0.35458,0.04823],[0.07600,0.90834,0.01566],[0.02840,0.13383,0.83777]]);N=np.array([[1.60475,-0.53108,-0.07367],[-0.10208,1.10813,-0.00605],[-0.00327,-0.07276,1.07602]])
    x=x@M_.T; x=(x*(x+0.0245786)-0.000090537)/(x*(0.983729*x+0.4329510)+0.238081); x=x@N.T
    return 255*np.where(x<0.0031308,12.92*x,1.055*np.power(np.clip(x,1e-6,1),1/2.4)-0.055)
def cost(p): return (np.abs(np.maximum(soft((V+max(p[3],0)*S0+max(p[4],0)*S1)*np.exp(p[:3])),0)-np.maximum(O,0))*wt).mean()
best=min((minimize(cost,x0,method='Nelder-Mead',options=dict(maxiter=6000,maxfev=6000,xatol=1e-4,fatol=1e-4)) for x0 in ([.9,.9,.9,.7,1.],[.7,1.1,.8,.5,1.5],[1.,1.2,.9,.3,.5])),key=lambda r:r.fun)
p=best.x; print('cost',best.fun,'gain',np.exp(p[:3]),'sun',p[3],'far',p[4]); q=soft((V+p[3]*S0+p[4]*S1)*np.exp(p[:3])).astype(int)
for r,a in zip(rows,q): print(r[5],r[3].astype(int),a)
