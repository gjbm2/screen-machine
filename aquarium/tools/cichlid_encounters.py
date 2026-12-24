"""What each TV would see of the cichlid tanks in an hour, without drawing: the shared counter (aquarium/tools/encounters.py) with this view's own list of
what must be seen (aquarium/handover/cichlid.md). Nothing in the world schedules any of it; this is how the numbers in aquarium/scene/cichlid.json are judged.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.cichlid_encounters piece OUT.json [minutes=15] [--seed=1] [--night=0] [--scene=PATH]
    python -m aquarium.tools.cichlid_encounters table A.json B.json ...            pieces of equal length put together (four of 15 minutes: an hour)

An hour is done in pieces because no job may hold a processor slot for more than about ten minutes; each piece is another seed, so the hour also says how
much one tank's day differs from another's. A fish behind a stone is not counted as seen.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict

import numpy as np

from aquarium.service.world import cichlid as C
from aquarium.service.world import solids as SO
from aquarium.tools import encounters as E

YELLOW = ("lab", "red", "orange")


class Must:
    """This view's own counts, twice a second. Shares of the time a TV shows a thing; how long it goes without; and figures over all the fish."""

    def __init__(self):
        self.looks, self.share, self.run, self.longest, self.all, self.was, self.pitch, self.bouts = 0, Counter(), Counter(), Counter(), defaultdict(list), None, [], Counter()
        self.last, self.gap, self.square, self.going = {}, [], [], []

    def __call__(self, w, seen, tally):
        self.looks += 1
        life, b, L = w.life, w.b, w.L
        speed = np.linalg.norm(b.vel, axis=1) / L
        nose = np.degrees(np.arcsin(np.clip(b.fwd[:, 1], -1, 1)))
        gap, _, kind, _ = SO.nearest_many(np.ascontiguousarray(b.X), w.tank, w.S)
        rock = SO.nearest_many(np.ascontiguousarray(b.X), w.tank, w.S)[0] < .10
        doing, yellow = w.doing(), np.isin([w.cast.species[k]["name"] for k in w.cast.kind], YELLOW)
        word = np.array([doing.get(i, "") for i in range(w.cast.n)])
        bites = word == "grazes"
        self.pitch += nose[bites].tolist()
        self.going += np.abs(nose[~bites & (speed > .35)]).tolist()
        if bites.any():                                                      # the mouth's gap from what it bites, and the body's angle to that face (90: straight out from it)
            g, n, _, _ = SO.nearest_many(np.ascontiguousarray(b.lines()[bites, 0]), w.tank[bites], w.S)
            self.gap += (1000 * g).tolist()
            self.square += np.degrees(np.arcsin(np.clip(-(b.fwd[bites] * n).sum(1), -1, 1))).tolist()
        self.all["still"].append(float((speed < .35).mean()))
        self.all["within 10 cm of something"].append(float(rock.mean()))
        self.all["mouth on a stone"].append(float(bites.mean()))
        self.all["over 1.5 lengths a second"].append(float((speed > 1.5).mean()))
        out = np.array([g is not None and np.hypot(*(w.b.X[i] - g[0])[[0, 2]]) > g[1] + .15 for i, g in enumerate(life.ground)])
        self.all["ground holders off their ground"].append(float(out.mean()))
        for s, ids in seen.items():
            v = np.zeros(w.cast.n, bool)
            v[ids] = True
            for name, yes in (("20 fish or more", v.sum() >= 20), ("10 fish or more", v.sum() >= 10), ("a yellow or orange one going through open water", (v & yellow & ~rock & (speed > .35)).any()),
                              ("one with its mouth on a stone", (v & bites).any()), ("... and its nose 40 degrees down or more", (v & bites & (nose < -40)).any()),
                              ("one hanging still by a stone", (v & rock & (speed < .35)).any()), ("half of them still", v.any() and (speed[v] < .35).mean() >= .5),
                              ("a chase, a flight or a dart", (v & np.isin(word, ("sees off", "flees", "darts"))).any()), ("a show of fins", (v & (word == "shows")).any()),
                              ("one giving way", (v & (word == "gives way")).any()), ("a quarrel of any kind", (v & np.isin(word, ("sees off", "flees", "shows", "gives way"))).any())):
                self.share[s, name] += bool(yes)
                self.run[s, name] = 0 if yes else self.run[s, name] + 1
                self.longest[s, name] = max(self.longest[s, name], self.run[s, name])

    def result(self, minutes, w_counts, n):
        three = lambda v: np.percentile(v, [10, 50, 90]).round(1).tolist() if len(v) else None      # noqa: E731
        q = three(self.pitch)
        out = {"all": {k: round(float(np.mean(v)), 3) for k, v in self.all.items()}, "nose while biting, degrees (10, 50, 90%)": q,
               "grazing": {"mouth to stone, mm": three(self.gap), "body to the face, degrees": three(self.square)}, "tipped over 20 degrees while going": round(float(np.mean(np.array(self.going) > 20)), 3),
               "tv": {}, "per fish in ten minutes": {k: round(v / n / minutes * 10, 2) for k, v in sorted(w_counts.items())}}
        for s, name in self.share:
            out["tv"].setdefault(s, {})[name] = [round(self.share[s, name] / self.looks, 3), self.longest[s, name] / 2]
        return out


