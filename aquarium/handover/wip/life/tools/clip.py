"""clip.py <scene> <seed> <screen> <start s> <seconds> <out.mp4> [new|old] [crop u,v,w,h] [event@s]: the world through one real window, corals drawn as they stand."""
import sys,json,struct,math,subprocess,hashlib,numpy as np
from pathlib import Path
from PIL import Image,ImageDraw
from aquarium.service.views import windows
from aquarium.service.world import features as F
from aquarium.service.world.sim import World
from aquarium.tools import world_view as V
A='/mnt/c/Users/Greg/sm-aquarium/assets/'
COL=dict(table=(150,118,70),staghorn=(176,140,84),bushy=(170,132,88),pocillopora=(188,116,120),massive=(168,140,78),finger=(176,146,84),brain=(150,128,66),plate=(150,108,74),encrusting=(150,106,72),fire=(190,150,60),goniopora=(140,130,80),leather=(180,160,110),softtree=(190,96,110),fan=(170,80,110),sponge=(170,100,140),featherstar=(90,90,60),mushroom=(150,110,70),clam=(80,110,160))
def tris(f):
    b=open(A+f,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; js=json.loads(b[20:20+n]); bn=b[28+n:]; out=[]
    def acc(i,dt,c):
        a=js['accessors'][i]; v=js['bufferViews'][a['bufferView']]; o=v.get('byteOffset',0)+a.get('byteOffset',0); st=v.get('byteStride',np.dtype(dt).itemsize*c)
        return np.ndarray((a['count'],c),dt,bn,o,(st,np.dtype(dt).itemsize))
    for m in js['meshes']:
        for p in m['primitives']:
            v=acc(p['attributes']['POSITION'],'<f4',3); i=acc(p['indices'],{5125:'<u4',5123:'<u2'}[js['accessors'][p['indices']]['componentType']],1)[:,0].reshape(-1,3); out.append(v[i])
    return np.concatenate(out)
def paint(scene,eye,back,deep):
    r=json.load(open(Path(scene)/'reef.json')); size=eye.size; z=deep.copy(); img=back.copy(); rng=np.random.default_rng(0); cache={}
    px=size[0]/np.linalg.norm(eye.x)
    for o in r['objects']:
        if o['role']!='coral': continue
        at=np.array(o['at']); q,d=eye.project(at[None]); d=d[0]; R=o['radius']
        ppm=px*eye.d/max(eye.d+d,.1)
        if d<-.2 or d>14 or not(-R*ppm-40<q[0][0]<size[0]+R*ppm+40): continue
        if o['asset'] not in cache:
            t=tris(o['asset']); n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); ar=np.linalg.norm(n,axis=1); cache[o['asset']]=(t,n/np.maximum(ar,1e-12)[:,None],np.cumsum(ar)/ar.sum())
        t,nn,cum=cache[o['asset']]; m=int(min(400000,max(400,14*(R*ppm)**2)))
        u=o['unreal']; ro,p,y=(math.radians(u['rotator_deg'][k]) for k in('roll','pitch','yaw')); sr,cr,sp,cp,sy,cy=math.sin(ro),math.cos(ro),math.sin(p),math.cos(p),math.sin(y),math.cos(y)
        Ru=np.array([[cp*cy,cp*sy,sp],[sr*sp*cy-cr*sy,sr*sp*sy+cr*cy,-sr*cp],[-(cr*sp*cy+sr*sy),cy*sr-cr*sp*sy,cr*cp]]).T; C=np.array([[0,0,-1],[1,0,0],[0,1,0]],float); M=C.T@Ru@C
        k=np.searchsorted(cum,rng.random(m)).clip(0,len(t)-1); a,b=rng.random((2,m)); f=a+b>1; a=np.where(f,1-a,a); b=np.where(f,1-b,b)
        P=t[k,0]+a[:,None]*(t[k,1]-t[k,0])+b[:,None]*(t[k,2]-t[k,0]); P=P@M.T*u['scale']+at; N=nn[k]@M.T
        q,d=eye.project(P); x,yv=q[:,0].astype(int),q[:,1].astype(int); ok=(x>=0)&(x<size[0])&(yv>=0)&(yv<size[1])&(d>0); x,yv,d,N,P=x[ok],yv[ok],d[ok],N[ok],P[ok]
        hh=np.clip((P-at)@np.array(o['up'])/max(o['height'],.02),0,1)
        lit=(.30+.75*np.clip(np.abs(N@np.array([.35,.88,.3])),0,1))*(.45+.55*hh); keep=np.exp(-.14*d)[:,None]
        c=np.array(COL.get(o['kind'],(150,120,80)),float)[None]*lit[:,None]*keep+V.HAZE*1.2*(1-keep)
        s=np.argsort(-d); x,yv,d,c=x[s],yv[s],d[s],c[s]; w=d<z[yv,x]+(.22 if o["radius"]>.1 else .05)
        x,yv,d,c=x[w],yv[w],d[w],c[w]; img[yv,x]=c; z[yv,x]=d
    for f in r['features']:                                 # the anemones: a low dome of short strokes
        if f['kind']!='anemone': continue
        up=np.array(f.get('normal') or (0,1,0),float); u=rng.normal(size=(9000,3)); u/=np.linalg.norm(u,axis=1)[:,None]; u*=np.sign(u@up)[:,None]
        P=np.array(f['pos'])+f['radius']*(u-0.45*(u@up)[:,None]*up)*rng.uniform(.75,1.05,(9000,1)); q,d=eye.project(P); x,yv=q[:,0].astype(int),q[:,1].astype(int)
        ok=(x>=0)&(x<size[0])&(yv>=0)&(yv<size[1])&(d>0); x,yv,d=x[ok],yv[ok],d[ok]; keep=np.exp(-.14*d)[:,None]; c=np.array([205,190,150.])*rng.uniform(.5,1,(len(x),1))*keep+V.HAZE*1.2*(1-keep)
        w=d<z[yv,x]+.1; img[yv[w],x[w]]=c[w]; z[yv[w],x[w]]=d[w]
    return img,z
