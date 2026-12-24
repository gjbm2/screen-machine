"""What the kelp forest shows, measured: run its world for a while without drawing and count what each TV would have seen. Nothing in the
world schedules any of it and no animal knows where the TVs are: this is how the numbers in aquarium/scene/kelp.json are judged and tuned
(the numbers, never the outcome).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_encounters [minutes=60] [seed=1] [--scene=PATH] [--night=0.0] [--md]

Twice a second, for each TV (the room's real panes at life size, the room's own eye): which animals are in the picture (on the glass through
the eye, and within the water's sight: aquarium/scene/kelp.json `water.sight` and `seen`, 7.7 m of water), which are close (within CLOSE m
of the glass: about life size), which two of different kinds are together (skins within MEET m), and the things the view's note says must be
seen (aquarium/handover/kelp.md): a fish gliding through, passing in front of a plant or behind it; the garibaldi on its rock and its
charges; the shark's passes and how long it is out of sight between the TVs; the seal now and then. Plants and rock hiding an animal are
not reckoned with: an animal behind a column counts as in the picture.
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict

import numpy as np

from aquarium.service import panes as room
from aquarium.service.world import kelp as KW
from aquarium.service.world import kelp_body as KB
from aquarium.tools import kelp_motion as KM
from aquarium.tools import scene_film as F
from aquarium.tools.kelp_world_film import seen, sight

CLOSE = 2.5                   # metres behind the glass: nearer than this an animal is about life size (the layout's "near")
MEET = 0.6                    # metres between two skins of different kinds that counts as a meeting
GLIDE = 0.5                   # lengths a second through the water: faster than this a fish is going somewhere
SMALL = ("blacksmith",)       # the shoal: counted apart, or it would hide everything else


def on_glass(P, pane):
    """Where points fall on a pane's glass through its eye: (x from its left edge, metres behind the glass)."""
    eye, ll, right, up, out, width, height, glass = F.frame(pane)
    rel = eye - P
    k = rel @ out
    hit = eye - rel * (glass / np.maximum(k, 1e-3))[:, None] - ll
    return hit @ right, k - glass


