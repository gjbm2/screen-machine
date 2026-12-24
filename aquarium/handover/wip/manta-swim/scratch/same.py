import sys, importlib.util, time, numpy as np
from aquarium.tools import bigtank_manta_swim as N, bigtank_manta as M
from aquarium.service.world import swim as W
sp = importlib.util.spec_from_file_location("old", sys.argv[1]); O = importlib.util.module_from_spec(sp)
M.FEATHER_ = M.FEATHER; M.FEATHER = 0.0
src = open(sys.argv[1]).read(); exec(compile(src, sys.argv[1], "exec"), O.__dict__)
rng = np.random.default_rng(1); res = []
for K in (O, N):
    rng = np.random.default_rng(1); p, wg, sw, mo = K.alone(n=2); who = np.arange(2); out = []
    for i in range(400):
        mo.turn[:] = [.3, -.2]; mo.sense(sw, who, 1/60); mo.act(1/60); push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, 1/60, push); sw.step(1/60, push=push)
        out.append(np.r_[sw.X.ravel(), sw.xi.ravel(), push.ravel()])
    res.append(np.array(out))
print("compiled against plain over 400 steps, furthest apart: place %.2e, velocity %.2e, force %.2e N" % tuple(np.abs(res[0]-res[1])[:, a:b].max() for a, b in ((0,6),(6,18),(18,None))))
t = time.perf_counter()
for i in range(3000): wg.shape()
a = time.perf_counter()
for i in range(3000): wg.loads(sw, who, 1/60, push)
b = time.perf_counter()
for i in range(3000): mo.sense(sw, who, 1/60)
c = time.perf_counter()
for i in range(3000): mo.act(1/60)
d = time.perf_counter()
print("two mantas, ms: shape %.3f loads %.3f sense %.3f act (with shape) %.3f" % ((a-t)/3, (b-a)/3, (c-b)/3, (d-c)/3))
