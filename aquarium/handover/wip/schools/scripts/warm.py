import time; t=time.time()
from rec import world
from aquarium.service.world import shoal,shoal_core as c
w=world(1); print('up %.1f'%(time.time()-t),len(c.grid.signatures),len(c.think.signatures),len(c.move.signatures)); t=time.time()
w.programme._visit('river',count=1000); p=w.passes[0]
for n in range(1500): w.step()
print('1500 steps %.1f'%(time.time()-t),'on',len(p.live),'signatures',len(c.grid.signatures),len(c.think.signatures),len(c.move.signatures))
for f in (c.grid,c.think,c.move):
    if len(f.signatures)>1:
        for a,b in zip(*f.signatures[:2]):
            if a!=b: print(f.__name__,a,'|',b)
