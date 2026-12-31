"""What the big tank shows, measured: run its world for a while and count what each TV would have seen. Nothing in the world schedules these;
this is how the scene file's numbers (aquarium/scene/big-tank.json) are judged and tuned.

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_encounters [minutes=20] [seed=1] [--touch] [--scene=PATH]

Per TV: how much of the time something is in the picture, how much of it something is close (within `CLOSE` m of the glass: life size), the longest
stretch with nothing, how often two are in the picture together, and the visits to the glass by kind. `--touch` also measures true outlines
(slower): the nearest any two came, and to the glass. With a school in the scene (`make: "school"`), its fish are counted too: how much of
the time any is in the picture, five or more, any close, how many at the middle, and the emptiness counts them. `--scene`: another scene file
(a trial row before it goes into the scene's own).
"""
from __future__ import annotations

import sys
from collections import Counter

import numpy as np

from aquarium.service.world import bigtank as B
from aquarium.tools import bigtank_tank as T

CLOSE = 3.0                                   # metres from the glass: nearer than this an animal is about life size on the TV
TALL = .93                                    # the TV's picture, metres (deployments' room record has it; bigtank_tank gives only the width)


def seen(pos, half, pane):
    """Is any of it in this TV's picture: its middle, widened by half its size, through the eye."""
    eye, mid, w = pane["eye"], pane["mid"], pane["width"]
    k = eye[2] / (eye[2] - pos[2])                                 # where the line from the eye to it meets the glass
    x, y = eye[0] + (pos[0] - eye[0]) * k, eye[1] + (pos[1] - eye[1]) * k
    return abs(x - mid[0]) < w / 2 + half * k and abs(y - mid[1]) < TALL / 2 + .4 * half * k


def fish_seen(school, pane):
    """Which of a school's fish are in this TV's picture: `seen`, for all of them at once."""
    eye, mid, w = pane["eye"], pane["mid"], pane["width"]
    k = eye[2] / (eye[2] - school.pos[:, 2])
    x, y = eye[0] + (school.pos[:, 0] - eye[0]) * k, eye[1] + (school.pos[:, 1] - eye[1]) * k
    return (np.abs(x - mid[0]) < w / 2 + .5 * school.len * k) & (np.abs(y - mid[1]) < TALL / 2 + .2 * school.len * k)


