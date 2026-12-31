"""What each TV would see of the planted tanks in an hour, without drawing: the shared counter (aquarium/tools/encounters.py) with this view's own list of
what must be seen (aquarium/handover/planted.md). Nothing in the world schedules any of it; this is how the numbers in aquarium/scene/planted.json are judged.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_encounters piece OUT.json [minutes=15] [--seed=1] [--night=0] [--scene=PATH]
    python -m aquarium.tools.planted_encounters table A.json B.json ...            pieces of equal length put together (four of 15 minutes: an hour)

An hour is done in pieces because no job may hold a processor slot for more than about ten minutes; each piece is another seed, so the hour also says how
much one tank's day differs from another's. A fish behind wood, stone or a plant is not counted as seen.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict

import numpy as np

from aquarium.service.world import planted as W
from aquarium.tools import encounters as E

LEFT, RIGHT = "south-screen", "north-screen"
BACK = 10                                        # looks: five seconds, as the film was counted
FILM = {"turned over 30 degrees in 5 s": .40, "went over a length in 5 s": .20, "did not move in 5 s": .20, "seen as a disc": .60, "seen as a line": .20}


class Must:
    """This view's own counts, twice a second."""

    def __init__(self):
        self.looks, self.share, self.run, self.longest, self.all = 0, Counter(), Counter(), Counter(), defaultdict(list)
        self.X, self.yaw, self.tX, self.mid, self.was, self.side, self.changes = [], [], [], [], None, 0, 0

    def __call__(self, w, seen, tally):
        self.looks += 1
        b, tt, life = w.b, w.tetras, w.life
        yaw = np.arctan2(b.fwd[:, 0], -b.fwd[:, 2])
        self.X.append(b.X.copy()), self.yaw.append(yaw), self.tX.append(tt.X.copy())
        self.X, self.yaw, self.tX = self.X[-BACK - 1:], self.yaw[-BACK - 1:], self.tX[-4:]
        side = np.abs(np.sin(yaw))
        disc, line = side > .866, side < .342
        nose = np.degrees(np.arcsin(np.clip(b.fwd[:, 1], -1, 1)))
        far = np.linalg.norm(b.X[:, None] - b.X[None], axis=2) + 9 * np.eye(b.n)
        add = lambda k, v: self.all[k].append(float(v))                                       # noqa: E731
        add("seen as a disc", disc.mean()), add("seen as a line", line.mean()), add("nearest neighbour, lengths", np.median(far.min(1) / b.L))
        add("nose, degrees", np.median(nose)), add("height, m", np.median(b.X[:, 1] - w.origin[0][1])), add("group's width, m", np.ptp(b.X[:, 0]))
        add("bars", w.bars.mean())
        turned = went = np.zeros(b.n, bool)
        if len(self.X) > BACK:
            swing = np.degrees(np.abs((self.yaw[-1] - self.yaw[0] + np.pi) % (2 * np.pi) - np.pi))
            trip = np.linalg.norm(self.X[-1] - self.X[0], axis=1) / b.L
            turned, went = swing > 30, trip > 1
            add("turned over 30 degrees in 5 s", turned.mean()), add("went over a length in 5 s", went.mean()), add("did not move in 5 s", ((trip < .25) & (swing < 10)).mean())
        onspot = turned & ~went
        # the group from one half of the open water to the other
        x = float((b.X[:, 0] - w.origin[0][0]).mean())
        now = 1 if x > .20 else -1 if x < -.02 else 0
        if now and now != self.side:
            self.changes += self.side != 0
            self.side = now
        hop = np.linalg.norm(self.tX[-1] - self.tX[0], axis=1) / tt.L if len(self.tX) > 3 else np.zeros(tt.n)
        for k, name in ((0, "tetras by the discus"), (1, "tetras in the green tank")):
            m = tt.room == k
            d = np.linalg.norm(tt.X[m][:, None] - tt.X[m][None], axis=2) + 9 * np.eye(int(m.sum()))
            add(f"{name}: nearest neighbour, lengths", np.median(d.min(1) / tt.L[m])), add(f"{name}: over a length in 1.5 s", (hop[m] > 1).mean())
            fw = -tt.R[m][:, :, 2]
            add(f"{name}: along the tank", (np.abs(fw[:, 0]) > .866).mean()), add(f"{name}: one way", abs((np.sign(fw[:, 0])).mean()))
            q = tt.X[m] - w.origin[k]                                        # run 5: how bunched, as the glass shows them: counts in 8 x 4 cells of its face, their spread over
            c, _, _ = np.histogram2d(q[:, 0], q[:, 1], bins=(8, 4), range=((-.8, .8), (0, .9)))      # what an even scatter of as many gives (1: even; a shoal that bunches and thins: 2 or more)
            add(f"{name}: bunching", c.std() / max(np.sqrt(c.mean()), 1e-9))
        doing = w.doing()
        for s, ids in seen.items():
            v = np.zeros(w.cast.n, bool)
            v[ids] = True
            d, t = v[w.d], v[w.t_]
            word = lambda *names: any(d[i] and doing.get(i) in names for i in range(b.n))     # noqa: E731
            close = far.copy()
            close[~d], close[:, ~d] = 9, 9
            if s == LEFT:
                rows = (("three discus or more", d.sum() >= 3), ("... hanging within a length of each other", ((close / b.L[:, None] < 1.0).any(1)).sum() >= 3), ("a discus seen as a disc", (d & disc).any()),
                        ("a disc and a line at once", (d & disc).any() and (d & line).any()), ("one that turned where it hangs, 5 s", (d & onspot).any()), ("one that went over a length, 5 s", (d & went).any()),
                        ("one before another", bool(((close < .75 * b.L[:, None]) & (np.abs(b.X[:, None, 2] - b.X[None, :, 2]) > .03)).any())),
                        ("ten tetras or more", t.sum() >= 10), ("a tetra in a hop", (t & (hop > 1)).any()), ("one crossing or following", word("crosses", "follows")), ("one picking", word("picks")),
                        ("one showing itself", word("shows")), ("one giving way", word("gives way")), ("one frightened", word("flees")))
            else:
                rows = (("thirty tetras or more", t.sum() >= 30), ("a tetra in a hop", (t & (hop > 1)).any()), ("five in a hop", (t & (hop > 1)).sum() >= 5))
            for name, yes in rows:
                self.share[s, name] += bool(yes)
                self.run[s, name] = 0 if yes else self.run[s, name] + 1
                self.longest[s, name] = max(self.longest[s, name], self.run[s, name])

    def result(self, minutes, w):
        out = {"all": {k: [round(float(np.mean(v)), 3), round(float(np.percentile(v, 5)), 3), round(float(np.percentile(v, 95)), 3)] for k, v in self.all.items()}, "tv": {},
               "the group changed halves": self.changes, "counts": dict(w.counts), "kicks a tetra a minute": w.stats()["kicks a tetra a minute"], "spent": w.life.spent()["discus"]}
        for s, name in self.share:
            out["tv"].setdefault(s, {})[name] = [round(self.share[s, name] / self.looks, 3), self.longest[s, name] / 2]
        return out


