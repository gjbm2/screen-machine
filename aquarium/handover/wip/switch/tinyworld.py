import numpy as np
from aquarium.service import protocol as P
class Cast:
    n=3
    def __init__(self,seed): self.seed=seed
    def roster(self):
        r=np.zeros(3,P.ROST); r['slot']=np.arange(3); r['species']=1; r['scale']=1; return r
    def control_list(self): return [dict(id=1,name='tiny',mesh='/Game/x',capacity=3,wpo_cm=1)]
class World:
    def __init__(self,scene,seed,views=None,night=0.0): self.v=views; self.k=0
    def step(self): self.k+=1
    def message(self,seq,time,epoch=1):
        z=np.zeros(3); rec=P.records(np.zeros((3,3)),z,z,z,z,z,z,z,z,z,z.astype(int))
        return P.pack_state([(1,0,rec)],(0,)*8,seq=seq,time=time,epoch=epoch)
    def event(self,name): return True
    def set_night(self,x): ...
    def report(self): return {'tiny':self.k}
