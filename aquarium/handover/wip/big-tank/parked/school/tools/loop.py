"""The runner's own loop (aquarium/service/world/runner.py child_main), with timers on its parts.
   loop.py SECONDS PROPEL COUNT [flat] [parts] [seed=N] [swing=X] [row.key=value ...]
flat: steps back to back (no sleeping): the cost alone. Otherwise 60 a second on the clock, late counted as the runner counts it."""
import gc, json, os, sys, time, tempfile
from collections import deque
from pathlib import Path
import numpy as np

a = sys.argv[1:]
seconds = float(a[0])
flat, parts = "flat" in a, "parts" in a
seed = int(dict(x.split("=", 1) for x in a if "=" in x).get("seed", 1))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mk
path = mk.scene([x for x in a[1:] if "=" in x and not x.startswith("seed=")])
d = path.parent
propel = json.loads(path.read_text())["tank"].get("propel"); count = ""

if "tree" not in a:
    import importlib.util
    spec = importlib.util.spec_from_file_location("aquarium.service.world.bigtank_school", os.path.dirname(os.path.abspath(__file__)) + "/new/bigtank_school.py")
    mod = importlib.util.module_from_spec(spec); sys.modules[spec.name] = mod; spec.loader.exec_module(mod)
    import aquarium.service.world as pkg; pkg.bigtank_school = mod
    import aquarium.tools as tk; sp = importlib.util.spec_from_file_location('aquarium.tools.bigtank_jack_swim', '/tmp/claude-1000/s/509632751876/scratchpad/school/r4/new/bigtank_jack_swim.py'); js = importlib.util.module_from_spec(sp); sys.modules[sp.name] = js; sp.loader.exec_module(js); tk.bigtank_jack_swim = js
from aquarium.service.world import runner as RN, bigtank as B, bigtank_school as SC
t0 = time.time()
world = B.World(None, seed, None, scene=path)
print(f"built in {time.time() - t0:.1f} s; load {os.getloadavg()[0]:.1f}; propel {world.tank.get('propel')!r}; fish {[s.n for _, s in world.schools]}", flush=True)

acc = {}                                                       # name -> [wall ns, cpu ns] this tick
def timed(obj, name, label):
    f = getattr(obj, name)
    def g(*x, **k):
        w, c = time.perf_counter_ns(), time.thread_time_ns()
        try:
            return f(*x, **k)
        finally:
            e = acc.setdefault(label, [0, 0])
            e[0] += time.perf_counter_ns() - w
            e[1] += time.thread_time_ns() - c
    setattr(obj, name, g)

for _, s in world.schools:
    timed(s, "step", "school.step"); timed(s, "write", "school.write")
    if parts:
        timed(s, "wants", "wants")
        if s.body is not None:
            for obj, n, lab in ((s.body.motor, "sense", "sense"), (s.body.motor, "act", "act"), (s.body.spine, "shape", "shape"), (s.body.swim, "step", "swim.step")):
                timed(obj, n, lab)
timed(world, "_skin", "skins")                                 # counted off a school's cost only when the school asked for them
for _, s_ in world.schools:
    def only(step):
        def g(dt, animals=(), tick=0, skin=None):
            def sk(j):
                c = time.thread_time_ns()
                try: return skin(j)
                finally:
                    e = acc.setdefault("asked", [0, 0]); e[1] += time.thread_time_ns() - c
            return step(dt, animals, tick, sk)
        return g
    s_.step = only(s_.step)
if parts:
    for n in ("_flock", "_wish", "_ahead", "_berth", "_advance", "_count", "_record"):
        timed(SC, n, n)
    for n in ("_urges", "_wander", "_give_way", "_move", "_apart"):
        if hasattr(world, n):
            timed(world, n, n)
from aquarium.service.world import swim as W
from aquarium.tools import bigtank_jack_swim as JS
def compiled():
    return {f"{m.__name__.split('.')[-1]}.{n}": len(f.signatures) for m in (SC, JS, W) for n, f in vars(m).items() if hasattr(f, "signatures")}
before = compiled()
gcs = []
def on_gc(phase, info):
    if phase == "start":
        gcs.append([time.perf_counter_ns(), info["generation"], 0])
    else:
        gcs[-1][2] = time.perf_counter_ns() - gcs[-1][0]
gc.callbacks.append(on_gc)