def run(minutes=20.0, seed=1, touch=False, scene=None):
    panes, _ = T.panes()
    tv = {n: p for n, p in panes.items() if abs(p["width"] - 1.65) < .2} or panes          # the drawing room's two; else whatever there is
    views = [{"ll": [p["mid"][0] - p["width"] / 2, -TALL / 2, 0], "lr": [p["mid"][0] + p["width"] / 2, -TALL / 2, 0],
              "ul": [p["mid"][0] - p["width"] / 2, TALL / 2, 0]} for p in tv.values()]
    w = B.World(None, seed, views, **({"scene": scene} if scene else {}))
    schools = [s for _, s in getattr(w, "schools", [])]
    names = [f"{s['name']}{k}" for s, k in zip(w.kind, w.place)]
    stat = {n: {"any": 0, "close": 0, "two": 0, "empty": 0, "longest": 0, "who": Counter(), "near": Counter(),
                "fish": 0, "five": 0, "fish close": 0, "counts": [], "all": 0, "void": 0, "longest void": 0} for n in tv}
    was = {n: set() for n in tv}
    ticks, gap, glass = 0, (9.0, None), -9.0
    if touch:
        from scipy.spatial import cKDTree
    for n in range(int(minutes * 3600)):
        w.step()
        if n % 30:
            continue
        ticks += 1
        for name, p in tv.items():
            s = stat[name]
            inside = {i for i, a in enumerate(w.animals) if seen(a.pos, .5 * a.span, p)}
            close = {i for i in inside if w.animals[i].pos[2] > -CLOSE}
            s["any"] += bool(inside)
            s["close"] += bool(close)
            s["two"] += len(inside) > 1
            s["empty"] = 0 if inside else s["empty"] + 1
            s["longest"] = max(s["longest"], s["empty"])
            for i in inside:
                s["who"][names[i]] += 1
            if schools:
                fish = [fish_seen(sc, p) for sc in schools]
                count = sum(int(f.sum()) for f in fish)
                s["fish"] += count > 0
                s["five"] += count >= 5
                s["fish close"] += any((sc.pos[f, 2] > -CLOSE).any() for sc, f in zip(schools, fish))
                s["counts"].append(count)
                s["all"] += bool(inside) or count > 0
                s["void"] = 0 if inside or count else s["void"] + 1
                s["longest void"] = max(s["longest void"], s["void"])
            for i in close - was[name]:                            # a new visit close to the glass
                s["near"][w.kind[i]["name"] + ("" if w.animals[i].do == w.animals[i].idle else ":" + w.animals[i].do)] += 1
            was[name] = close
        if touch and n % 15 == 0:
            H = [a.hull()[:, :3] for a in w.animals]
            glass = max(glass, max(h[:, 2].max() for h in H))
            for i in range(len(H)):
                for j in range(i + 1, len(H)):
                    if np.linalg.norm(w.animals[i].pos - w.animals[j].pos) < 4.5:
                        d = cKDTree(H[i]).query(H[j])[0].min()
                        if d < gap[0]:
                            gap = (round(float(d), 2), (names[i], w.animals[i].do, names[j], w.animals[j].do, round(w.t)))
    out = {"minutes": minutes, "seed": seed, "urges": Counter(e for _, e, _ in w.history), "tv": {}}
    for name, s in stat.items():
        out["tv"][name] = {"something in the picture": s["any"] / ticks, "something close": s["close"] / ticks, "two or more": s["two"] / ticks,
                           "longest empty s": s["longest"] / 2, "close visits per 10 min": {k: round(v / minutes * 10, 1) for k, v in sorted(s["near"].items())},
                           "share by animal": {k: round(v / ticks, 2) for k, v in sorted(s["who"].items())}}
        if schools:
            out["tv"][name]["school"] = {"a fish in the picture": s["fish"] / ticks, "five or more": s["five"] / ticks, "a fish close": s["fish close"] / ticks,
                                         "fish in the picture, middle": float(np.median(s["counts"])), "most": int(max(s["counts"])),
                                         "anything in the picture": s["all"] / ticks, "longest with nothing at all s": s["longest void"] / 2}
    if schools:
        out["schools"] = [sc.report() for sc in schools]
    if touch:
        out["nearest two came"], out["nearest to the glass"] = gap, round(float(-glass), 2)
    return out


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    scene = next((x.split("=", 1)[1] for x in sys.argv[1:] if x.startswith("--scene=")), None)
    r = run(float(a[0]) if a else 20.0, int(a[1]) if len(a) > 1 else 1, "--touch" in sys.argv, scene)
    print(f"{r['minutes']:g} minutes, seed {r['seed']}; urges acted on: {dict(r['urges'])}")
    for name, t in r["tv"].items():
        print(f"{name}: in the picture {t['something in the picture']:.0%}, close {t['something close']:.0%}, two or more {t['two or more']:.0%}, "
              f"longest empty {t['longest empty s']:.0f} s")
        print(f"   close visits per 10 min: {t['close visits per 10 min']}")
        print(f"   share of time by animal: {t['share by animal']}")
        if "school" in t:
            f = t["school"]
            print(f"   school: a fish in the picture {f['a fish in the picture']:.0%}, five or more {f['five or more']:.0%}, a fish close {f['a fish close']:.0%}, "
                  f"fish in the picture at the middle {f['fish in the picture, middle']:.0f} (most {f['most']}); anything at all {f['anything in the picture']:.0%}, "
                  f"longest with nothing at all {f['longest with nothing at all s']:.0f} s")
    for sc in r.get("schools", []):
        print(f"school: {sc}")
    if "nearest two came" in r:
        print(f"nearest two came: {r['nearest two came']}; nearest to the glass: {r['nearest to the glass']} m")


if __name__ == "__main__":
    main()
