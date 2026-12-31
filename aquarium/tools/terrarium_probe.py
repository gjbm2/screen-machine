"""The mend stage's checks of the terrarium's world (25 Dec 2026; aquarium/handover/wip/terrarium/mend.md), kept so that they can be run again.

    P="aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_probe"
    $P swim                      # one turtle alone in the right pool's open water, its asks held: speed at go 1, .64 (roaming), .4 (near its goal)
    $P frog [minutes=12]         # the two frogs alone, hopping often: how deep the middle goes on landing, how fast it lands
    $P kept [seconds=60]         # brought back from a pickle at that second of seed 3: does it go on the same, message for message, over 20 ticks?
    $P tip [minutes=4] [seed=1]  # each tip over the log's edge (climbs harness): 35 -> 12 degrees nose-up, how long, how fast at its fastest, and tick by tick
    $P fish [minutes=10]         # seed 3 as the test: every fish more than 2 mm into the set, when, and the nearest turtle then

No Unreal, nothing drawn. Each prints a few lines; mend.md has what they said.
"""
from __future__ import annotations

import pickle
import sys

import numpy as np

from aquarium.service.tests import test_scenes as TSC
from aquarium.service.world import base
from aquarium.service.world import solids as SO
from aquarium.service.world import terrarium as Q
from aquarium.service.world import terrarium_set as T
from aquarium.service.world import terrarium_small as SM
from aquarium.service.world import terrarium_turtle as TT


def swim(secs=6.0, depth=.12, L=.33):
    sc = base.read("terrarium")
    wl = T.level(sc, .928125)
    pools = [TT.Pool(T.Enclosure(t, wl), .825) for t in sc["tanks"]]
    row = sc["species"][0]
    for go in (1.0, .64, .4):
        w = TT.Turtles(pools, [t["turtles"] for t in sc["tanks"]], [1], [L], [(-.55, -depth, .30, 90.0, "roam")], row["urges"], 1)
        level = w.wl - depth

        def think(i, dt, w=w, go=go, level=level):
            X, xi = w.swim.X[0], w.swim.xi[0]
            a = dict.fromkeys(TT.ASKS, 0.0)
            a.update(go=go, out=1.0, swims=1.0, loose=1.0, air=float(np.clip(.04 * np.tanh((X[1] - level) / .06) + .12 * xi[1], -TT.FLOAT, TT.FLOAT)), nod=.2)
            w.ask[0] = [a[k] for k in TT.ASKS]
        w._think = think
        xs = []
        for _ in range(int(secs * 60)):
            w.tick()
            xs.append(w.swim.X[0].copy())
        xs = np.array(xs)
        a = int(2.5 * 60)
        v = (xs[-1] - xs[a]) / (secs - 2.5)
        print(f"go {go:.2f}: {100 * np.linalg.norm(v[[0, 2]]):.1f} cm/s over the last {secs - 2.5:.1f} s, {L} m shell, {depth} m down")


def frog(minutes=12.0):
    w = Q.World(None, 3, TSC.VIEWS)
    f, rng, dt = w.frogs, np.random.default_rng(5), 1 / 60
    worst, lands, was, vin = [], [], f.state.copy(), np.zeros(f.n)
    for _ in range(int(3600 * minutes)):
        for i in range(f.n):
            if f.state[i] == SM.SIT and f.goal[i] is None and rng.uniform() < dt / 2.0:
                f._choose(i, far=rng.choice([1.0, 1.4]))
        f.tick(dt, w.turtles.swim.X[w.T_room == f.room] + w.middle[f.room])
        g = SO.nearest_many(np.ascontiguousarray(f.X), np.full(f.n, f.room), w.S, True)
        worst.append(np.where(g[2] != SO.STEM, SM.TALL - g[0], 0).max())
        for i in range(f.n):
            if f.state[i] == SM.FLY:
                vin[i] = max(vin[i], -f.V[i] @ g[1][i])
            if was[i] == SM.FLY and f.state[i] == SM.SIT:
                lands.append(vin[i])
                vin[i] = 0
        was = f.state.copy()
    worst = np.array(worst)
    print(f"landings {len(lands)}, into the ground at most {1000 * worst.max():.1f} mm, 99.9 in 100 under {1000 * np.percentile(worst, 99.9):.1f}; "
          f"fastest landing {max(lands, default=0):.2f} m/s")


def kept(seconds=60.0):
    w = Q.World(None, 3, TSC.VIEWS)
    while w.t < seconds:
        w.step()
    again = pickle.loads(pickle.dumps(w))
    for n in range(1, 21):
        w.step(), again.step()
        if w.message(n, 0.0) != again.message(n, 0.0):
            print(f"brought back at {seconds:g} s, it goes on differently after {n} ticks")
            return
    print(f"kept whole over 20 ticks at {seconds:g} s of seed 3")