def piece(path, minutes=15.0, seed=1, night=0.0, scene=None):
    must, made = Must(), []

    def make(*a, **k):                                                       # the counter makes its world itself: keep hold of it for its counts
        made.append(C.World(*a, **k))
        return made[-1]
    from aquarium.tools import cichlid_sketch as S
    p = S.panes()
    got = E.run(make, minutes, seed, night, C.read(scene) if scene else None, panes={s: p[s] for s in ("south-screen", "north-screen")}, hidden=C.hidden, also=must)
    w = made[0]
    got["must"] = must.result(minutes, w.counts, w.cast.n)
    got["spent"] = w.life.spent()
    json.dump(got, open(path, "w"), indent=1)
    print(path, f"{got['processor s']} s of processor")


def table(paths):
    r = [json.load(open(p)) for p in paths]
    mean = lambda v: float(np.mean(v))                                       # noqa: E731
    print(f"{sum(x['minutes'] for x in r):g} minutes in {len(r)} pieces (seeds {[x['seed'] for x in r]}), night {r[0]['night']:g}, {r[0]['animals']} fish")
    print("\n| What | Left TV | longest without, s | Right TV | longest without, s |\n|---|---|---|---|---|")
    tv = lambda x, s: x["must"]["tv"][s]                                     # noqa: E731
    for name in tv(r[0], "south-screen"):
        print(f"| {name} | " + " | ".join(f"{mean([tv(x, s)[name][0] for x in r]):.0%} | {max(tv(x, s)[name][1] for x in r):.0f}" for s in ("south-screen", "north-screen")) + " |")
    for name in ("one close to the glass", "two together", "one going somewhere"):
        print(f"| {name} | " + " | ".join(f"{mean([x['tv'][s][name] for x in r]):.0%} | " for s in ("south-screen", "north-screen")) + " |")
    for name in ("longest with no animal s", "longest with nothing going anywhere s"):
        print(f"| {name} | " + " | ".join(f"{max(x['tv'][s][name] for x in r):.0f} | " for s in ("south-screen", "north-screen")) + " |")
    print("| in the picture, middle and most | " + " | ".join(f"{mean([x['tv'][s]['in the picture, middle and most'][0] for x in r]):.0f}, {max(x['tv'][s]['in the picture, middle and most'][1] for x in r)} | " for s in ("south-screen", "north-screen")) + " |")
    print("\nAll the fish:", {k: round(mean([x["must"]["all"][k] for x in r]), 3) for k in r[0]["must"]["all"]})
    print("Nose while biting (10, 50, 90%):", [x["must"]["nose while biting, degrees (10, 50, 90%)"] for x in r])
    print("Grazing (10, 50, 90%):", r[0]["must"].get("grazing"), " tipped over 20 degrees while going:", [x["must"].get("tipped over 20 degrees while going") for x in r])
    keys = sorted({k for x in r for k in x["must"]["per fish in ten minutes"]})
    print("Per fish in ten minutes:", {k: round(mean([x["must"]["per fish in ten minutes"].get(k, 0) for x in r]), 2) for k in keys})
    print("Seen doing, an hour:", {s.split("-")[0]: {k: round(mean([x["tv"][s]["seen doing, per hour"].get(k, 0) for x in r])) for k in sorted({k for x in r for k in x["tv"][s]["seen doing, per hour"]})} for s in ("south-screen", "north-screen")})
    print("Touches per fish a minute:", [x["touched"] for x in r])
    print("Time in each:", {k: {q: round(mean([x["spent"][k].get(q, 0) for x in r]), 2) for q in r[0]["spent"][k]} for k in r[0]["spent"]})


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    o = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    if a[:1] == ["piece"]:
        piece(a[1], float(a[2]) if len(a) > 2 else 15.0, int(o.get("seed", 1)), float(o.get("night", 0)), o.get("scene"))
    elif a[:1] == ["table"]:
        table(a[1:])
    else:
        raise SystemExit(__doc__)
