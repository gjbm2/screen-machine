"""The wash alone as the right window sees it, each 0.25 s from the screw's start, on the engine's sea: look.py NAME [amount] [old]"""
import sys,numpy as np,hull
from PIL import Image,ImageDraw
import angle as A,wash as W
f12=lambda up:8*up(0,.6)+4*up(.6,1.6); A.RPS=f12; R=A.ride(40.,6.6); w=W.Wash(); w.Q=w.Q.copy(); w.Q[2]*=float(sys.argv[2]) if len(sys.argv)>2 else 1
turn=0; out=[]; px=W.PIXEL/2; T=[.25*i for i in range(1,25)]
for r in R[R[:,0]>0]:
    turn+=2*np.pi*r[3]*A.DT; w.H=r[9:]; z=r[6]-2.68*r[7]; w.emit(r[1],r[3],turn,r[2],z,r[0],A.DT,r[7]); w.step(A.DT)
    if any(abs(r[0]-t)<A.DT/2 for t in T):
        o=w.picture(); c=o[...,:1]; x=np.zeros((384,4096,3))+np.array((38,128,184.)); a=(np.arange(4096)+.5)*px+W.FROM[0]; zz=W.FROM[1]-(np.arange(384)+.5)*px
        s=a-r[1]; H=np.interp(a,A.AL,r[9:]); d=hull.bottoms(s[None],np.zeros((1,4096)))[0]; Z=zz[:,None]-(r[6]+r[7]*s)[None]; x[(Z<0.3)&(-Z<d[None])]=(24,100,140); x[(abs(s+2.95)<.17)[None]&(Z<0)&(Z>-.6)]=(24,100,140); x[zz[:,None]>H[None]]=(70,160,195)
        lit=(o[...,1:2]*np.array((.50,.80,.90))+o[...,2:]*np.array((.14,.42,.62)))/np.maximum(c,1e-4); im=(x*(1-c)+c*255*np.clip(lit,0,1)**0.8)*np.array((.35,.5,.55))+np.array((39,147,196.))*np.array((.65,.5,.45))
        i=int((r[1]-5.2-W.FROM[0])/px); im=np.pad(im,((0,0),(800,800),(0,0)),mode='edge')[:,800+i:800+i+640]; q=Image.fromarray(np.uint8(np.clip(im,0,255))); ImageDraw.Draw(q).text((4,370),'%.2f s'%r[0],fill=(255,255,0)); out.append(q)
S=Image.new('RGB',(4*642,6*386)); [S.paste(q,((i%4)*642,(i//4)*386)) for i,q in enumerate(out)]; S.resize((1926,1737),1).save('../mv/%s.png'%sys.argv[1])
