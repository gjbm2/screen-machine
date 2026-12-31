import time, tempfile
from pathlib import Path
t0=time.time()
from aquarium.tools import bigtank_turtle_check as C, bigtank_turtle as T, bigtank_export_turtle as X, bigtank_export as E
print('import %.1f'%(time.time()-t0)); t0=time.time()
s=T.shape(.35); print('shape %.1f'%(time.time()-t0), len(s['points'])); t0=time.time()
k=X.kinds(s); F=X.outward(s); print('kinds/outward %.1f'%(time.time()-t0)); t0=time.time()
at=X.rest(s['points']); print('stroke %.2f'%(time.time()-t0)); t0=time.time()
n=E.smooth(at,F); print('smooth %.2f'%(time.time()-t0)); t0=time.time()
with tempfile.TemporaryDirectory() as d:
    try:
        C.library(Path(d)); print('g++ %.1f'%(time.time()-t0))
    except Exception as e: print('g++ failed', e)
t0=time.time()
p=C.run_of_poses(seconds=20); print('20 s of behaviour %.1f'%(time.time()-t0), len(p), sorted({d for d,_,_ in p}))
