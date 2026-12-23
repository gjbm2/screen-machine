"""shoot.py name seed secs every  ev@t ev@t ...  [-c x,y,w,h] [-from t] [-mp4] [-pz z0,z1 -px x0,x1]: window over plan sheets."""
import sys,math,subprocess,numpy as np
from PIL import Image,ImageDraw
from rec import world
from aquarium.tools import world_view as V
from aquarium.service.world.window import DEFAULT_VIEW
import argparse
ap=argparse.ArgumentParser(); A=ap.add_argument
A('name');A('seed',type=int);A('secs',type=float);A('every',type=float);A('ev',nargs='*')
A('--crop');A('--start',type=float,default=0);A('--mp4',action='store_true');A('--px',default='-6,6');A('--pz',default='-9.5,0.2');A('--cols',type=int,default=3)
A('--charge',type=int,default=0);A('--lead',type=float,default=1.0);A('--mood');A('--noview',action='store_true');A('--w',type=int,default=800);A('--set',action='append',default=[])
a=ap.parse_args()
from aquarium.service.world import streams
for s in a.set: exec(s)
w=world(a.seed); [w.step() for _ in range(120)]
W,H=a.w,a.w*9//16
view={k:np.array(v,float) for k,v in DEFAULT_VIEW.items()}
if a.crop:
    cx,cy,cw,ch=map(float,a.crop.split(',')); ll,X,Y=view['ll'],view['lr']-view['ll'],view['ul']-view['ll']; o=ll+cx*X+(1-cy-ch)*Y; view.update(ll=o,lr=o+cw*X,ul=o+ch*Y)
eye=V.Eye(view,(W,H)); back,deep=V.backdrop(eye,w.terrain)
px=tuple(map(float,a.px.split(',')));pz=tuple(map(float,a.pz.split(',')))
PH=int(W*(pz[1]-pz[0])/(px[1]-px[0])); pb,to=V.plan_backdrop(w.terrain,(W,PH),px,pz)
def frame(note=''):
    s=V.unpack(w.message(0,w.t),w.cast.length); im=Image.new('RGB',(W,H+PH)); im.paste(V.draw(eye,back,deep,s),(0,0))
    pl=V.draw_plan(pb,to,s); pen=ImageDraw.Draw(pl); an=w.animals
    k=np.flatnonzero(an.active&(an.state==2))
    if len(k):
        _,pn=V.outlines(s,k)
        for q in to(pn): pen.polygon([tuple(v) for v in q],fill=(255,30,30),outline=(255,30,30))
    im.paste(pl,(0,H)); ImageDraw.Draw(im).text((8,6),f'{w.t-2:.1f} s {" ".join(w.report()["on"])} {note}',fill=(255,255,255)); return im
ev=sorted((float(e.split('@')[1]),e.split('@')[0]) for e in a.ev); shots=[]; pipe=None
OUT=f'{sys.path[0]}/films/{a.name}'
if a.mp4: pipe=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H+PH}','-r','30','-i','-','-c:v','libx264','-threads','1','-preset','veryfast','-crf','22','-vf','pad=ceil(iw/2)*2:ceil(ih/2)*2','-pix_fmt','yuv420p',OUT+'.mp4'],stdin=subprocess.PIPE)
seen=[0,None]; end=None
for n in range(int(a.secs*60)+100000*(a.charge>0)):
    while ev and ev[0][0]*60<=n: print(ev[0],w.event(ev[0][1])); ev.pop(0)
    w.step()
    if a.charge and end is None:
        h=next((p.hunt for p in w.passes if p.hunt),None)
        if h and h.next!=seen[1] and np.isfinite(h.next) and h.next!=getattr(h,'_x',None):
            on=h.stop.max()
            if on>w.t and on!=seen[1]: seen=[seen[0]+1,on]; print('charge',seen[0],'at %.1f'%(w.t-2), 'of',len(np.flatnonzero(h.stop>w.t)))
        if seen[0]>=a.charge: a.start=n/60; end=n+int(a.secs*60)
        elif n>240*60: print('no charge'); break
        else: continue
    if end and n>end: break
    if n>=a.start*60:
        shot=(n-int(a.start*60))%int(a.every*60)==0
        if shot or (pipe and n%2==0):
            f=frame()
            if shot: shots.append(f)
            if pipe and n%2==0: pipe.stdin.write(f.tobytes())
if pipe: pipe.stdin.close(); pipe.wait()
c=a.cols; r=math.ceil(len(shots)/c); sh=Image.new('RGB',(c*W,r*(H+PH)))
for m,f in enumerate(shots): sh.paste(f,(m%c*W,m//c*(H+PH)))
sh.thumbnail((2600,2600)); sh.save(OUT+'.png'); print(OUT,len(shots))
