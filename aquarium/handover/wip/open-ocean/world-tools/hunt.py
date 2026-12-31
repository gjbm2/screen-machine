"""hunt.py SECS SEEDS: the frozen world lived until a rush meets a drum: that stretch, 18 s at 30 a second."""
import sys,time,numpy as np,trial,os
from collections import deque
from aquarium.service.world import open_ocean as O
D=os.path.dirname(os.path.abspath(__file__)); t0=time.process_time(); best=0
def frame(w):
    s=w.school; q={k:getattr(s,k).astype(np.float32).copy() for k in ("p","h","roll","phase","bend","amp","place")}
    q["X"]=np.array([a.pos for a in w.sharks.all]); q["A"]=np.array([a.A for a in w.sharks.all]); q["beat"]=np.array([(a.phase,a.amp,a.bend) for a in w.sharks.all]); return q
seeds=[int(x) for x in sys.argv[2].split(",")]
for seed in seeds:
    w=O.World(None,seed); buf=deque(maxlen=540); T=deque(maxlen=16); due=None; end=w.t+330
    while w.t<end and time.process_time()-t0<float(sys.argv[1]):
        w.step()
        if w.tick%2==0: buf.append(frame(w))
        if w.tick%30==0: T.append(abs(trial.state(w.school)[1]))
        if due is None and any(a.rush for a in w.sharks.all) and len(buf)==540:
            m=np.mean(T); print("seed",seed,"rush at %.0f, turning %.2f"%(w.t,m),flush=True)
            if m>best+.05 and m>.3: due=w.t+8; mark=m
            else: due=-(w.t+12)
        if due and due>0 and w.t>=due:
            np.savez(f"{D}/film.npz",L=w.school.L,fps=30,surface=2.2,**{k:np.asarray([b[k] for b in buf],np.float32) for k in buf[0]}); best=mark; print("kept",seed,"%.0f"%w.t,flush=True); due=-(w.t+4)
        if due and due<0 and w.t>=-due: due=None
    if best>.6 or time.process_time()-t0>float(sys.argv[1]): break
