import time, numpy as np, cProfile, pstats, io
from aquarium.tools import bigtank_manta_swim as MS
p, wg, sw, mo = MS.alone(n=2); who = np.arange(2); dt = 1 / 60
T = {"sense+act": 0.0, "loads": 0.0, "step": 0.0}
def run(n):
    for i in range(n):
        a = time.process_time(); mo.sense(sw, who, dt); mo.act(dt)
        b = time.process_time(); push = np.zeros((len(p.owner), 3)); wg.loads(sw, who, dt, push)
        c = time.process_time(); sw.step(dt, push=push); d = time.process_time()
        T["sense+act"] += b - a; T["loads"] += c - b; T["step"] += d - c
run(200); T = dict.fromkeys(T, 0.0); run(1500)
print({k: "%.3f ms" % (v / 1500 * 1e3) for k, v in T.items()}, "pieces", len(p.owner))
pr = cProfile.Profile(); pr.enable(); run(600); pr.disable()
s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats("cumulative").print_stats(14); print(s.getvalue()[:2600])
