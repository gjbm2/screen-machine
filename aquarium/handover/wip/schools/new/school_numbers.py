"""A big school in numbers, for the length of its visit, or what a step costs with it in.

    python -m aquarium.tools.school_numbers river 1000                      # spacing, order, rock, pops, every 8 s
    python -m aquarium.tools.school_numbers "far school" 400 --stay 40
    python -m aquarium.tools.school_numbers river 1000 --cost 24 --events shark@12      # best of 6 identical runs, 10 s from there
    python -m aquarium.tools.school_numbers core 5000                       # the compiled core alone

spacing: to the nearest, body lengths, median and closest 1%. order: 1 = all one way; of the school, and among twenty neighbours.
"""
from __future__ import annotations

import argparse
import math
import os
import time

import numpy as np
from scipy.spatial import cKDTree

from aquarium.service import config
from aquarium.service.protocol import heading
from aquarium.service.world.sim import World


def cost(w, secs: float, runs: int = 6) -> np.ndarray:
    """ms of every step from here on: the best of several forks, each the same world to the bit."""
    best = None
    for _ in range(runs):
        r, out = os.pipe()
        if os.fork() == 0:
            ms = []
            for _ in range(int(60 * secs) + 10):
                t = time.thread_time()
                w.step()
                w.message(0, w.t)
                ms.append(1e3 * (time.thread_time() - t))
            os.write(out, np.array(ms[10:]).tobytes())
            os._exit(0)
        os.close(out)
        ms = np.frombuffer(b"".join(iter(lambda: os.read(r, 65536), b"")))
        os.close(r)
        os.wait()
        best = ms if best is None else np.minimum(best, ms)
    return best


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("kind", help='river, "far school", core, or - for the residents alone')
    ap.add_argument("count", type=int)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--stay", type=float)
    ap.add_argument("--every", type=float, default=8.0)
    ap.add_argument("--cost", type=float, help="time the steps from this second on")
    ap.add_argument("--events", nargs="*", default=[], help="name@seconds")
    o = ap.parse_args()
    if o.kind == "core":
        return core(o.count)
    w = World(config.built_scene(), o.seed)
    w.programme.next = {k: math.inf for k in w.programme.next}
    for _ in range(30):
        w.step()
    a, t0 = w.animals, w.t
    p = w.programme._visit(o.kind, count=o.count) if o.kind != "-" else None
    if p and o.stay:
        p.stay = o.stay
    events = sorted((float(e.split("@")[1]), e.split("@")[0]) for e in o.events)
    pops, hop, rock, was = 0, 0.0, 9.0, None
    while w.passes or o.cost:
        while events and w.t - t0 >= events[0][0]:
            print(events[0][1], w.event(events.pop(0)[1]))
        if o.cost and w.t - t0 >= o.cost:
            ms = cost(w, 10)
            print("a step: median %.2f ms, p90 %.2f, p99 %.2f, most %.2f; animals %d" % (*np.percentile(ms, [50, 90, 99]), ms.max(), a.active.sum()))
            return
        w.step()
        if o.cost:
            continue
        now = a.active.copy(), a.pos.copy()
        if was:
            for c in (now[0] & ~was[0], was[0] & ~now[0]):
                pops += int(w.windows.sees(a.pos[c], 0.4 * a.L[c]).sum())
            hop = max(hop, np.linalg.norm(now[1] - was[1], axis=1)[now[0] & was[0] & a.flown].max(initial=0))
        was = now
        k = p.i[a.active[p.i]]
        if len(k) < 20 or w.tick % int(60 * o.every):
            continue
        c, nose, tree = a.pos[k], heading(a.yaw[k], a.pitch[k]), cKDTree(a.pos[k])
        off = min(w.terrain.distance(c + e * a.L[k, None] * nose).min() for e in (-0.45, 0, 0.47))
        rock, d = min(rock, off), tree.query(c, k=2)[0][:, 1] / a.L[k]
        print("%5.1f s: %4d on, %4d in plain sight; spacing %.2f, %.2f; order %.2f, %.2f; %.2f m/s; rock %.2f m; circling %d; alarmed %d" % (
            w.t - t0, len(k), w.windows.shows(c, w.terrain).sum(), np.median(d), np.percentile(d, 1), np.linalg.norm(nose.mean(0)),
            np.linalg.norm(nose[tree.query(c, k=20)[1]].mean(1), axis=1).mean(), a.v[k].mean(), off, p.round.sum(), (p.alarm > 0).sum()), flush=True)
    print("over after %.0f s; %d pops in sight; nearest rock %.3f m; longest hop in a tick %.3f m" % (w.t - t0, pops, rock, hop))


def core(n: int) -> None:
    """The loops of shoal_core.py alone, with n fish going round where a school hangs in the open."""
    w = World(config.built_scene(), 1)
    p = w.programme._visit("far school", count=1000)
    rng, rows = np.random.default_rng(1), np.arange(n) % p.n                        # rows of the world shared: only the time counts here
    for name in "i h p want v want_v own seed phase s round alarm wait rest roll beat side room L order key".split():
        setattr(p, name, getattr(p, name)[rows].copy())
    p.n, p.come, p.live = n, n, np.arange(n)
    p.drum = p._drum(1.0)
    round_, across, r = rng.uniform(0, 2 * math.pi, n), rng.uniform(0, 2 * math.pi, n), np.sqrt(rng.random(n))
    off = p.drum[3] + p.drum[4] * r * np.cos(across)
    p.p = p.drum[:3] + np.c_[off * np.cos(round_), p.drum[5] * r * np.sin(across), off * np.sin(round_)]
    p.h = np.c_[-np.sin(round_), np.zeros(n), np.cos(round_)]
    p.want, p.round[:] = p.h.copy(), True
    ms = []
    for _ in range(1200):
        w.tick, w.t = w.tick + 1, w.t + w.dt
        t = time.thread_time()
        p.step()
        ms.append(1e3 * (time.thread_time() - t))
    near = cKDTree(p.p).query(p.p, k=2)[0][:, 1] / p.L
    print("%d fish: median %.2f ms, p99 %.2f; spacing %.2f" % (n, *np.percentile(ms[600:], [50, 99]), np.median(near)))


if __name__ == "__main__":
    main()
