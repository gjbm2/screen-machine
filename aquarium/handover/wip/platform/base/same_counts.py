"""The shared counter (aquarium/tools/encounters.py) beside each finished scene's own, on the same seed and the same minutes: does it say the same?
Also the pattern for a world that is not base.World: `bodies` tells the counter where they are.

    aquarium/tools/builder_cpu.sh python aquarium/handover/wip/platform/base/same_counts.py [kelp] [home-reef] [big-tank] [--minutes=4]
"""
import sys
import time

import numpy as np

from aquarium.service.world.base import Bodies
from aquarium.tools import encounters as E


def names(a):
    return np.array(a, object)


def kelp(minutes):
    from aquarium.service.world import kelp as KW
    from aquarium.tools import kelp_encounters as K
    from aquarium.tools import kelp_motion as KM
    from aquarium.tools.kelp_world_film import sight
    old = K.run(minutes, 1)["tv"]

    def bodies(w):
        return Bodies(np.arange(w.n), names(w.names)[w.kind], w.bodies.X, .5 * w.L, names([w.on.get(i, "") for i in range(w.n)]))
    new = E.run(KW.World, minutes, 1, panes=KM.panes(), bodies=bodies, close=K.CLOSE, sight=sight(KW.load()), meet=K.MEET, crowd=K.SMALL)["tv"]
    rows = {"an animal in the picture": "an animal in the picture", "one that is not of the shoal": "one that is not of the crowd", "two kinds in the picture": "two kinds",
            "longest with no animal s": "longest with no animal s", "longest with only the shoal s": "longest with only the crowd, or none s", "share of time by kind": "share of the time, by kind",
            "visits per hour, and seconds each (middle, longest)": "visits per hour, and seconds each (middle, longest)", "close visits per 10 min": "close visits per 10 min"}
    return old, new, rows


def home_reef(minutes):
    from aquarium.service.world import home_reef as H
    from aquarium.tools import home_reef_encounters as O
    squash = float(H.read()["physics"]["squash"])
    r = O.run(minutes, 1)
    old = dict(zip(H.windows(), r["tv"].values()))

    def bodies(w):
        A = w.animals()
        return Bodies(np.array([a["slot"] for a in A]), names([a["kind"] for a in A]), np.array([a["pos"] for a in A]), np.array([a["length"] / 2 for a in A]), names([a["do"] for a in A]))

    def hidden(w, eye, X):
        ix = np.flatnonzero(w.sol_kind <= H.CORAL)
        c, rad = O.drawn(w.sol_c[ix], squash), w.sol_r[ix] / [1, 1, squash]
        return E.behind(eye, O.drawn(X, squash), c, rad)
    new = E.run(H.World, minutes, 1, panes=H.windows(), bodies=bodies, hidden=hidden, close=O.CLOSE, squash=squash)["tv"]
    return old, new, {"something in sight": "an animal in the picture", "something close to the glass": "one close to the glass", "animals in sight, mean": "in the picture, middle and most",
                      "in sight, share by animal": "share of the time, by kind"}


def big_tank(minutes):
    from aquarium.service.world import bigtank as B
    from aquarium.tools import bigtank_encounters as O
    old = O.run(minutes, 1)["tv"]
    panes = {s: p for s, p in E.panes_of({"eye": dict(zip(("back", "drop"), B.eye()))}).items()}

    def bodies(w):
        n = len(w.animals)
        return Bodies(np.arange(n), names([s["name"] for s in w.kind]), np.array([a.pos for a in w.animals]), np.array([.5 * a.span for a in w.animals]),
                      names([a.do if a.do != a.idle else "" for a in w.animals]))
    new = E.run(B.World, minutes, 1, panes=panes, bodies=bodies, close=O.CLOSE)["tv"]
    return old, new, {"something in the picture": "an animal in the picture", "something close": "one close to the glass", "two or more": "two or more", "longest empty s": "longest with no animal s",
                      "share by animal": "share of the time, by kind", "close visits per 10 min": "close visits per 10 min"}


if __name__ == "__main__":
    minutes = float(next((x[10:] for x in sys.argv if x.startswith("--minutes=")), 4))
    for name in [x for x in sys.argv[1:] if not x.startswith("--")] or ["kelp", "home-reef", "big-tank"]:
        began = time.thread_time()
        old, new, rows = {"kelp": kelp, "home-reef": home_reef, "big-tank": big_tank}[name](minutes)
        print(f"\n{name}, {minutes:g} minutes, seed 1 ({time.thread_time() - began:.0f} s of processor)")
        for s, a in old.items():
            b = new[s]
            print(f" {s}")
            for was, now in rows.items():
                print(f"   {was:<52} own: {a[was]}\n   {'':<52} shared: {b[now]}")
