import numpy as np
from aquarium.tools import bigtank_shark as F, bigtank_shark_swim as SS
print(F.__file__)
def area(t,l):
    p=np.concatenate([np.array(t),np.array(l)[::-1]]); return .5*abs(np.dot(p[:,0],np.roll(p[:,1],1))-np.dot(p[:,1],np.roll(p[:,0],1)))
for k in F.KINDS:
    d,w,t,sp=SS.outline(k); K=F.KINDS[k]; T=np.array(K.tail_top); L=np.array(F._lie(k)[1] if hasattr(F,'_lie') else K.tail_low)
    print(k,'tail area %.4f'%area(T,L),'span %.3f'%(T[:,1].max()-L[:,1].min()),'aspect %.2f'%((T[:,1].max()-L[:,1].min())**2/area(T,L)),'tip up %.3f lobe %.3f'%(T[-1,1],L[:,1].min()))
    print('  wake span at the tip %.3f | silhouette area %.4f | body volume ~%.5f'%(sp[-1],np.trapezoid(d,SS.STATIONS),np.trapezoid(np.pi/4*w*t,SS.STATIONS)))
    print('  depth',d.round(3)); print('  fins',{n:v for n,v in K.fins.items()}); print('  plates',[(round(a,3),round(b,3),c,round(e,5),round(g,2)) for a,b,c,e,g in SS.paired(k)])
