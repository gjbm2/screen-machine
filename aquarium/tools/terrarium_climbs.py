"""How the terrarium's turtles climb, tip, lie and go back in, as numbers over many climbs (24 Dec 2026): the owner's and the keeper's remarks, measured.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_climbs [minutes=5] [seeds=1,2] [--skin] [--say]

Only the turtles run (no fish, no boa), with short spells in the water and in the warm so that they climb often. For each climb that ends lying: how long the
tip took (from 35 to 12 degrees nose-up, the last time) and how fast it was at its fastest, how high its lower shell is over what it lies on 8 s later. For each
that goes back in: how long from the first move to under water, and its fastest. --skin: how much of each leg is inside the shell or inside wood and
ground, every half second, from the drawn skin itself. --say prints each event with its place.
"""
from __future__ import annotations

import copy
import sys
import time

import numpy as np

from aquarium.service.world import base
from aquarium.service.world import terrarium_set as T
from aquarium.service.world import terrarium_turtle as TT


def turtles(seed, swim=(20, 60), warm=(40, 100), **knobs):
    sc = base.read("terrarium")
    wl = T.level(sc, .928125)
    pools = [TT.Pool(T.Enclosure(t, wl), .825) for t in sc["tanks"]]
    row = sc["species"][0]
    u = copy.deepcopy(row["urges"])
    u["bask"]["swim_s"], u["bask"]["warm_s"] = list(swim), list(warm)
    begins = [tuple(b) for t in sc["tanks"] for b in t["turtles"]["begins"]]
    return TT.Turtles(pools, [t["turtles"] for t in sc["tanks"]], [0, 0, 0, 1, 1, 1], row["lengths_m"], begins, u, seed, **knobs)


def angles(w):
    R = w.swim.R
    return np.degrees(np.arcsin(np.clip(-R[:, 1, 2], -1, 1))), np.degrees(np.arcsin(np.clip(R[:, 1, 0], -1, 1)))


def under_it(w, i):
    """How far its lower shell is over what is under it (the nearest of the plastron's points), metres."""
    P = w.swim.X[i] + TT.TOUCH[:12] * w.L[i] @ w.swim.R[i].T
    return float(-w.pools[w.room[i]].touch(P)[0].max())


def run(minutes, seed, skin=False, say=False, **knobs):
    w = turtles(seed, **knobs)
    n = w.n
    if skin:
        from aquarium.tools import terrarium_turtle as TU
        m = TU.build()
    log, events, later, hid, long_, start, fails = [], [], [], [], [], {}, 0
    t0 = time.thread_time()
    cpu = 0.0
    for k in range(int(minutes * 3600)):
        a = time.thread_time()
        w.tick()
        cpu += time.thread_time() - a
        for what, i in w.notes:
            events.append((w.t, what, i))
            if say:
                print(f"  {w.t:6.1f} {what} {i} at {np.round(w.swim.X[i] - [0, w.wl, 0], 2)}")
            if what == "hauled out":
                later.append((w.t + 8, i))
            if what in ("makes for the lamp", "turns for the water"):
                start[(what, i)] = w.t
        w.notes.clear()
        if k % 6 == 0:
            p, r = angles(w)
            log.append(np.stack([p, r, w.s["under"], np.linalg.norm(w.swim.xi[:, :3], axis=1), [TT_WORD.index(q) for q in w.doing]], 1))
        for t, i in [q for q in later if q[0] <= w.t]:
            later.remove((t, i))
            if w.doing[i] == "lie":
                p, r = angles(w)
                long_.append((round(w.t), i, round(1000 * under_it(w, i)), round(p[i]), round(r[i])))
        if skin and k % 30 == 0:
            for i in range(n):
                q, X, R, L = TU.of_world(w, i)
                pool = w.pools[w.room[i]]
                hid.append((w.t, i, TT_WORD.index(w.doing[i]), *TU.hidden(m, TU.pose(m, **q), R, X, L, lambda P: pool.touch(P)[0]).ravel()))
    log = np.array(log)
    tips = []
    for t, what, i in events:
        if what != "hauled out":
            continue
        a = max(int((t - 40) * 10), 0)
        b = min(int((t + 6) * 10), len(log))
        p = log[a:b, i, 0]
        up = np.flatnonzero(p > 35)
        if not len(up):
            continue
        down = np.flatnonzero(p[up[-1]:] < 12)
        if len(down):
            tips.append((round(t), i, round(down[0] / 10, 1), round(float(-np.diff(p[up[-1]:up[-1] + down[0] + 1]).min() * 10))))
    ins = []
    for t, what, i in events:
        if what == "went in" and ("turns for the water", i) in start:
            a, b = int(start[("turns for the water", i)] * 10), min(int(t * 10) + 1, len(log))
            u = log[a:b, i, 2]
            dry = np.flatnonzero(u < .05)
            ins.append((round(t), i, round(t - start[("turns for the water", i)], 1), round((len(u) - dry[-1]) / 10, 1) if len(dry) else 0.0, round(float(log[a:b, i, 3].max(initial=0)), 2)))
    count = {q: [sum(1 for _, what, i in events if what == q and (w.room[i] == r)) for r in (0, 1)] for q in ("makes for the lamp", "hauled out", "gave up", "turns for the water", "went in", "kicks free")}
    print(f"seed {seed}, {minutes} min: {count}  {cpu / (minutes * 3600) * 1e3:.2f} ms a tick, deepest (sand wood rock glass each other) {np.round(w.deepest.max(0), 3)}")
    print("  tips (when, who, seconds 35 to 12 degrees, fastest degrees a second):", tips, " middle", np.median([q[2] for q in tips]) if tips else "-")
    print("  8 s after (when, who, mm under its shell, pitch, roll):", long_)
    print("  back in (when, who, from the thought, from the last dry moment, fastest m/s):", ins)
    if skin:
        h = np.array(hid)
        s = np.maximum.accumulate(h[:, 3:].reshape(-1, 4, 2), axis=0)[-1]
        print("  a leg inside the shell, most:", s[:, 0].round(2), " inside wood or ground, most:", s[:, 1].round(2))
        tot = h[:, 3:].reshape(-1, 4, 2).sum(2)
        for lim in (.1, .25, .5):
            print(f"  legs more than {lim:.0%} hidden: {(tot > lim).mean():.2%} of the time, by urge", {TT_WORD[u]: f"{(tot[h[:, 2] == u] > lim).mean():.1%}" for u in np.unique(h[:, 2]).astype(int)})
        j = np.unravel_index(np.argsort(-tot, axis=None)[:8], tot.shape)
        print("  worst:", [(round(h[a, 0], 1), int(h[a, 1]), TT_WORD[int(h[a, 2])], int(b), h[a, 3 + 2 * b:5 + 2 * b].round(2).tolist()) for a, b in zip(*j)])
    return w, log, events


TT_WORD = ["roam", "breathe", "rest", "bask", "lie", "leave"]

if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    for seed in (a[1] if len(a) > 1 else "1,2").split(","):
        run(float(a[0]) if a else 5.0, int(seed), "--skin" in sys.argv, "--say" in sys.argv)
