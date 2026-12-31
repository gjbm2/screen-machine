"""What the penguins' windows show, counted: the shared counter (encounters.py) with this view's domes, its rocks, and its own list of what must be seen.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_encounters [minutes=20] [--seed=1,2,3] [--night=0] [--md] [--json=OUT.json]

An hour is three seeds of twenty minutes: each is under ten minutes of processor, and three pools say more than one. The numbers in
aquarium/scene/penguins.json are tuned until these counts are what a viewer should get. Nothing in the world schedules any of them.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict

import numpy as np

from aquarium.service.world import penguins as PW
from aquarium.service.world import penguins_set as PS
from aquarium.service.world import penguins_steer as ST
from aquarium.tools import encounters

_glass: dict = {}


def glass(pane) -> PS.Glass:
    key = tuple(np.round(np.asarray(pane["ll"], float), 4))
    if key not in _glass:
        _glass[key] = PS.Glass(pane, PW.base.read("penguins")["window"])
    return _glass[key]


def project(X, pane):
    g = glass(pane)
    if not len(X):
        return np.zeros(0), np.zeros(0), np.zeros(0)
    at, far, ok = g.on_tv(X)
    return np.where(ok, at[:, 0], -99.0), np.where(ok, at[:, 1], -99.0), np.where(ok, far, -1.0)


def hidden(world, eye, X):
    return encounters.behind(eye, np.asarray(X, float), np.array([c for c, _ in world.pool.rocks]), np.array([r for _, r in world.pool.rocks])) if len(X) else np.zeros(0, bool)


class Own:
    """This view's own list, twice a second for each TV: shares of the time, and visits."""

    def __init__(self):
        self.share, self.many, self.n, self.was, self.runs = defaultdict(int), defaultdict(int), 0, defaultdict(set), defaultdict(list)
        self.pace, self.beat, self.wet = [], [], []

    def __call__(self, w, seen, tally):
        self.n += 1
        self.wet.append(len(w.who))
        mode, f = w.will.mode, w.reflex.at
        u = np.linalg.norm(w.V, axis=1)
        under = (mode == ST.UNDER) | (mode == ST.UP) | (mode == ST.LEAP)
        self.pace += u[mode == ST.UNDER].tolist()
        self.beat += f.beating[mode == ST.UNDER].tolist()
        self.share["any: 6 or more in the water"] += len(w.who) >= 6
        self.share["any: 12 or more in the water"] += len(w.who) >= 12
        air = w.air.points()[1]
        for s, slots in seen.items():
            s = s.removesuffix("-screen")
            g = w.glass[s + "-screen"]
            slots = np.asarray(slots, int)
            here = np.zeros(w.cast.n, bool)
            here[slots] = True
            d = np.linalg.norm(w.X - g.gc, axis=1)
            for name, yes in (("a bird afloat", here & (mode == ST.FLOAT)), ("a bird under water", here & under), ("a bird 25 cm long or more", here & (d < 2.4)),
                              ("one under water, that near", here & under & (d < 2.4)), ("two or more under water", None), ("a trail of air", None)):
                if name == "two or more under water":
                    self.share[f"{s}: {name}"] += (here & under).sum() > 1
                elif name == "a trail of air":
                    ok = False
                    if len(air):
                        P = air[:, ::6][air[:, 1::6, 1] > 2]
                        if len(P):
                            ok = g.on_tv(np.stack([P[:, 1], P[:, 2], -P[:, 0]], 1) / 100)[2].sum() > 3
                    self.share[f"{s}: {name}"] += bool(ok)
                else:
                    self.share[f"{s}: {name}"] += bool(yes.any())
            now = {"passes under water within 2.4 m": here & under & (d < 2.4), "passes within 1.3 m": here & under & (d < 1.3), "plunges in sight": here & (w.t - w.leapt < 2.5),
                   "slides past with its wings still, within 2.4 m": here & (mode == ST.UNDER) & (d < 2.4) & ~f.beating, "looks in": here & np.array([o == "look_in" for o in w.life.on]) & (d < 1.7),
                   "turns round in sight": here & w.will.hard & (d < 4)}
            for name, yes in now.items():
                ids = set(np.flatnonzero(yes).tolist())
                self.many[f"{s}: {name}"] += len(ids - self.was[s, name])
                self.was[s, name] = ids

    def table(self, minutes):
        out = {f"share of the time, {k}": round(v / max(self.n, 1), 3) for k, v in sorted(self.share.items())}
        out |= {f"times an hour, {k}": round(v * 60 / minutes, 1) for k, v in sorted(self.many.items())}
        a = np.array(self.wet, float)
        k = max(round(len(a) / max(minutes / 2, 1)), 1)                     # every two minutes
        out["birds in the water, two minutes by two"] = [round(float(a[q:q + k].mean())) for q in range(0, len(a), k)]
        out["birds in the water (5, 50, 95 in 100)"] = np.percentile(a, [5, 50, 95]).round().astype(int).tolist()
        if self.pace:
            out |= {"speed under water, m/s (5, 50, 95 in 100)": np.percentile(self.pace, [5, 50, 95]).round(2).tolist(), "of its time under water, beating": round(float(np.mean(self.beat)), 3)}
        return out


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    o = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    minutes = float(a[0]) if a else 20.0
    got = []
    for s in o.get("seed", "1").split(","):
        own = Own()
        r = encounters.run(PW.World, minutes, int(s), float(o.get("night", 0)), project=project, hidden=hidden, also=own)
        r["own"] = own.table(minutes)
        got.append(r)
    encounters.show(got, "--md" in sys.argv)
    print()
    for k in got[0]["own"]:
        v = [r["own"].get(k) for r in got]
        print(f"| {k} | " + " | ".join(str(q) for q in v) + " |")
    if "json" in o:
        json.dump(got, open(o["json"], "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
