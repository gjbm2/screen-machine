"""Quick look: the wash alone on the water's colour, with the approved clip's boat (s4: t 20 is the engine's start)."""
import numpy as np,sys,glob,time
from PIL import Image,ImageDraw
import wash as W
src='../../boat2/w/s4/'; f=lambda t:np.load(src+'%04d.npz'%round((t-8)*30))['b']
b0=f(20); A=np.array((np.cos(b0[2]),np.sin(b0[2]))); ts=time.time()
def view(o,al):
    c=o[...,:1]; bg=np.array((38,128,184.)); x=np.zeros((192,2048,3))+bg
    a=(np.arange(2048)+.5)*W.PIXEL+W.FROM[0]-al; z=W.FROM[1]-(np.arange(192)+.5)*W.PIXEL; import hull
    h=hull.bottoms(a[None,:]*0+a[None,:],np.zeros((1,2048)))[0]; x[(z[:,None]<0)&(-z[:,None]<h[None])]=(24,100,140); x[z>0]=(60,150,185)
    lit=(o[...,1:2]*np.array((.50,.80,.90))+o[...,2:]*np.array((.14,.42,.62)))/np.maximum(c,1e-4); col=255*np.clip(lit,0,1)**0.8
    im=x*(1-c)+c*col; im=np.r_[im[:0],im]*np.array((.35,.5,.55))+np.array((39,147,196.))*np.array((.65,.5,.45)); i0=int(max((al-6.5-W.FROM[0])/W.PIXEL,0)); return im[:192,i0:i0+554]
times=[float(x) for x in sys.argv[2].split(',')] if sys.argv[1]!='movie' else []
VAR=dict(G=(.65,.12,.0011,1.0,1.1,.86),H=(.9,.14,.0011,1.3,1.3,.80)); dt=1/30
def movie(name,fps=30,til=32.0):
    """The wash alone, frame by frame: ../name/%04d.png"""
    import os
    os.makedirs('../'+name,exist_ok=True); w=W.Wash(); t=20.0; turn=0; n=0
    while t<til:
        b=f(min(t+dt,35.9)); al=(b[:2]-b0[:2])@A; turn+=2*np.pi*b[8]*dt
        if b[1]<17: w.emit(al,b[8],turn,b[3],b[4]-2.7*b[5],t-20+dt,dt)
        w.step(dt); t+=dt; Image.fromarray(np.uint8(np.clip(view(w.picture(),al),0,255))).resize((1108,384),3).save('../%s/%04d.png'%(name,n)); n+=1
if __name__=='__main__' and sys.argv[1]=='movie': movie(sys.argv[2])
elif __name__=='__main__':
    for name,look in VAR.items():
        w=W.Wash(look=look); out=[]; t=20.0; turn=0
        while t<max(times)+1e-6:
            b=f(min(t+dt,35.9)); al=(b[:2]-b0[:2])@A; on=t-20+dt; turn+=2*np.pi*b[8]*dt
            if b[1]<17: w.emit(al,b[8],turn,b[3],b[4]-2.7*b[5],on,dt)
            w.step(dt); t+=dt
            if any(abs(t-q)<dt/2 for q in times): out.append((t,view(w.picture(),al)))
        C=2; S=Image.new('RGB',(1000*C,346*((len(out)+C-1)//C)))
        for i,(t,im) in enumerate(out):
            q=Image.fromarray(np.uint8(np.clip(im,0,255))).resize((998,344),3); ImageDraw.Draw(q).text((4,325),name+' %.1f s'%(t-20),fill=(255,255,0)); S.paste(q,((i%C)*1000,(i//C)*346))
        S.save('../v_%s.png'%name); print(name,(w.P[:,3]>0).sum(),'%.0fs'%(time.time()-ts),flush=True)