def run(minutes=60.0, seed=1, scene=None, night=0.0):
    ps = KM.panes()
    w = KW.World(None, seed, room.as_views(ps), night=night, scene=scene)
    far = sight(w.scene)
    b, names, kind, L = w.bodies, w.names, w.kind, w.L
    small = np.isin(kind, [names.index(n) for n in SMALL if n in names])
    stat = {s: defaultdict(float) for s in KM.SCREENS}
    cnt = {s: Counter() for s in KM.SCREENS}
    fish = {s: defaultdict(list) for s in KM.SCREENS}
    was = {s: {"close": set(), "meet": set(), "glide": {}, "in": set(), "side": {}} for s in KM.SCREENS}
    stay = {s: defaultdict(list) for s in KM.SCREENS}                              # how long each visit of a big animal lasts
    since = {s: {} for s in KM.SCREENS}
    cols = w.geo["cols"]
    left_at, hidden = {}, []                                                       # the shark between the TVs
    ticks = 0
    for n in range(int(minutes * 3600)):
        w.step()
        if n % 30:
            continue
        ticks += 1
        X = b.X
        moving = np.linalg.norm(b.xi[:, :3] - b.vel, axis=1) / L > GLIDE
        b.waters(w.t + w.sea0)
        for s in KM.SCREENS:
            p, st, c, ws = ps[s], stat[s], cnt[s], was[s]
            inside = seen(X, .5 * L, p, far)
            big = inside & ~small
            ids = set(np.flatnonzero(big).tolist())
            close = set(np.flatnonzero(inside & (X[:, 2] > -CLOSE)).tolist())
            st["any"] += bool(inside.any())
            st["other than the shoal"] += bool(ids)
            st["close"] += bool(close)
            st["two kinds"] += len({kind[i] for i in np.flatnonzero(inside)}) > 1
            st["empty"] = 0 if inside.any() else st["empty"] + 1
            st["longest empty"] = max(st["longest empty"], st["empty"])
            st["bare"] = 0 if ids else st["bare"] + 1
            st["longest bare"] = max(st["longest bare"], st["bare"])
            for k, name in enumerate(names):
                fish[s][name].append(int((inside & (kind == k)).sum()))
            for i in close - ws["close"]:
                c["close visit: " + names[kind[i]]] += 1
            ws["close"] = close
            # two of different kinds together, in the picture
            meet = set()
            idl = sorted(ids)
            for a in range(len(idl)):
                for q in range(a + 1, len(idl)):
                    i, j = idl[a], idl[q]
                    if kind[i] != kind[j] and np.linalg.norm(X[i] - X[j]) - .5 * (L[i] + L[j]) < MEET:
                        meet.add((i, j))
            for i in idl:                                                          # and any of them with the shoal's fish round it
                if kind[i] != 0 and small.any() and (np.linalg.norm(X[small & inside] - X[i], axis=1) - .5 * L[i] < MEET).any():
                    meet.add((i, -1))
            st["meeting"] += bool(meet)
            for m in meet - ws["meet"]:
                c["meetings"] += 1
            ws["meet"] = meet
            # a fish going somewhere through the picture; passing in front of a plant or behind it
            x, deep = on_glass(X, p)
            for i in idl:
                if moving[i]:
                    ws["glide"][i] = ws["glide"].get(i, 0) + 1
                    if ws["glide"][i] == 4:                                        # two seconds of it
                        c["glides: " + names[kind[i]]] += 1
                else:
                    ws["glide"].pop(i, None)
                for j in np.flatnonzero((cols[:, 1] > -far) & (cols[:, 2] < X[i, 1]) & (cols[:, 3] > X[i, 1])):
                    ax, az = KB._axis(j, X[i, 1], cols, b.sway, w.geo["table"])
                    cx, cd = on_glass(np.array([[ax, X[i, 1], az]]), p)
                    if not 0 < cx[0] < p["width"]:
                        continue
                    side = x[i] > cx[0]
                    if ws["side"].get((i, j), side) != side:
                        c["passes in front of a plant" if deep[i] < cd[0] else "passes behind a plant"] += 1
                    ws["side"][(i, j)] = side
            for key in [k for k in ws["side"] if k[0] not in ids]:
                del ws["side"][key]
            for i in [i for i in ws["glide"] if i not in ids]:
                del ws["glide"][i]
            # the big animals' visits, and what is going on
            for name in ("shark", "seal", "garibaldi"):
                if name not in names:
                    continue
                for i in np.flatnonzero(kind == names.index(name)):
                    if i in ids and i not in since[s]:
                        since[s][i] = w.t
                    elif i not in ids and i in since[s]:
                        stay[s][name].append(w.t - since[s].pop(i))
            for i, do in w.on.items():
                if i in ids and (i, do) not in ws["in"]:
                    c[f"seen: {names[kind[i]]} {do}"] += 1
            ws["in"] = {(i, do) for i, do in w.on.items() if i in ids}
        if "shark" in names:                                                       # out of one TV and into the other
            i = int(np.flatnonzero(kind == names.index("shark"))[0])
            now = [s for s in KM.SCREENS if i in since[s]]
            if now:
                if left_at and left_at[0] != now[0] and w.t - left_at[1] < 40:
                    hidden.append(w.t - left_at[1])
                left_at = (now[0], w.t)
    out = {"minutes": minutes, "seed": seed, "night": night, "animals": w.n, "urges": Counter(e for _, e, _ in w.history), "touched": w.touched(), "tv": {}}
    for s in KM.SCREENS:
        st, c = stat[s], cnt[s]
        per10, hour = 10 / minutes, 60 / minutes
        t = {"an animal in the picture": st["any"] / ticks, "one that is not of the shoal": st["other than the shoal"] / ticks, "one close to the glass": st["close"] / ticks,
             "two kinds in the picture": st["two kinds"] / ticks, "two of different kinds together": st["meeting"] / ticks,
             "meetings begun per 10 min": c["meetings"] * per10, "longest with no animal s": st["longest empty"] / 2,
             "longest with only the shoal s": st["longest bare"] / 2,
             "in the picture at the middle moment": {k: float(np.median(v)) for k, v in fish[s].items()}, "most at once": {k: int(max(v)) for k, v in fish[s].items()},
             "share of time by kind": {k: round(float((np.array(v) > 0).mean()), 3) for k, v in fish[s].items()},
             "glides through per 10 min": {k[8:]: round(v * per10, 1) for k, v in sorted(c.items()) if k.startswith("glides: ")},
             "passes in front of a plant per 10 min": round(c["passes in front of a plant"] * per10, 1), "passes behind a plant per 10 min": round(c["passes behind a plant"] * per10, 1),
             "close visits per 10 min": {k[13:]: round(v * per10, 1) for k, v in sorted(c.items()) if k.startswith("close visit: ")},
             "seen per hour": {k[6:]: round(v * hour, 1) for k, v in sorted(c.items()) if k.startswith("seen: ")},
             "visits per hour, and seconds each (middle, longest)": {k: (round(len(v) * hour, 1), round(float(np.median(v)), 1), round(float(max(v)), 1)) for k, v in stay[s].items() if v}}
        out["tv"][s] = t
    out["shark out of sight between the TVs s"] = [round(v, 1) for v in hidden]
    return out


def show(r, md=False):
    print(f"{r['minutes']:g} minutes of the world, seed {r['seed']}, night {r['night']:g}, {r['animals']} animals")
    print(f"urges acted on: {dict(r['urges'])}")
    print(f"the last resort felt, per animal-minute: {r['touched']}")
    tv = r["tv"]
    names = list(tv)
    keys = ["an animal in the picture", "one that is not of the shoal", "one close to the glass", "two kinds in the picture", "two of different kinds together"]
    rows = [(k, [f"{tv[s][k]:.0%}" for s in names]) for k in keys]
    rows += [(k, [f"{tv[s][k]:.1f}" if isinstance(tv[s][k], float) else str(tv[s][k]) for s in names]) for k in
             ("meetings begun per 10 min", "longest with no animal s", "longest with only the shoal s", "passes in front of a plant per 10 min", "passes behind a plant per 10 min")]
    rows += [(k, [", ".join(f"{a} {b}" for a, b in tv[s][k].items() if b) or "none" for s in names]) for k in
             ("in the picture at the middle moment", "most at once", "share of time by kind", "glides through per 10 min", "close visits per 10 min", "seen per hour",
              "visits per hour, and seconds each (middle, longest)")]
    if md:
        print("| | Left TV (south) | Right TV (north) |\n|---|---|---|")
        for k, v in rows:
            print(f"| {k} | {v[0]} | {v[1]} |")
    else:
        for k, v in rows:
            print(f"  {k:<52} {names[0]}: {v[0]}\n  {'':<52} {names[1]}: {v[1]}")
    print(f"the shark out of one TV and into the other, seconds out of sight: {r['shark out of sight between the TVs s']}")


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    show(run(float(a[0]) if a else 60.0, int(a[1]) if len(a) > 1 else 1, opt.get("scene"), float(opt.get("night", 0.0))), "--md" in sys.argv)


if __name__ == "__main__":
    main()
