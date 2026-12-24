"""What each TV sees of the terrarium in an hour of its own time, counted without drawing (aquarium/tools/encounters.py does the counting; here is what this
view must show, and how an hour is run in pieces so that no one job holds a core for long).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.terrarium_encounters [minutes=20] [--seed=1] [--night=0] [--keep=RUN]
    python -m aquarium.tools.terrarium_encounters table RUN [RUN2 ...]          # the pieces of a run (or of several, side by side) as one table

With --keep the world is put away at the end of a piece (RUN.pkl, with RUN-1.json, RUN-2.json ... beside it) and the next piece with the same RUN goes on from
there; without it, one piece from the beginning. The world is a pure result of its seed and its numbers: change a number, take a new RUN.

"Climbs": claws on something solid and most of its weight still to lift. "Lies with its neck out": hauled out, still, the neck stretched: the film's picture.
"""
from __future__ import annotations

import glob
import json
import os
import pickle
import sys

import numpy as np

from aquarium.service.world import terrarium as Q
from aquarium.service.world import terrarium_turtle as TT
from aquarium.tools import encounters as E


def also(w, seen, tally):
    t, first = w.turtles, w.cast.slots("turtle").start
    under, speed = t.s["under"], np.linalg.norm(t.swim.xi[:, :3], axis=1)
    held = (t.s["state"] == TT.HOLD).sum(1)
    out = t.nerve[:, TT.ASKS.index("out")]
    does = np.array(t.doing)
    for k, (screen, slots) in enumerate(seen.items()):
        here = np.isin(np.arange(t.n) + first, slots)
        side = screen.removesuffix("-screen")
        for name, yes in (("a turtle hauled out", here & (under < .1)), ("one lies with its neck out", here & (does == "lie") & (speed < .004) & (out > .75)),
                          ("one climbs", here & (does == "bask") & (held > 1) & (under > .02) & (under < .98)), ("one swims", here & (under > .8) & (speed > .03)),
                          ("one is half out", here & (under > .1) & (under < .9)), ("two hauled out", [(here & (under < .1)).sum() > 1])):
            tally[f"{side}: {name}"] += bool(np.any(yes))
    if w.boa:
        tally["boa: head up"] += w.boa.does == "looks"
        tally["boa: hangs"] += w.boa.does == "hangs"


def piece(minutes, seed, night, keep):
    box = {}

    def World(_, s, views, night=0.0, **kw):
        path = f"{keep}.pkl" if keep else ""
        w = pickle.load(open(path, "rb")) if path and os.path.exists(path) else Q.World(None, s, views, night, **kw)
        w._forget()
        box["w"] = w
        return w
    out = E.run(World, minutes, seed, night, panes=E.panes_of(E.PN and Q.base.read(Q.VIEW)), also=also, bodies=Q.World.bodies, hidden=Q.SEEN["hidden"])
    w = box["w"]
    out["deepest in, turtles, m (sand, wood, rock, glass, each other)"] = np.round(w.turtles.deepest.max(0), 4).tolist()
    if keep:
        n = len(glob.glob(f"{keep}-*.json")) + 1
        json.dump(out, open(f"{keep}-{n}.json", "w"))
        with open(f"{keep}.pkl.tmp", "wb") as f:
            pickle.dump(w, f)
        os.replace(f"{keep}.pkl.tmp", f"{keep}.pkl")
        print("kept", f"{keep}-{n}.json", "at", round(w.t / 60, 1), "min")
    return out


def together(parts: list[dict]) -> dict:
    """The pieces of one run as one table: shares and rates by their minutes, the longest of the longest."""
    m = np.array([p["minutes"] for p in parts], float)
    share = m / m.sum()

    def one(name, vs):
        if isinstance(vs[0], dict):
            keys = sorted({k for v in vs for k in v})
            return {k: one(name, [v.get(k, [0] * len(next(x[k] for x in vs if k in x)) if isinstance(next(x[k] for x in vs if k in x), list) else 0) for v in vs]) for k in keys}
        if isinstance(vs[0], list):
            return [round(float(np.dot(share, [v[0] for v in vs])), 1), *(max(v[i] for v in vs) for i in range(1, len(vs[0])))] if name != "deepest" else np.max(vs, 0).tolist()
        return max(vs) if name.startswith("longest") else round(float(np.dot(share, vs)), 3)
    out = {**parts[0], "minutes": float(m.sum()), "processor s": sum(p["processor s"] for p in parts)}
    for k in ("per hour", "touched", "also"):
        out[k] = one(k, [p[k] for p in parts])
    out["tv"] = {s: {k: one(k, [p["tv"][s][k] for p in parts]) for k in parts[0]["tv"][s]} for s in parts[0]["tv"]}
    return out


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    o = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    if a and a[0] == "table":
        E.show([together([json.load(open(f)) for f in sorted(glob.glob(f"{r}-*.json"))]) for r in a[1:]], True)
    else:
        E.show([piece(float(a[0]) if a else 20.0, int(o.get("seed", 1)), float(o.get("night", 0)), o.get("keep"))])