def piece(path, minutes=15.0, seed=1, night=0.0, scene=None):
    must, made = Must(), []

    def make(*a, **k):                                                       # the counter makes its world itself: keep hold of it for its counts
        made.append(W.World(*a, **k))
        return made[-1]
    from aquarium.tools import planted_sketch as S
    got = E.run(make, minutes, seed, night, json.load(open(scene)) if scene else None, panes=S.panes(), hidden=W.hidden, also=must)
    got["must"] = must.result(minutes, made[0])
    json.dump(got, open(path, "w"), indent=1)
    print(path, f"{got['processor s']} s of processor")
    table([path])


def table(paths):
    r = [json.load(open(p)) for p in paths]
    mean, hours = (lambda v: float(np.mean(v))), sum(x["minutes"] for x in r) / 60
    print(f"{60 * hours:g} minutes in {len(r)} pieces (seeds {[x['seed'] for x in r]}), night {r[0]['night']:g}, {r[0]['animals']} fish")
    for s, label in ((LEFT, "Left TV: discus"), (RIGHT, "Right TV: the green tank")):
        print(f"\n| {label} | share of the time | longest without, s |\n|---|---|---|")
        for name in r[0]["must"]["tv"][s]:
            print(f"| {name} | {mean([x['must']['tv'][s][name][0] for x in r]):.0%} | {max(x['must']['tv'][s][name][1] for x in r):.0f} |")
        for name in ("one close to the glass", "two together", "one going somewhere"):
            print(f"| {name} | {mean([x['tv'][s][name] for x in r]):.0%} | |")
        for name in ("longest with no animal s", "longest with nothing going anywhere s"):
            print(f"| {name[:-2]} | | {max(x['tv'][s][name] for x in r):.0f} |")
        print(f"| fish in the picture, middle and most | {mean([x['tv'][s]['in the picture, middle and most'][0] for x in r]):.0f}, {max(x['tv'][s]['in the picture, middle and most'][1] for x in r)} | |")
    print("\n| All the fish | mean | 5 % | 95 % | the film |\n|---|---|---|---|---|")
    for k in r[0]["must"]["all"]:
        print(f"| {k} | " + " | ".join(f"{mean([x['must']['all'][k][q] for x in r]):.2f}" for q in range(3)) + f" | {FILM.get(k, '')} |")
    tot = Counter()
    for x in r:
        tot.update(x["must"]["counts"])
    print("\nAn hour of the seven discus:", {k: round(v / hours, 1) for k, v in sorted(tot.items())}, "| the group changed halves", round(sum(x["must"]["the group changed halves"] for x in r) / hours, 1), "times")
    print("Seen doing, an hour, left TV:", {k: round(mean([x["tv"][LEFT]["seen doing, per hour"].get(k, 0) for x in r])) for k in sorted({k for x in r for k in x["tv"][LEFT]["seen doing, per hour"]})})
    print("Time of a discus:", {k: round(mean([x["must"]["spent"].get(k, 0) for x in r]), 2) for k in r[0]["must"]["spent"]}, "| kicks a tetra a minute", [x["must"]["kicks a tetra a minute"] for x in r])
    print("Touches per animal a minute:", [x["touched"] for x in r])


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    o = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    if a[:1] == ["piece"]:
        piece(a[1], float(a[2]) if len(a) > 2 else 15.0, int(o.get("seed", 1)), float(o.get("night", 0)), o.get("scene"))
    elif a[:1] == ["table"]:
        table(a[1:])
    else:
        raise SystemExit(__doc__)
