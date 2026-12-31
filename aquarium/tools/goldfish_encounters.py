"""What each TV would see of the goldfish tanks in an hour, without drawing: the shared counter (aquarium/tools/encounters.py) with this view's own list of what
must be seen (aquarium/handover/goldfish.md). Nothing in the world schedules any of it; this is how the numbers in aquarium/scene/goldfish.json are judged.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_encounters piece OUT.json [minutes=15] [--seed=1] [--night=0] [--scene=PATH]
    python -m aquarium.tools.goldfish_encounters table A.json B.json ...            pieces of equal length put together (four of 15 minutes: an hour)

Each piece is another seed. A fish behind a stone, the castle or the pot is not counted as seen.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict

import numpy as np

from aquarium.service.world import goldfish as G
from aquarium.tools import encounters as E


class Must:
    """This view's own counts, twice a second. Shares of the time a TV shows a thing; how long it goes without; and figures over all the fish."""

    def __init__(self):
        self.looks, self.share, self.run, self.longest, self.all, self.pitch, self.off = 0, Counter(), Counter(), Counter(), defaultdict(list), [], []
        self.browse, self.bouts, self.turns, self.yaw = {}, [], 0, None

    def __call__(self, w, seen, tally):
        self.looks += 1
        life, b, L = w.life, w.b, w.L
        speed = np.linalg.norm(b.vel, axis=1) / L
        nose = np.degrees(np.arcsin(np.clip(b.fwd[:, 1], -1, 1)))
        yaw = np.arctan2(b.fwd[:, 0], -b.fwd[:, 2])
        high = (b.X[:, 1] - w.origin[w.tank, 1]) / .928
        out = b.X[:, 2] - w.origin[w.tank, 2]
        word = np.array([w.doing().get(i, "") for i in range(w.cast.n)])
        eats = np.array([on == "browse" for on in life.on]) & (life.work >= .4)
        faces = np.cos(yaw) < -.85                                          # its face to the front glass
        turned = np.zeros(w.cast.n, bool) if self.yaw is None else np.abs((yaw - self.yaw + np.pi) % (2 * np.pi) - np.pi) > 1.05
        self.yaw = yaw
        self.turns += int(turned.sum())
        self.pitch += nose[eats].tolist()
        for i in range(w.cast.n):                                           # how long a browse lasts
            if eats[i]:
                self.browse[i] = self.browse.get(i, 0) + 1
            elif i in self.browse:
                self.bouts.append(self.browse.pop(i) / 2)
        for name, v in (("browsing", eats), ("lower third", high < .36), ("upper half", high > .5), ("still", speed < .25), ("going, over a length a second", speed > 1.0)):
            self.all[name].append(float(v.mean()))
        for s, ids in seen.items():
            v = np.zeros(w.cast.n, bool)
            v[ids] = True
            for name, yes in (("one nose-down at the gravel", (v & eats).any()), ("... within 25 cm of the glass", (v & eats & (out > -.25)).any()), ("one turning sharply", (v & turned).any()),
                              ("a face at the front glass", (v & faces & (out > -.16)).any()), ("a face, anywhere", (v & faces).any()), ("one waddling somewhere", (v & (speed > .6)).any()),
                              ("one in the upper half", (v & (high > .5)).any()), ("one at the surface", (v & (word == "gulps")).any()), ("shoulders, or gives way", (v & np.isin(word, ("shoulders", "gives way"))).any()),
                              ("one going through the arch", (v & (word == "goes through the arch")).any()), ("all of them low down", v.any() and (high[v] < .36).all())):
                self.share[s, name] += bool(yes)
                self.run[s, name] = 0 if yes else self.run[s, name] + 1
                self.longest[s, name] = max(self.longest[s, name], self.run[s, name])

    def result(self, minutes, w_counts, n):
        three = lambda v: np.percentile(v, [10, 50, 90]).round(1).tolist() if len(v) else None      # noqa: E731
        out = {"all": {k: round(float(np.mean(v)), 3) for k, v in self.all.items()}, "nose while browsing, degrees (10, 50, 90%)": three(self.pitch), "a browse, s (10, 50, 90%)": three(self.bouts),
               "tv": {}, "per fish in ten minutes": {**{k: round(v / n / minutes * 10, 2) for k, v in sorted(w_counts.items())}, "turns over 60 degrees in half a second": round(self.turns / n / minutes * 10, 2)}}
        for s, name in self.share:
            out["tv"].setdefault(s, {})[name] = [round(self.share[s, name] / self.looks, 3), self.longest[s, name] / 2]
        return out


def piece(path, minutes=15.0, seed=1, night=0.0, scene=None):
    must, made = Must(), []

    def make(*a, **k):                                                       # the counter makes its world itself: keep hold of it for its counts
        made.append(G.World(*a, **k))
        return made[-1]
    from aquarium.tools import goldfish_sketch as S
    p = S.panes()
    got = E.run(make, minutes, seed, night, G.read(scene) if scene else None, panes={s: p[s] for s in S.SCREENS}, hidden=G.hidden, also=must)
    w = made[0]
    got["must"], got["spent"] = must.result(minutes, w.counts, w.cast.n), w.life.spent()
    json.dump(got, open(path, "w"), indent=1, default=float)
    print(path, f"{got['processor s']} s of processor")


def table(paths):
    r = [json.load(open(p)) for p in paths]
    mean = lambda v: float(np.mean(v))                                       # noqa: E731
    two = ("south-screen", "north-screen")
    print(f"{sum(x['minutes'] for x in r):g} minutes in {len(r)} pieces (seeds {[x['seed'] for x in r]}), night {r[0]['night']:g}, {r[0]['animals']} fish")
    print("\n| What | Left TV | longest without, s | Right TV | longest without, s |\n|---|---|---|---|---|")
    for name in ("an animal in the picture", "two or more", "one close to the glass", "two together", "one going somewhere"):
        print(f"| {name} | " + " | ".join(f"{mean([x['tv'][s][name] for x in r]):.0%} | " for s in two) + " |")
    tv = lambda x, s: x["must"]["tv"][s]                                     # noqa: E731
    for name in tv(r[0], two[0]):
        print(f"| {name} | " + " | ".join(f"{mean([tv(x, s)[name][0] for x in r]):.0%} | {max(tv(x, s)[name][1] for x in r):.0f}" for s in two) + " |")
    for name in ("longest with no animal s", "longest with nothing going anywhere s"):
        print(f"| {name} | " + " | ".join(f"{max(x['tv'][s][name] for x in r):.0f} | " for s in two) + " |")
    print("| in the picture, middle and most | " + " | ".join(f"{mean([x['tv'][s]['in the picture, middle and most'][0] for x in r]):.0f}, {max(x['tv'][s]['in the picture, middle and most'][1] for x in r)} | " for s in two) + " |")
    print("\nAll the fish:", {k: round(mean([x["must"]["all"][k] for x in r]), 3) for k in r[0]["must"]["all"]})
    for name in ("nose while browsing, degrees (10, 50, 90%)", "a browse, s (10, 50, 90%)"):
        print(name + ":", [x["must"][name] for x in r])
    keys = sorted({k for x in r for k in x["must"]["per fish in ten minutes"]})
    print("Per fish in ten minutes:", {k: round(mean([x["must"]["per fish in ten minutes"].get(k, 0) for x in r]), 2) for k in keys})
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
