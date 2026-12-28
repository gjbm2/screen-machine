"""Goldfish v2 on the processor: one TV's tank as goldfish_props.py draws it (the set, its shadows, both end walls, the surface), with the world's own fish
moving in it, posed by the shared fish's own rule (scene_fish.Fish.posed, what fins_move.hlsl does) from the record the world sends. No Unreal.
For judging movement and sizes beside film; the light is the sketch's, not the engine's. Fish are drawn over the set (a fish behind a plant shows through it).

    CPU="aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_v2_film"
    SCENE_FILM_SS=1 $CPU film OUT.mp4 south-screen 40 12 --seed 4 --px 960 --fps 30       # from 40 s of the world, 12 s
    $CPU film OUT.png south-screen 40 0 --px 1920                                          # one still

Run it in the tree whose scene file and world are to be seen (the gf copy for v2).
"""
from __future__ import annotations

import argparse

import numpy as np

from aquarium.service.world.tank_shell import K
from aquarium.tools import goldfish_props as GP
from aquarium.tools import goldfish_sketch as SK
from aquarium.tools import goldfish_v2_fish as GF
from aquarium.tools import scene_film as F

WATER = F.Water(np.array([1.0, .97, .90]) * 1.1, np.array([.030, .042, .048]), np.array([.42, .20, .24]))


def film(out, screen, at, seconds, seed=4, px=960, fps=30, level=1):
    from aquarium.service.world.goldfish import World
    from aquarium.service import panes as P
    pane = SK.panes()[screen]
    views = P.as_views(SK.panes())
    w = World(None, seed, views)
    k = [t["screen"] for t in w.scene["tanks"]].index(screen)
    mine = np.flatnonzero(w.tank == k)
    kind_of = np.empty(w.cast.n, object)
    for s in w.cast.species:
        kind_of[w.cast.slots(s["name"])] = s["name"]
    kinds = list(kind_of[mine])
    looks = w.cast.variant[mine]
    fish = {(kd, int(v)): GF.build(kd, int(v), 512) for kd, v in set(zip(kinds, looks))}
    skins = {q: f.skin(level) for q, f in fish.items()}
    still = GP.Still(screen, px, 1, 1.0)
    pic = still.pic
    back = pic * (1 + pic / 6) / (1 + pic)
    glass = float(w.origin[k][2])
    size = (still.size[0], still.size[1])

    def background(size_, t, pane_):
        veil = np.broadcast_to(WATER.water, back.shape).copy()
        return back, veil
    while w.t < at - 1e-6:
        w.step()
    t0 = w.t

    def things(t):
        while w.t < t0 + t - 1e-6:
            w.step()
        st = w.b.state(mine)
        out_ = []
        for j, i in enumerate(mine):
            f = fish[(kinds[j], int(looks[j]))]
            p = f.posed(float(w.L[i]), st["phase"][j], st["amp"][j], st["bend"][j], st["pect"][j], st["pamp"][j], st["k"][j], st["x"][j], level=level)
            Pw = w.b.X[i] + p @ w.b.R[i].T
            Pw[:, 2] = glass + (Pw[:, 2] - glass) / K                             # drawn nearer the glass, as the water shows it
            out_.append((skins[(kinds[j], int(looks[j]))], Pw, w.b.R[i]))
        return out_
    F.film(out, pane, things, 0.0, seconds, background=background, water=WATER, size=size, fps=fps, ss=1)
    print("wrote", out, f"{screen}, {len(mine)} fish, world seconds {t0:.1f} to {w.t:.1f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=("film",))
    ap.add_argument("out")
    ap.add_argument("screen")
    ap.add_argument("at", type=float)
    ap.add_argument("seconds", type=float)
    ap.add_argument("--seed", type=int, default=4)
    ap.add_argument("--px", type=int, default=960)
    ap.add_argument("--fps", type=int, default=30)
    a = ap.parse_args()
    film(a.out, a.screen, a.at, a.seconds, a.seed, a.px, a.fps)


if __name__ == "__main__":
    main()
