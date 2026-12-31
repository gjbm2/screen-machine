"""How the big tank's animals keep off each other and the walls: the measure their steering numbers are tuned by (owner, 23 Dec: nothing
staged; tune numbers with a measuring eval).

    aquarium/tools/bigtank_cpu.sh --sim python -m aquarium.tools.bigtank_meet [--scene FILE] [--seeds 3,5,7] [--minutes 4] [--propel shark]

For each seed it runs the world alone (no devices, no service) and prints:
  - each pair's nearest skin and when, and the count of meetings under 10 cm (a touch is under 2 cm);
  - for each shark on its own body: the share of steps a wall pressed on it and how deep, how far it ranged, its passes of the glass, and
    the share of time it was nearly stopped (a shark that stalls has met something);
and at the end one line of totals. The school is left out of the pairs (it has its own measure, bigtank_school_measure)."""
import argparse
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from aquarium.service.world import bigtank

NEAR, TOUCH = .10, .02


def run(scene, seed, minutes, propel):
    w = bigtank.World(None, seed, scene=scene, **({"propel": propel} if propel else {}))
    big = [(i, a) for i, (a, k) in enumerate(zip(w.animals, w.kind)) if k.get("make") != "school" and hasattr(a, "hull")]
    names = [f"{w.kind[i]['name']}{i}" for i, _ in big]
    sharks = [(n, a) for n, (i, a) in zip(names, big) if getattr(a, "in_water", False) and hasattr(a, "open_way")]
    water = next((x for x in w.waters if hasattr(x, "side")), None)
    worst, meets, last = {}, {}, {}
    wall = {n: np.zeros(6) for n, _ in sharks}                       # glass, sand, surface: steps pressed, then deepest
    more = {n: dict(x=[9, -9], z=[9, -99], passes=0, was="roam", slow=0) for n, _ in sharks}
    steps = int(minutes * 3600)
    for n in range(steps):
        w.step()
        for name, a in sharks:
            m = more[name]
            m["x"], m["z"] = [min(m["x"][0], a.pos[0]), max(m["x"][1], a.pos[0])], [min(m["z"][0], a.pos[2]), max(m["z"][1], a.pos[2])]
            m["passes"] += a.do == "pass" and m["was"] == a.idle
            m["was"], m["slow"] = a.do, m["slow"] + (a.speed < .25)
        if water is not None:
            sw, p = water.swim, water.p
            at = sw.X[p.owner] + np.einsum("eij,ej->ei", sw.R[p.owner], p.r)
            past = np.stack([at[:, 2] + water.side - water.GLASS, water.floor - (at[:, 1] - water.vert), at[:, 1] + water.vert - water.surface], 1)
            order = [s for mine, *_ in water.groups for s in mine]
            for b, s in enumerate(order):
                name = next(nm for nm, a in sharks if a is s)
                deep = past[p.owner == b].max(0)
                wall[name][:3] += deep > 0
                wall[name][3:] = np.maximum(wall[name][3:], deep)
        if n % 6:
            continue
        hulls = {}
        for i in range(len(big)):
            for j in range(i + 1, len(big)):
                a, o = big[i][1], big[j][1]
                if np.linalg.norm(a.pos - o.pos) > 4.5:
                    continue
                for k in (i, j):
                    if k not in hulls:
                        hulls[k] = big[k][1].hull()[:, :3]
                d = float(cKDTree(hulls[i]).query(hulls[j])[0].min())
                key = (names[i], names[j])
                if d < worst.get(key, (9.0, 0))[0]:
                    worst[key] = (d, w.t)
                if d < NEAR and w.t - last.get(key, -9) > 3:
                    meets[key] = meets.get(key, 0) + 1
                if d < NEAR:
                    last[key] = w.t
    print(f"seed {seed}, {minutes:g} min" + (f", propel {propel}" if propel else ""))
    for key, (d, t) in sorted(worst.items(), key=lambda kv: kv[1][0]):
        if d < .5:
            print("   %-22s nearest skin %5.1f cm at %5.1f s%s" % ("-".join(key), 100 * d, t, ("   under 10 cm %d times" % meets[key]) if key in meets else ""))
    for name, _ in sharks:
        m, wl = more[name], wall[name]
        print("   %-11s glass %.2f%% (%d mm)  sand %.2f%% (%d mm)  surface %.2f%% (%d mm)  x %.1f to %.1f  z %.1f to %.1f  passes %d  nearly stopped %.1f%%"
              % (name, *[v for k in range(3) for v in (100 * wl[k] / steps, 1000 * wl[3 + k])], *m["x"], *m["z"], m["passes"], 100 * m["slow"] / steps))
    touches = sum(1 for d, _ in worst.values() if d < TOUCH)
    return dict(meets=sum(meets.values()), touches=touches, wall=sum(float(v[:3].sum()) for v in wall.values()) / max(steps * max(len(sharks), 1), 1),
                passes=sum(m["passes"] for m in more.values()), far=max([max(abs(m["x"][0]), abs(m["x"][1])) for m in more.values()] or [0]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scene", type=Path, default=bigtank.SCENE)
    ap.add_argument("--seeds", default="3,5,7")
    ap.add_argument("--minutes", type=float, default=4.0)
    ap.add_argument("--propel", default="")
    a = ap.parse_args()
    out = [run(a.scene, int(s), a.minutes, a.propel) for s in a.seeds.split(",")]
    print("all seeds: meetings under 10 cm %d, pairs that touched %d, walls pressed %.2f%% of shark-steps, passes of the glass %d, furthest along the tank %.1f m"
          % (sum(o["meets"] for o in out), sum(o["touches"] for o in out), 100 * np.mean([o["wall"] for o in out]), sum(o["passes"] for o in out), max(o["far"] for o in out)))


if __name__ == "__main__":
    main()
