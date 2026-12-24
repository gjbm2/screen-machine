"""The trail later on, fixed view: old (R), before (S), now. look2.py NAME"""
import sys,numpy as np,hull
from PIL import Image,ImageDraw
import angle as A,wash as N,wash_S as S_,wash_R as O
T=(5,7,9,11,13); cols=[]
f12=lambda up:8*up(0,.6)+4*up(.6,1.6); slow=A.RPS; px=N.PIXEL/2; n0=600
import sea
for name,mod,rps,h in (('old',O,slow,4),('S',S_,f12,6),('now',N,f12,6)):
    A.RPS=rps; R=A.ride(40.,13.1,4); w=mod.Wash(); turn=0; out=[]
    for r in R[R[:,0]>0]:
        turn+=2*np.pi*r[3]*A.DT; z=r[h]-2.68*r[h+1]
        if mod is not O: w.H=r[9:]
        if r[1]<11: w.emit(r[1],r[3],turn,r[2],z,r[0],A.DT,*(() if mod is O else (r[7],)))
        w.step(A.DT)
        if any(abs(r[0]-t)<A.DT/2 for t in T):
            o=w.picture(); c=o[...,:1]; x=np.zeros((384,4096,3))+np.array((38,128,184.)); lit=(o[...,1:2]*np.array((.50,.80,.90))+o[...,2:]*np.array((.14,.42,.62)))/np.maximum(c,1e-4)
            im=(x*(1-c)+c*255*np.clip(lit,0,1)**0.8)*np.array((.35,.5,.55))+np.array((39,147,196.))*np.array((.65,.5,.45)); i=int((-5.5-mod.FROM[0])/px); q=Image.fromarray(np.uint8(np.clip(im[:,i:i+1300],0,255))).resize((650,192),1); ImageDraw.Draw(q).text((4,178),'%s %.0f s'%(name,r[0]),fill=(255,255,0)); out.append(q)
    J=0; cols.append(out)
P=Image.new('RGB',(3*652,len(T)*194)); [P.paste(q,(i*652,j*194)) for i,c in enumerate(cols) for j,q in enumerate(c)]; P.save('../mv/%s.png'%sys.argv[1])
