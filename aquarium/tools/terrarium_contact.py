"""The turtles' contact with the set, measured on the drawn skin itself (27 Dec, v2 of the legs): are held feet on the surface, is the belly above it,
does any limb or shell go into wood, sand or rock; and how the haul-outs go.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_contact [minutes=4] [seeds=1,2]

Every quarter second, for every turtle: the mesh posed exactly as the engine poses it (terrarium_turtle.pose, which the shader copies), in the world.
- a held foot (on a hold for over half a second): its sole's lowest point against the surface under it: + sunk in, - floating above (mm)
- the shell's underside (plastron and rim) and the shell: how deep its deepest point is in what it lies on (mm; it rests on the set: up to GIVE)
- a limb: how deep its deepest point is in the set (mm), feet and claws left out (they are the held feet above)
Then the climbs: tries for the lamp, haul-outs, gave up, kicks free (stuck 7 s), and how long from "turns for the water" to in.
"""
from __future__ import annotations

import sys

import numpy as np

from aquarium.service.world import terrarium_turtle as TT
from aquarium.tools import terrarium_turtle as TU
from aquarium.tools.terrarium_climbs import turtles

WORDS = ["roam", "breathe", "rest", "bask", "lie", "leave"]


def run(minutes, seed, every=.25):
    w = turtles(seed)
    m = TU.build()
    kind, leg, along = m["kind"], m["leg"], m["p"][:, 0]
    feet = [np.flatnonzero((kind == TU.LEG) & (leg == j) & (along > 2.0)) for j in range(4)]
    limbs = np.flatnonzero((kind == TU.LEG) & (along > .9) & (along <= 1.97))
    span = {n: (a, b) for n, a, b, _ in m["names"]}
    hard = np.arange(span["carapace"][0], span["plastron"][1])                 # carapace, its underside, plastron
    soft = np.arange(span["body"][0], span["tail"][1])                         # the skin between the shells, the tail
    head = np.flatnonzero((kind == TU.NECK) | (kind == TU.HEAD))
    held_for = np.zeros((w.n, 4))
    rows, events, turned = [], [], {}
    ticks = int(minutes * 3600)
    for k in range(ticks):
        w.tick()
        for what, i in w.notes:
            events.append((w.t, what, i))
            if what == "turns for the water":
                turned[i] = w.t
            if what == "went in" and i in turned:
                events.append((w.t, "in after", i, w.t - turned.pop(i)))
        w.notes.clear()
        st = w.s["state"]
        held_for = np.where(st == TT.HOLD, held_for + 1 / 60, 0)
        if k % int(60 * every):
            continue
        for i in range(w.n):
            q, X, R, L = TU.of_world(w, i)
            P = TU.pose(m, **q) * L @ np.asarray(R).T + X
            pool = w.pools[w.room[i]]
            out = [w.t, i, WORDS.index(w.doing[i]), float(w.s["under"][i])]
            for j in range(4):
                if held_for[i, j] > .5 and w.s["who"][i, j] >= 0:             # on another turtle's shell: not the set's to judge
                    out.append(np.inf)
                elif held_for[i, j] > .5:
                    d = pool.touch(P[feet[j]], hard=False)[0]
                    out.append(1000 * d.max())
                else:
                    out.append(np.nan)
            out.append(1000 * pool.touch(P[hard], hard=False)[0].max())
            out.append(1000 * pool.touch(P[limbs], hard=False)[0].max())
            out.append(1000 * pool.touch(P[soft], hard=False)[0].max())
            out.append(1000 * pool.touch(P[head], hard=False)[0].max())
            out += [float(X[0]), float(X[1] - w.wl), float(X[2])]                # where it is: u, height over the water, -d
            rows.append(out)
    r = np.array(rows)
    held = r[:, 4:8].ravel()
    print(f"  held feet on another turtle: {np.isinf(held).sum()}")
    held = held[np.isfinite(held)]
    print(f"seed {seed}, {minutes} min, {len(r)} samples")
    if len(held):
        print(f"  held feet ({len(held)}): sole vs surface mm, + sunk, - floating: median {np.median(held):+.1f}, 5..95% {np.percentile(held, 5):+.1f} .. {np.percentile(held, 95):+.1f};"
              f" floating > 10 mm {np.mean(held < -10):.1%}, sunk > 8 mm {np.mean(held > 8):.1%}")
    for name, c in (("hard shell", 8), ("limbs", 9), ("skin between shells, tail", 10), ("neck, head", 11)):
        v = r[:, c]
        by = {WORDS[u]: round(float(np.percentile(v[r[:, 2] == u], 99)), 1) for u in np.unique(r[:, 2]).astype(int)}
        print(f"  {name} into the set mm: median {np.median(v):+.1f}, 95% {np.percentile(v, 95):+.1f}, 99% {np.percentile(v, 99):+.1f}, worst {v.max():+.1f}; 99% by urge {by}")
    count = {q: sum(1 for e in events if e[1] == q) for q in ("makes for the lamp", "hauled out", "gave up", "turns for the water", "went in", "kicks free", "backs off the rocks")}
    print("  ", count)
    ins = [round(e[3], 1) for e in events if e[1] == "in after"]
    print("   from 'turns for the water' to in, s:", ins)
    return r, events


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    for s in (a[1] if len(a) > 1 else "1,2").split(","):
        r, e = run(float(a[0]) if a else 4.0, int(s))
        if "--keep" in sys.argv:
            np.save(f"contact_{s}.npy", r)
