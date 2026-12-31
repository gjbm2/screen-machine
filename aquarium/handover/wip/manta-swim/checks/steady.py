import numpy as np
from aquarium.tools import bigtank_manta_swim as MS, bigtank_manta as M
sp=[(3.0,.78,.9),(2.4,.70,1.1)]
for span,base,pace in sp:
    p,wg,sw,mo=MS.alone(metres=span/(2*M.HALF),cruise=base); mo.S["pace"]=pace
    who=np.array([0]); dt=1/60; o=[]
    for i in range(90*60):
        mo.sense(sw,who,dt); mo.act(dt); push=np.zeros((len(p.owner),3)); wg.loads(sw,who,dt,push); sw.step(dt,push=push)
        s=mo.S[0]; o.append((s["uq"],s["push"],s["trim"],s["pitch"],s["hz"],s["amp"]))
    o=np.array(o)
    for t in (2,5,10,20,40,89): print(span,t,o[(t-1)*60:(t+1)*60].mean(0).round(3))