def draw(eye,back,deep,s,hl=()):
    k=np.flatnonzero((s['flags']&1)==0); k=k[k<len(s['L'])]; _,dd=eye.project(s['pos'][k]); k=k[(dd>0)&(dd<20)]; _,dd=eye.project(s['pos'][k]); k=k[np.argsort(-dd)]
    prof,plan=V.outlines(s,k); (a,da),(b,_)=eye.project(prof),eye.project(plan); mid=da.mean(1); out=back.copy(); W,H=eye.size; sun=np.array([.45,.85,.25])
    for m,i in enumerate(k):
        al=np.concatenate([a[m],b[m]]); x0,y0=np.floor(al.min(0)).astype(int)-1; x1,y1=np.ceil(al.max(0)).astype(int)+2
        x0,y0,x1,y1=max(x0,0),max(y0,0),min(x1,W),min(y1,H)
        if x1-x0<1 or y1-y0<1 or deep[y0:y1,x0:x1].max()<mid[m]: continue
        sc=2; im=Image.new('RGBA',((x1-x0)*sc,(y1-y0)*sc),(0,0,0,0)); pen=ImageDraw.Draw(im); c=np.array(V.COLOUR[int(s['sp'][i])],float)
        fl=s['axes'][i][1]*(1 if s['axes'][i][1][2]>0 else -1); li=.5+.65*max(0.,float(fl@sun)); kp=math.exp(-.14*mid[m]); fill=lambda q:tuple(int(v) for v in np.clip(c*q*kp+V.HAZE*(1-kp),0,255))+(255,)
        T=lambda q:[((x-x0)*sc,(y-y0)*sc) for x,y in q]; pen.polygon(T(a[m]),fill=fill(li)); pen.polygon(T(b[m]),fill=fill(li*.7))
        n=len(V.S); ey=a[m][1]*.65+a[m][2*n-2]*.35; r=.018*np.linalg.norm(a[m][0]-a[m][n-1])
        if r>.7: pen.ellipse([(ey[0]-r-x0)*sc,(ey[1]-r-y0)*sc,(ey[0]+r-x0)*sc,(ey[1]+r-y0)*sc],fill=(10,10,14,255))
        p=np.asarray(im.resize((x1-x0,y1-y0),Image.BOX),float); al=p[...,3:]/255; al=al*(deep[y0:y1,x0:x1]>mid[m])[...,None]
        rgb=p[...,:3]/np.maximum(p[...,3:]/255,1e-3); rgb=np.clip(rgb,0,255); out[y0:y1,x0:x1]=out[y0:y1,x0:x1]*(1-al)+rgb*al
    return out.clip(0,255).astype(np.uint8)
def view(screen,crop=None):
    v={k:np.array(x,float) for k,x in windows()[screen].items()}
    if crop:
        cx,cy,cw,ch=crop; ll,X,Y=v['ll'],v['lr']-v['ll'],v['ul']-v['ll']; o=ll+cx*X+(1-cy-ch)*Y; v.update(ll=o,lr=o+cw*X,ul=o+ch*Y)
    return v
if __name__=='__main__':
    scene,seed,screen,start,secs,out=sys.argv[1],int(sys.argv[2]),sys.argv[3],float(sys.argv[4]),float(sys.argv[5]),sys.argv[6]; rest=sys.argv[7:]
    if 'old' in rest: F.Colonies.load=classmethod(lambda cls,d: cls([]))
    crop=next((tuple(map(float,q.split(','))) for q in rest if q.count(',')==3),None); ev=[(q.split('@')[0],float(q.split('@')[1])) for q in rest if '@' in q]
    w=windows(); W=World(scene,seed,[w['devtest-l'],w['devtest-r']]); size=(1280,720) if not crop else (1280,int(720*crop[3]/crop[2]/2)*2)
    eye=V.Eye(view(screen,crop),size); key=hashlib.md5(f'{scene}{screen}{crop}{size}a'.encode()).hexdigest()[:8]; cf=Path(f'/tmp/claude-1000/s/275215689325/scratchpad/life2/back_{key}.npz')
    if cf.exists(): back,deep=(np.load(cf)[k] for k in('b','d'))
    else:
        b,d=V.backdrop(eye,W.terrain); back,deep=paint(scene,eye,b.astype(float),d.astype(float)); np.savez(cf,b=back,d=deep)
    for n in range(int(start*60)):
        if ev and n>=int(ev[0][1]*60) and n%60==0 and W.event(ev[0][0]): print(ev.pop(0),W.t)
        W.step()
    pipe=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{size[0]}x{size[1]}','-r','30','-i','-','-c:v','libx264','-threads','2','-crf','19','-pix_fmt','yuv420p',out],stdin=subprocess.PIPE)
    for n in range(int(secs*60)):
        W.step(); m=W.message(n,W.t)
        if n%2==0: pipe.stdin.write(draw(eye,back,deep,V.unpack(m,W.cast.length)).tobytes())
    pipe.stdin.close(); pipe.wait(); print(out)
