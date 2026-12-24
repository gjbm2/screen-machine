import numpy as np
from aquarium.tools import bigtank_shark as S, bigtank_shark_skin as K
for k in ('sandtiger','blacktip'):
    f=S.Form(k)
    for s in [.02,.05,.1,.2,.3,.4,.5,.6,.66,.70,.74,.76,.78,.8,.82,.85,.88,.92,.96]:
        m,h,e=float(f.mid(s)),float(f.high(s)),float(np.interp(s,*K.EDGE[k])); print(k,s,'mid %.4f high %.4f edge %.4f rel %.2f'%(m,h,e,(e-m)/h))
