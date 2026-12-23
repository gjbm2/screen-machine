"""bench.py ROOT SEED SECS OUT|- [event,event] [ref.npz]  : step cost by part; positions saved, or compared with ref"""
import sys, time
prof = '--noprof' not in sys.argv
if not prof: sys.argv.remove('--noprof')
R = sys.argv[1]; sys.path.insert(0, R)
import numpy as np
from aquarium.service import config
import aquarium; assert aquarium.__path__[0].startswith(R), aquarium.__path__
from aquarium.service.world.sim import World
from aquarium.service.world import animals, school, kicks, body, terrain, brain, streams
seed, secs, out = int(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
ev = [e for e in (sys.argv[5].split(',') if len(sys.argv) > 5 else []) if e]
ref = np.load(sys.argv[6]) if len(sys.argv) > 6 else None
t0 = time.perf_counter(); w = World(config.built_scene(), seed); print('built in %.1f s, n=%d' % (time.perf_counter() - t0, w.cast.n))
acc, depth, cpu = {}, [], []
def wrap(owner, name, label):
    if not hasattr(owner, name): return
    f = getattr(owner, name)
    def g(*a, **k):
        t = time.thread_time(); depth.append(0.0)
        try: return f(*a, **k)
        finally:
            d = time.thread_time() - t; inner = depth.pop()
            if depth: depth[-1] += d
            c = acc.setdefault(label, [0, 0.0, 0.0, {}]); c[3][len(cpu)] = c[3].get(len(cpu), 0) + d - inner; c[0] += 1; c[1] += d; c[2] += d - inner
    setattr(owner, name, g)
if prof:
    A = animals.Animals
    for n in ('_hold', '_thrust', '_settle', '_stay_out'): 
        if hasattr(A, n): wrap(A, n, 'animals.' + n)
    wrap(A, '_shift', 'animals._shift'); wrap(animals, '_look', '_look'); wrap(animals, '_tick', '_tick'); wrap(A, '_rows', '_rows'); wrap(A, 'move', 'animals.move'); wrap(body.Bends, 'step', 'bends.step'); wrap(body.Bends, 'turn_by', 'bends.turn_by')
    wrap(kicks, 'start', 'kicks.start'); wrap(terrain.Terrain, 'sample', 'terrain.sample'); wrap(terrain.Terrain, 'distance', 'terrain.distance')
    wrap(school.School, 'step', 'school.step'); wrap(school.School, '_look_out', 'school._look_out'); wrap(school.School, '_space', 'school._space')
    wrap(school.School, 'rule', 'school.rule'); wrap(brain.Brain, 'decide', 'brain.decide'); wrap(streams.Pass, 'steer', 'pass.steer')
    if hasattr(animals, 'heading'): wrap(animals, 'heading', 'heading')
for _ in range(120): w.step()
for e in ev: print(e, w.event(e))
acc.clear()
n = int(secs * 60); wall, P = [], []
for i in range(n):
    a, b = time.thread_time(), time.perf_counter(); w.step(); cpu.append(1e3 * (time.thread_time() - a)); wall.append(1e3 * (time.perf_counter() - b))
    if i % 30 == 29: P.append(np.c_[w.animals.pos, w.animals.yaw, w.animals.pitch, w.animals.bend])
print('active', int(w.animals.active.sum()))
print('cpu  ms mean %.2f p50 %.2f p99 %.2f max %.2f' % (np.mean(cpu), *np.percentile(cpu, [50, 99]), max(cpu)))
print('wall ms mean %.2f p50 %.2f p99 %.2f max %.2f' % (np.mean(wall), *np.percentile(wall, [50, 99]), max(wall)))
for k, (c, tot, own, _) in sorted(acc.items(), key=lambda q: -q[1][2]): print('%-20s calls/step %6.2f  total %.3f  own %.3f ms' % (k, c / n, 1e3 * tot / n, 1e3 * own / n))
print('own ms, uncrowded (p20 of the ticks it runs in):', {k: round(1e3*float(np.percentile(list(c[3].values()),20)),2) for k,c in sorted(acc.items(), key=lambda q:-q[1][2])})
print('whole step p10 p20 even', np.percentile(cpu[0::2],[10,20]).round(2), 'odd', np.percentile(cpu[1::2],[10,20]).round(2))
P = np.array(P)
if out != '-': np.savez(out, P=P)
if ref is not None:
    m = min(len(P), len(ref['P'])); d = np.abs(P[:m] - ref['P'][:m]); d[..., 3] = np.minimum(d[..., 3], 2*np.pi - d[..., 3])
    print('largest difference by half second:', ' '.join('%.0e' % x for x in d.reshape(m, -1).max(1)))
import aquarium.service.protocol as _P
t=time.thread_time()
for i in range(50): w.message(i, w.t)
print('message %.2f ms'%(20*(time.thread_time()-t)))
