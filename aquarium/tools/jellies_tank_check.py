"""Do the jellies use the tank they are given? Their world runs without an engine and is measured (aquarium/handover/jellies-contract.md, section 0).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.jellies_tank_check                         # sizes 1 and 2, three minutes of each
    ... jellies_tank_check --size 1 --minutes 5 --many 24 --seed 3 --each                             # and a line for every animal

For each size: the share of each tank's cells (4 across, 3 deep, 3 high, of the water a bell's middle can be in) that somebody has been in, and how
many of them one animal sees; how far any bell has gone through a wall (bell radii, its real points); spells of 15 s in which an animal gets less
than 0.4 of its width away; its own speed (the water that goes with it, bell widths a second; real moon jellies: 0.10 to 0.13 on average, bursts over 0.2);
how near two bells come (1: the rims of two open bells would touch side by side); what each window shows; what a tick costs.
The numbers to turn are in aquarium/scene/jellies.json and at the top of aquarium/service/world/jelly_sheet.py. Never the outcome: nobody is sent anywhere.
"""
from __future__ import annotations

import argparse
import time

import numpy as np

from aquarium.service.world import jelly_sheet as J
from aquarium.service.world.jellies import World

CELLS = (4, 3, 3)
TVS = [{"eye": [x, -.065, 1.5], "ll": [x - .825, -.464, 0], "lr": [x + .825, -.464, 0], "ul": [x - .825, .464, 0]} for x in (-1.99, 1.99)]


def run(size: float, minutes: float, many: int | None, seed: int, each: bool = False, views=TVS, threads: int = 0) -> dict:
    w = World(None, seed, views, threads=threads)
    w.setting("tank_size", size)
    if many:
        w.setting("how_many", many)
    who = np.flatnonzero(w.wanted)
    for i in who:                                                 # as if it had been this size all along: everybody at its place, in full light
        w._wall(i, None)
        w.light[i] = 1.0
    for n in range(300):                                          # those just added find their shape first
        w.step()
    r, home = w.sizes[who], w.home[who]
    out = np.zeros((len(who), 5))                                 # through the glass, the back, the sides, the floor, the top: bell radii
    arms, seen, speeds, spells, near, close, ms, view = 0.0, [set() for _ in who], [], [], np.full(len(who), 9.0), 0, [], []
    touching, last = np.zeros((len(who), len(who)), bool), None
    for n in range(int(minutes * 3600)):
        t = time.perf_counter()
        w.step()
        w.message(n, n / 60)
        ms.append(1000 * (time.perf_counter() - t))
        if n % 6:
            continue
        at = w.middle[who]
        if n % 900 == 0:
            if last is not None:
                spells.append(np.linalg.norm(at - last, axis=1) / 2 / r < .4)
            last = at.copy()
        speeds.append(np.concatenate([g.swim for g in w.shoals])[who])
        for k, i in enumerate(who):
            box = w.walls[home[k]]
            p = w.out[i, :J.N, :3] / (100 * J.UNIT_M) + at[k, [1, 0, 2]]           # deep, across, high: units
            lo, hi = p[:J.NB].min(0), p[:J.NB].max(0)
            out[k] = np.maximum(out[k], np.array([box[2] - lo[0], hi[0] - box[3], max(box[0] - lo[1], hi[1] - box[1]), box[4] - lo[2], hi[2] - box[5]]) / r[k])
            arms = max(arms, float((box[2] - p[J.NB:, 0].min()) / r[k]))
            half, mid = (box[1::2] - box[::2]) / 2, (box[1::2] + box[::2]) / 2
            cell = np.clip(((at[k] - mid) / np.maximum(half - .9 * r[k], .1) + 1) / 2, 0, .999) * CELLS
            seen[k].add((home[k], *cell.astype(int)))
        apart = np.linalg.norm(at[:, None] - at[None], axis=2) / (r[:, None] + r[None])
        np.fill_diagonal(apart, 9)
        near = np.minimum(near, apart.min(1))
        hit = apart < .7
        close += int((hit & ~touching).sum()) // 2
        touching = hit | (touching & (apart < .8))
        view.append(w.in_view())
    v, spells = np.linalg.norm(np.array(speeds), axis=2) / 2, np.array(spells)
    total = np.prod(CELLS)
    print(f"tank size {size}: {len(who)} animals, {minutes:g} min, seed {seed}. " + "; ".join(f"tank {k}: {b[1] - b[0]:.2f} x {b[5] - b[4]:.2f} x {b[3]:.2f} m deep, {int((home == k).sum())} animals, "
          f"{len(set().union(*[s for s, h in zip(seen, home) if h == k]))} of {total} cells" for k, b in enumerate(w.boxes)))
    print(f"  one animal's cells: {np.mean([len(s) for s in seen]):.1f} on average, {min(len(s) for s in seen)} the least | through the glass at most {out[:, 0].max():.2f} bell radii (arms {arms:.2f}), "
          f"back {out[:, 1].max():.2f}, sides {out[:, 2].max():.2f}, floor {out[:, 3].max():.2f}, top {out[:, 4].max():.2f}")
    print(f"  15 s spells going nowhere: {int(spells.sum())} of {spells.size} | own speed {v.mean():.3f} widths/s (each one's average {v.mean(0).min():.3f} to {v.mean(0).max():.3f}), over 0.2 for {100 * (v > .2).mean():.0f} % of the time")
    print(f"  nearest two came: {near.min():.2f}; nearer than 0.7: {close} times ({close / minutes / len(who):.2f} a minute for each animal) | in the windows on average {np.mean(view, 0).round(1).tolist()}, least {np.min(view, 0).tolist()}")
    print(f"  a tick with everything on one thread (step and message): {np.percentile(ms, 50):.2f} ms middling, {np.percentile(ms, 99):.2f} the hundredth, {max(ms):.1f} the worst", flush=True)
    if each:
        for k, i in enumerate(who):
            print(f"    {i:2d} size {r[k]:.2f} tank {home[k]}: {len(seen[k]):2d} cells, {v[:, k].mean():.3f} widths/s, nowhere {int(spells[:, k].sum())} of {len(spells)}, through the glass {out[k, 0]:.2f}, nearest {near[k]:.2f}")
    return {"through_glass": float(out[:, 0].max()), "speed": float(v.mean()), "nowhere": float(spells.mean())}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--size", type=float, nargs="+", default=[1.0, 2.0])
    ap.add_argument("--minutes", type=float, default=3.0)
    ap.add_argument("--many", type=int)
    ap.add_argument("--seed", type=int, default=5)
    ap.add_argument("--each", action="store_true")
    a = ap.parse_args()
    for one in a.size:
        run(one, a.minutes, a.many, a.seed, a.each)
