"""A cast of casts.py on real bodies (fins.py, solids.Touch), stepped 120 times a second; measured, kept for a film."""
import sys, time, json
sys.path.insert(0, "aquarium/handover/wip/platform/life")
import numpy as np
import casts
from aquarium.service.tests import fins_kinds as K
from aquarium.service.world import fins as FN, life as LF, solids as SO

BODY = {"goldfish": "ryukin", "zebra": "mbuna", "demasoni": "mbuna", "lab": "mbuna"}


class World:
    def __init__(self, cast, seed=1, night=0.0, habits=None, change=None):
        self.S, rows, self.L, places = casts.CASTS[cast]()
        if change:
            change(rows)
        kinds = {r["name"]: r for r in K.rows()}
        self.rows = [{**r, "body": dict(kinds[BODY[r["name"]]]["body"])} for r in rows]
        self.life = LF.Life(self.rows, self.L, self.S, seed=seed, places=places, night=night, habits=habits)
        X, yaw = self.life.deal()
        self.life.begin(X, yaw)
        own = {r["name"]: K.Ryukin for r in rows if BODY[r["name"]] == "ryukin"}
        self.b = FN.Bodies(self.rows, self.L, X, yaw, seed, own=own)
        self.touch = SO.Touch(self.b.p, self.life.room, self.b.half, self.b.tall)
        self.log, self.t, self.cost = None, 0.0, [0.0, 0.0, 0]

    def step(self):
        a, b, l = time.perf_counter(), self.b, self.life
        fwd, vel = b.fwd, b.vel                                               # evened out over a beat
        l.step(1 / 60, b.X, np.ascontiguousarray(fwd), np.ascontiguousarray(vel))
        l.give(b)
        c = time.perf_counter()
        for _ in range(2):
            b.step(1 / 120, None, self.touch.press(b.swim, self.S, 1 / 120))
            if self.log is not None:
                self.log.append((b.controls().copy(), b.xi[:, 3:6].copy()))
        d = time.perf_counter()
        self.t += 1 / 60
        self.cost[0] += c - a; self.cost[1] += d - c; self.cost[2] += 1


def measure(cast, seconds, seed=1, night=0.0, keep=None, **kw):
    w = World(cast, seed, night, **kw)
    l, b, n = w.life, w.b, w.life.n
    for _ in range(60 * 30):                                               # half a minute to settle
        w.step()
    l.counts.clear(); l._spent.clear(); l.history.clear(); l.news(); w.touch.counts[:] = 0; w.cost = [0.0, 0.0, 0]
    alarmed = turns = moving = 0.0
    ticks, last, quiet, tape = [], w.t, 0.0, []
    N = int(seconds * 60)
    was = l.want.copy()
    flip = np.zeros(n)
    reach, going, reflex = [], {}, []
    for k in range(N):
        q = time.perf_counter(); w.step(); ticks.append(time.perf_counter() - q)
        alarmed += float((l.alarm > .3).mean())
        if k in (0, 1200):                                                 # 20 s of its reflexes and of how it turns, every step, for the shiver check
            w.log, reflex = ([], reflex) if k == 0 else (None, w.log)
        speed = np.linalg.norm(b.xi[:, :3], axis=1)
        moving += float((speed > .3 * w.L).mean())
        flip += (l.want * was).sum(1) < 0
        was = l.want.copy()
        for i in range(n):                                                 # from choosing a place to being there
            if not l.hang[i]:
                going.setdefault(i, w.t)
            elif i in going:
                reach.append(w.t - going.pop(i))
        if l.news() or (speed > .5 * w.L).any():
            quiet = max(quiet, w.t - last); last = w.t
        if keep is not None and k % 2 == 0:
            tape.append((b.X.copy(), b.R.copy(), [u for u in l.on], {**{q: v.copy() for q, v in b.state().items()}}, l.alarm.copy()))
    m = seconds / 60
    out = {"cast": cast, "seed": seed, "night": night, "minutes": round(m, 1), "time in each": l.spent(),
           "per animal per 10 min": {f"{a} {w_}": round(v / m * 10 / w.rows[l.names.index(a)]["count"], 2) for (a, w_), v in sorted(l.counts.items())},
           "touches per animal-minute": {k: round(float(v), 2) for k, v in zip(SO.KINDS, w.touch.counts.sum(0) / m / n) if v}, "alarmed": round(alarmed / N, 4),
           "moving": round(moving / N, 3), "want turns back, share of ticks": round(float(flip.mean() / N), 5), "median s to a place": round(float(np.median(reach)), 2) if reach else None,
           "p95 s to a place": round(float(np.percentile(reach, 95)), 2) if reach else None,
           "shiver: reflexes, turning (worst animal's median control)": [round(float(np.median(FN.chatter([q[0] for q in reflex]), axis=1).max()), 3), round(float(FN.chatter([q[1] for q in reflex]).mean(1).max()), 3)],
           "longest quiet s": round(max(quiet, w.t - last), 1), "ms a tick: life": round(w.cost[0] / w.cost[2] * 1000, 2), "bodies": round(w.cost[1] / w.cost[2] * 1000, 2),
           "tick median, p99": [round(float(np.percentile(np.array(ticks) * 1000, q)), 2) for q in (50, 99)]}
    return (out, w, tape) if keep is not None else out


if __name__ == "__main__":
    seconds = float(sys.argv[1])
    for a in sys.argv[2:]:
        cast, seed, night = (lambda p: p + ["1", "0"][len(p) - 1:])(a.split(":"))
        print(json.dumps(measure(cast, seconds, int(seed), float(night)), indent=1), flush=True)