def tip(minutes=4.0, seed=1):
    from aquarium.tools import terrarium_climbs as C
    w = C.turtles(seed)
    rows, events = [], []
    for _ in range(int(minutes * 3600)):
        w.tick()
        events += [(w.t, what, i) for what, i in w.notes]
        w.notes.clear()
        R = w.swim.R
        pitch = np.degrees(np.arcsin(np.clip(-R[:, 1, 2], -1, 1)))
        rate = np.degrees(np.einsum("ni,ni->n", R[:, :, 0], w.swim.xi[:, 3:6]))
        rows.append(np.column_stack([np.full(w.n, w.t), pitch, rate, w.s["under"], w.s["grounded"], w.s["state"], w.nerve[:, 0], w.nerve[:, 3], w.s["effort"],
                                     np.linalg.norm(w.s["pull"], axis=2)]))
    rows = np.array(rows)
    for t, what, i in events:
        if what != "hauled out":
            continue
        a, b = max(int((t - 40) * 60), 0), min(int((t + 4) * 60), len(rows))
        up = np.flatnonzero(rows[a:b, i, 1] > 35)
        if not len(up):
            continue
        s = a + up[-1]
        down = np.flatnonzero(rows[s:b, i, 1] < 12)
        e = s + (down[0] if len(down) else 240)
        print(f"seed {seed} turtle {i} hauled out at {t:.1f}: 35 -> 12 degrees in {(e - s) / 60:.1f} s, fastest {-rows[s:e + 1, i, 2].min():.0f} deg/s")
        for r in rows[max(s - 60, 0):e + 30:6, i]:
            print(f"   {r[0]:6.1f} pitch {r[1]:+5.1f} rate {r[2]:+6.1f} under {r[3]:.2f} grounded {int(r[4])} legs {''.join('REH'[int(q)] for q in r[5:9])} "
                  f"go {r[9]:.2f} lie {r[10]:.2f} effort {r[11]:.2f} pulls {np.round(r[12:16], 2)}")


def fish(minutes=10.0):
    w = Q.World(None, 3, TSC.VIEWS)
    bad = []
    for n in range(int(3600 * minutes)):
        if n % 3000 == 1500:
            w.event(w.events[(n // 3000) % len(w.events)])
        w.step()
        if n % 30:
            continue
        X = np.ascontiguousarray(w.b.X)
        gap, _, kind, what = SO.nearest_many(X, w.F_room, w.S)
        for j in np.flatnonzero((kind != SO.STEM) & (gap < -.002)):
            Tx = w.turtles.swim.X + w.middle[w.turtles.room]
            same = w.turtles.room == w.F_room[j]
            near = np.linalg.norm(Tx[same] - X[j], axis=1).min() if same.any() else 9.0
            bad.append((n / 60, int(j), -gap[j], int(kind[j]), int(what[j]), near))
    print(len(bad), "samples of a fish over 2 mm into the set")
    for b in sorted(bad, key=lambda q: -q[2])[:20]:
        print("  t %6.1f fish %2d %.4f m in, kind %d, what %d, nearest turtle %.3f m" % b)


def rear(seed=4, who=2, first=45.0, last=52.0):
    """The world as terrarium_film's take makes it (seed, 10 s, then asked turtle_climb), turtle `who` tick by tick from `first` to `last` seconds after the ask:
    its pitch, height, legs (R row, E reach, H hold), pulls and asks. Round 2 of mend: the climber that went over backwards off another's back."""
    from aquarium.tools import kept as K
    from aquarium.tools import terrarium_film as TF
    w = K.world_at(Q.World, 10.0, seed, views=TF.views())
    print("asked", w.event("turtle_climb"))
    t0, T = w.t, w.turtles
    while w.t - t0 < last:
        w.step()
        if w.t - t0 < first or int(round((w.t - t0) * 60)) % 6:
            continue
        R = T.swim.R[who]
        pitch = np.degrees(np.arcsin(np.clip(-R[1, 2], -1, 1)))
        m, s_ = T.minds[who], T.s
        print(f"{w.t - t0:6.2f} pitch {pitch:+5.1f} up.y {R[1, 1]:+.2f} y {T.swim.X[who, 1]:+.3f} under {s_['under'][who]:.2f} grounded {int(s_['grounded'][who])} "
              f"legs {''.join('REH'[int(q)] for q in s_['state'][who])} pulls {np.round(np.linalg.norm(s_['pull'][who], axis=1), 2)} urge {m.urge} "
              f"asks {np.round(T.nerve[who], 2).tolist()}", flush=True)


if __name__ == "__main__":
    what, *rest = sys.argv[1:] or ["swim"]
    {"swim": swim, "frog": frog, "kept": kept, "tip": tip, "fish": fish, "rear": rear}[what](*[float(v) if "." in v else int(v) for v in rest])
