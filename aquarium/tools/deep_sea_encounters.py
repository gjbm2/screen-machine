"""What each TV shows of the deep sea, counted over an hour of the world's own time, without drawing. The numbers of aquarium/scene/deep-sea.json are tuned on it, never
the outcome (aquarium/tools/encounters.py does the counting; here is what this view must show, from its note).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.deep_sea_encounters [minutes=60] [--seed=1] [--md] [--scene=PATH] [--json=OUT.json]

An hour is about ten minutes of processor on a busy machine: `20 --seed=N` once each for three worlds is the cheaper way while tuning.
"""
from __future__ import annotations

import json
import sys

import numpy as np

from aquarium.service.world import base
from aquarium.service.world import deep_sea as D
from aquarium.service.world import deep_sea_angler as AN
from aquarium.tools import encounters as E

CLEAR = 3.0                                     # metres behind the glass: a dark body is a plain shape to here, a smudge beyond (the layout's sketch)


class Count:
    """The view's own list, twice a second, for each TV: shares of the time; and for the rare things, how long the longest wait for one was."""

    def __init__(self, panes):
        self.panes, self.wait, self.longest = panes, {}, {}
        self.last = {}
        self.events = {}

    def __call__(self, w, seen, tally):
        nA = w.A.n
        X, R = w.swim.X, w.swim.R
        rope = np.concatenate([w.S.points(c)[::4] for c in np.flatnonzero(w.S.kind == 1)] or [np.zeros((0, 3))])
        rope_in = {}
        for s, p in self.panes.items():
            side = "left" if p["ll"][0] < 0 else "right"
            eye = np.asarray(p["eye"], float)
            see = lambda X_, half, far: E.picture(X_, np.full(len(X_), half), p, sight=far)                              # noqa: E731
            a, deep = see(X[:nA], .15, 6.0)
            to = eye - X[:nA]
            lure = a & (np.einsum("ij,ij->i", -R[:nA, :, 2] * .45 + R[:nA, :, 1], to / np.linalg.norm(to, axis=1)[:, None]) > -.2)      # its lure is above its brow: hidden only from behind and below
            c, cd = see(X[nA:], .05, 3.0)
            r, rd = see(rope, .02, 6.0)
            nan, _ = see(w.S.P[w.S.first[w.S.kind == 0]], .1, 4.0)
            bold = a & (deep < CLEAR)
            big = a & (deep < 1.3)
            alive = a.any() or (c & (cd < 2.0)).any() or nan.any() or r.sum() > 3
            whole, _ = see(X[:nA] + .12 * R[:nA, :, 2] * w.A.N[:, AN.SCALE][:, None], -.15, 6.0)                          # the whole fish, tail and all, inside the frame
            things = {"an anglerfish": a.any(), "an anglerfish, a clear dark shape (under 3 m)": bold.any(), "an anglerfish close (under 1.3 m)": big.any(),
                      "an anglerfish whole and near (under 2 m)": (whole & (deep < 2.0)).any(), "a lure": lure.any(), "two anglerfish": a.sum() > 1,
                      "one far off (3.5 to 6 m)": (a & (deep > 3.5)).any(), "a comb jelly": c.any(), "a comb jelly near (under 1.2 m)": (c & (cd < 1.2)).any(),
                      "the long siphonophore": r.sum() > 3, "it, near (under 1.5 m)": (r & (rd < 1.5)).sum() > 3, "a small siphonophore": nan.any(), "something alive, not counting lanternfish": alive}
            rope_in[side] = r.sum() > 3
            for name, yes in things.items():
                tally[f"{side}: {name}"] += bool(yes)
                key = (side, name)
                self.wait[key] = 0 if yes else self.wait.get(key, 0) + 1
                self.longest[key] = max(self.longest.get(key, 0), self.wait[key])
                if yes and not self.last.get(key, False):
                    self.events[key] = self.events.get(key, 0) + 1
                self.last[key] = bool(yes)
        tally["the long siphonophore in both TVs at once"] += len(rope_in) == 2 and all(rope_in.values())
        both = [self.last.get((s, "an anglerfish"), False) for s in ("left", "right")]
        tally["an anglerfish in both TVs at once"] += all(both)
        tally["an anglerfish in either TV"] += any(both)
        self.depths = getattr(self, "depths", [])
        self.depths.append(X[:nA, 1].copy())


def hour(minutes, seed, scene=None):
    panes = E.panes_of(json.loads(open(scene).read()) if scene else base.read("deep-sea"))
    count = Count(panes)
    r = E.run(D.World, minutes, seed, scene=scene, panes=panes, also=count)
    r["own"] = {f"{side}: {name}": {"share": r["also"].get(f"{side}: {name}", 0.0), "times an hour": round(count.events.get((side, name), 0) * 60 / minutes, 1),
                                    "longest wait s": count.longest[(side, name)] / 2} for side, name in count.longest}
    r["both"] = {k: v for k, v in r["also"].items() if ":" not in k}
    d = np.array(count.depths)
    r["depths"] = {"middle of each tenth of the time": [round(float(np.median(q)), 2) for q in np.array_split(d, 10)], "least and most": [round(float(d.min()), 2), round(float(d.max()), 2)]}
    r["also"] = {}
    return r


def table(r):
    names = [k.split(": ", 1)[1] for k in r["own"] if k.startswith("left: ")]
    print("\n| In the picture | left TV: share, times an hour, longest wait | right TV |\n|---|---|---|")
    for n in names:
        cell = lambda s: f"{r['own'][s + ': ' + n]['share']:.0%}, {r['own'][s + ': ' + n]['times an hour']:g}, {r['own'][s + ': ' + n]['longest wait s']:.0f} s"          # noqa: E731
        print(f"| {n} | {cell('left')} | {cell('right')} |")
    for k, v in r["both"].items():
        print(f"| {k} | {v:.0%} | |")
    print("\nper hour:", r["per hour"], "\ntouches per animal-minute:", r["touched"], "\nanglerfish's depths:", r["depths"], "\nprocessor s:", r["processor s"], flush=True)


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    got = []
    for s in opt.get("seed", "1").split(","):
        got.append(hour(float(a[0]) if a else 60.0, int(s), opt.get("scene")))
        print("\nSEED", s)
        table(got[-1])
    E.show(got, "--md" in sys.argv)
    if "json" in opt:
        with open(opt["json"], "w") as f:
            json.dump(got, f, indent=1)


if __name__ == "__main__":
    main()
