import sys, time, os, pickle, numpy as np
from PIL import Image
from aquarium.tools import bigtank_film as F, bigtank_turtle as U, bigtank_behave as B, bigtank_tank as TK
D='/tmp/claude-1000/s/509632751876/scratchpad/turtle/'
out,px,which=sys.argv[1],int(sys.argv[2]),sys.argv[3].split(',')
t0=time.time(); sk=U.Skin(px=px); print('skin',round(time.time()-t0,1),sk.mesh['points'].shape,flush=True)
s=(np.clip(sk.maps[:4],0,1)**(1/2.2)*255).astype(np.uint8)
if px>1100: s=s[:,::2,::2]
Image.fromarray(np.concatenate([np.concatenate(s[:2],1),np.concatenate(s[2:],1)],0)).save(D+'maps.jpg',quality=88)
_,floor=TK.panes(); pane={"eye":np.array([0,0,2.5]),"mid":np.zeros(3),"width":1.65}
V=dict(above=((np.radians(80),np.radians(-20),np.radians(-52)),dict(phase=.12),-1.6),
   front=((np.pi+.45,.05,.0),dict(phase=.10,look=(-.1,.0)),-1.3),
   side=((np.radians(95),.02,.0),dict(phase=.66,left=0,right=0),-1.0),
   below=((np.pi+.1,np.radians(72),.0),dict(phase=.3),-1.6),
   head=((np.radians(125),.02,.0),dict(phase=.66,left=0,right=0),-.62))
V['head2']=((np.radians(160),np.radians(8),.0),dict(phase=.75,look=(.15,.1)),-.75); V['top']=((np.radians(-100),np.radians(-12),np.radians(-62)),dict(phase=.66,left=0,right=0),-1.5)
ims=[]
for n in which:
    att,kw,z=V[n]; A=B.turn(*att); P=U.stroke(sk.mesh['points'],**kw)@A.T+[-.35 if n=='head' else 0,0,z]
    ims.append(F.picture([(sk,P,A)],pane,1.,floor,(960,540)))
if len(ims)%2: ims.append(ims[-1]*0)
Image.fromarray(np.concatenate([np.concatenate(ims[i:i+2],1) for i in range(0,len(ims),2)],0)).save(D+out)
print(round(time.time()-t0,1))
