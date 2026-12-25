"""Trials of the penguins' numbers, side by side, without touching the scene's file: the shared counter (encounters.py) through this view's
domes (penguins_encounters.py) on a copy of aquarium/scene/penguins.json with some numbers changed.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_tune MINUTES SEED 'NAME={"swim.near_m": 1.5, "things.window": 2.5}' ...

A key is a path under the species' row (`swim.over_x`), or `things.window` for the weight of each window among what a bird goes to look at.
A name with no changes is the file as it is. Prints, for each trial and TV: a bird in the picture, one close to the glass (1.5 m), two together,
the longest with no bird, passes within 1.3 m an hour, slides past with wings still within 2.4 m an hour, looks in an hour; and the pool's own counts.
"""
from __future__ import annotations

import copy
import json
import sys

from aquarium.service.world import penguins as PW
from aquarium.tools import encounters
from aquarium.tools import penguins_encounters as PE


def changed(scene: dict, edits: dict) -> dict:
    sc = copy.deepcopy(scene)
    row = sc["species"][0]
    for path, v in edits.items():
        if path == "things.window":
            for t in row["things"]:
                if t["at"] == "window":
                    t["weight"] = v
            continue
        *head, last = path.split(".")
        o = row
        for k in head:
            o = o[k]
        o[last] = v
    return sc


def trial(name, edits, minutes, seed):
    sc = changed(PW.base.read("penguins"), edits)
    own = PE.Own()
    r = encounters.run(PW.World, minutes, seed, 0.0, scene=sc, project=PE.project, hidden=PE.hidden, also=own)
    o = own.table(minutes)
    rows = {}
    for s, t in r["tv"].items():
        k = s.removesuffix("-screen")
        rows[k] = {"bird": t["an animal in the picture"], "close": t["one close to the glass"], "two": t["two together"],
                   "empty_s": t.get("longest with no animal s"),
                   "pass1.3/h": o.get(f"times an hour, {k}: passes within 1.3 m"), "still2.4/h": o.get(f"times an hour, {k}: slides past with its wings still, within 2.4 m"),
                   "looks/h": o.get(f"times an hour, {k}: looks in"), "turns/h": o.get(f"times an hour, {k}: turns round in sight")}
    print(f"\n== {name} {json.dumps(edits)}  seed {seed}, {minutes:g} min, {r['processor s']} s of processor", flush=True)
    for k, v in rows.items():
        print(f"   {k:<6} " + "  ".join(f"{a} {b}" for a, b in v.items()), flush=True)
    print(f"   pool   {r['per hour']}", flush=True)
    print(f"   water  {o.get('birds in the water (5, 50, 95 in 100)')}  beating {o.get('of its time under water, beating')}", flush=True)
    return rows


def main():
    minutes, seed = float(sys.argv[1]), int(sys.argv[2])
    for a in sys.argv[3:]:
        name, _, js = a.partition("=")
        trial(name, json.loads(js) if js else {}, minutes, seed)


if __name__ == "__main__":
    main()