gc.collect(); gc.freeze()
HZ, dt = RN.HZ, 1.0 / RN.HZ
clock = RN.raw_clock
T0 = clock()
base, n, late, rows = 0.0, 0, 0, []
N = int(seconds * HZ)
while n < N:
    due = base + n * dt
    if not flat:
        wait = due - (clock() - T0)
        if wait > 0:
            time.sleep(wait)
        elif wait < -RN.BEHIND_S:
            base -= wait; late += 1
            continue
        elif wait < -RN.MAX_CATCH_UP * dt:
            late += 1
    acc.clear(); g0 = len(gcs)
    w, c = time.perf_counter_ns(), time.thread_time_ns()
    world.step()
    w1, c1 = time.perf_counter_ns(), time.thread_time_ns()
    msg = world.message(seq=n, time=due, epoch=1)
    w2, c2 = time.perf_counter_ns(), time.thread_time_ns()
    rows.append((n, (w2 - w) / 1e6, (c2 - c) / 1e6, (w1 - w) / 1e6, (c1 - c) / 1e6, {k: (v[0] / 1e6, v[1] / 1e6) for k, v in acc.items()},
                 [(g[1], g[2] / 1e6) for g in gcs[g0:]]))
    n += 1

q = lambda v, p: float(np.percentile(v, p))
wall, cpu = np.array([r[1] for r in rows]), np.array([r[2] for r in rows])
sch = np.array([sum(v[1] * (-1 if k == "asked" else 1) for k, v in r[5].items() if k in ("school.step", "school.write", "asked")) for r in rows])
schw = np.array([sum(v[0] for k, v in r[5].items() if k in ("school.step", "school.write")) for r in rows])
skip = 120                                                    # the first two seconds apart (the caches fill)
print(f"{'flat' if flat else 'clocked'} {seconds:.0f} s, {propel!r}, fish {[sc.n for _, sc in world.schools]}, load now {os.getloadavg()[0]:.1f}: late {late}")
for name, v in (("tick wall ms", wall), ("tick cpu ms", cpu), ("school cpu ms", sch), ("school wall ms", schw), ("rest cpu ms", cpu - sch)):
    v = v[skip:]
    print(f"  {name:15s} mean {v.mean():6.3f}  p5 {q(v,5):6.3f}  p50 {q(v,50):6.3f}  p95 {q(v,95):6.3f}  p99 {q(v,99):6.3f}  max {v.max():6.2f}")
print(f"  first 5 ticks wall ms: {[round(float(x), 2) for x in wall[:5]]}; cpu: {[round(float(x), 2) for x in cpu[:5]]}")
print(f"  ticks over 14 ms wall: {int((wall[skip:] > 14).sum())}; by cpu: {int((cpu[skip:] > 14).sum())}; garbage collections {len(gcs)} (gen2 {sum(1 for g in gcs if g[1] == 2)})")
if parts:
    names = sorted({k for r in rows for k in r[5]})
    for k in names:
        v = np.array([r[5].get(k, (0, 0))[1] for r in rows[skip:]]); nz = v[v > 0]
        print(f"    {k:13s} cpu mean a tick {v.mean() * 1000:7.1f} us; when it runs: p5 {q(nz,5) * 1000:7.1f}  p50 {q(nz,50) * 1000:7.1f}  p99 {q(nz,99) * 1000:8.1f}  max {nz.max():6.2f} ms  ({len(nz)} times)")
after = compiled()
print("  loops compiled inside the loop:", {k: (before[k], v) for k, v in after.items() if v != before[k]} or "none")
print("  schools' reports:", [sc.report() for _, sc in world.schools])
print("  slowest ticks by cpu (tick, wall, cpu, step cpu | parts cpu | gc):")
for r in sorted(rows[skip:], key=lambda r: -r[2])[:10]:
    print(f"    {r[0]:5d} %30={r[0] % 30:2d} %3={r[0] % 3}  wall {r[1]:6.2f}  cpu {r[2]:6.2f}  step {r[4]:6.2f} | " + " ".join(f"{k}={v[1]:.2f}" for k, v in sorted(r[5].items(), key=lambda kv: -kv[1][1])[:6]) + f" | {r[6]}")
print("  slowest ticks by wall:")
for r in sorted(rows[skip:], key=lambda r: -r[1])[:6]:
    print(f"    {r[0]:5d} wall {r[1]:6.2f}  cpu {r[2]:6.2f} | {r[6]}")
import shutil; shutil.rmtree(d, ignore_errors=True)
