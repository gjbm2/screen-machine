"""Every rise to breathe, measured: how deep it began, how long, how far along, the path's slope and the body's pitch, how much of it beating.
The film's (0:44.9, after the dive): a glide up at a few degrees to the surface, wings out, no beat; ours before 25 Dec was about 40 degrees, quick.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_rise [minutes=6] [--seed=1,2] [--at=120] [--list]

--list prints each rise (bird, the second it began), to film one with penguins_film's `near`.
"""
from __future__ import annotations

import math
import sys

import numpy as np

from aquarium.service import panes as PN
from aquarium.service.world import penguins as PW
from aquarium.service.world import penguins_set as PS
from aquarium.service.world.penguins_steer import UP


def rises(seed, minutes, at=0.0, scene=None):
    sc = scene or PW.base.read("penguins")
    w = PW.World(None, seed, PN.as_views(PS.panes_of(sc)), scene=scene) if scene else PW.World(None, seed, PN.as_views(PS.panes_of(sc)))
    on, out = {}, []
    dt = 1 / 60
    for n in range(int((at + minutes * 60) * 60)):
        w.step()
        if w.t < at:
            continue
        mode, f = w.will.mode, w.reflex.at
        for i in range(w.cast.n):
            if mode[i] == UP:
                v = w.V[i]
                h = math.hypot(v[0], v[2])
                r = on.setdefault(i, {"bird": i, "t": round(w.t, 2), "deep": float(w.top - w.X[i, 1]), "x0": w.X[i].copy(), "slope": [], "pitch": [], "beat": [], "u": []})
                r["slope"].append(math.degrees(math.atan2(v[1], max(h, 1e-6))))
                r["pitch"].append(math.degrees(float(f.pitch[i])))
                r["beat"].append(bool(f.beating[i]))
                r["u"].append(float(np.linalg.norm(v)))
            elif i in on:
                r = on.pop(i)
                d = w.X[i] - r.pop("x0")
                s = np.array(r.pop("slope"))
                out.append({**r, "s": round(len(s) * dt, 2), "run": round(math.hypot(d[0], d[2]), 2), "slope": round(float(np.median(s)), 1),
                            "slope_last": round(float(np.median(s[-max(len(s) // 4, 1):])), 1), "steepest": round(float(s.max()), 1),
                            "pitch": round(float(np.median(r.pop("pitch"))), 1), "beat": round(float(np.mean(r.pop("beat"))), 2), "u": round(float(np.median(r.pop("u"))), 2),
                            "deep": round(r["deep"], 2)})
    return out


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    o = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    minutes = float(a[0]) if a else 6.0
    allr = []
    for s in o.get("seed", "1").split(","):
        r = rises(int(s), minutes, float(o.get("at", 120)))
        allr += r
        if "--list" in sys.argv:
            for q in r:
                print(f"seed {s}: {q}")
    if not allr:
        print("no rises")
        return
    k = lambda key: np.percentile([q[key] for q in allr], [10, 50, 90]).round(2).tolist()      # noqa: E731
    print(f"{len(allr)} rises. 10, 50, 90 in 100: began at depth {k('deep')} m; seconds {k('s')}; run {k('run')} m; path slope {k('slope')} deg "
          f"(its last quarter {k('slope_last')}, steepest {k('steepest')}); pitch {k('pitch')} deg; beating {k('beat')}; speed {k('u')} m/s")


if __name__ == "__main__":
    main()
