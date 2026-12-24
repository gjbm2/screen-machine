"""What the big tank's turtle does with its time, left to itself: the measure its habits are tuned by (bigtank_turtle_swim.HABITS).

    aquarium/tools/bigtank_cpu.sh --sim python -m aquarium.tools.bigtank_turtle_life [--seeds 6] [--minutes 20] [--room -10.5,10.5,-15] [--habit air_s=230]

One turtle on its own flippers in empty water (its meetings are bigtank_meet's business). It prints for each seed how often it breathed, rested
and came to the glass, and where it was. In a window: some of it inside one of the two TVs' views from 1.5 m back. That share is told, not tuned
for (owner, 24 Dec: the tank is to reward patience)."""
import argparse
import time

import numpy as np

from aquarium.tools import bigtank_turtle_swim as TS

DT, EYE, WINDOWS, WIDE, TALL = 1 / 60, 1.5, (-1.99, 1.99), .825, .464

ACTS = {}


def live(seed, minutes, room, habits):
    r = np.random.default_rng([seed, 9])
    x0, x1, back = room
    t = TS.SwimTurtle([r.uniform(x0 + 2, x1 - 2), r.uniform(-.8, 1.5), r.uniform(back + 2, -2)], r.uniform(-np.pi, np.pi), seed=seed, habits=habits)
    t.room = room
    water, n = TS.Water([t], {"floor": t.floor, "surface": t.surface}), int(minutes * 3600)
    log, do, cost, began, was = np.zeros((n, 12)), [], np.zeros(n), {}, "cruise"
    tip, held = np.zeros((n, 3)), np.zeros(n)
    end = 7 + 1 + TS.STRIPS - 1                                                   # the last strip of one front flipper
    for i in range(n):
        c = time.perf_counter()
        t.step(DT)
        water.step(DT)
        cost[i] = time.perf_counter() - c
        if t.do != was:
            began[t.do], was = began.get(t.do, 0) + 1, t.do
        do.append(t.do)
        log[i] = *t.pos, t.speed, t.w, t.nose - t.surface, t.down, t.air, t.pitch, water.swim.xi[0, :3] @ t.A[:, 0], t.want["turn"], water.body.phase[0]
        tip[i], held[i] = water.p.r[end], t.held
    x, y, z = log[:, 0], log[:, 1], log[:, 2]
    far, seen = (EYE - z) / EYE, np.zeros(n, bool)
    for at in WINDOWS:
        seen |= (np.abs(x - at) < WIDE * far + .5) & (np.abs(y) < TALL * far + .2)
    edge = np.flatnonzero(np.diff(np.concatenate([[0], ~seen, [0]]).astype(int)))
    gap = max((edge[1::2] - edge[::2]).max() * DT, 0) if len(edge) else 0.0
    jerk = np.linalg.norm(np.diff(tip, 2, axis=0), axis=1) / DT / DT / t.shell      # how suddenly the flipper's end changes its speed, in the body's frame
    into = (held[1:-1] > .02) & (held[1:-1] < .98)
    slip = np.abs(log[:, 9])
    close, ten, do = seen & (z > -3), 10 / minutes, np.array(do)
    beats, moving = np.diff(log[:, 11], prepend=log[0, 11]) % 1.0, ~(log[:, 6] > .2)
    easy = np.abs(log[:, 10])                                                      # the turn it asks for
    for name, on in (("straight", (do == "cruise") & (easy < .06) & (np.abs(log[:, 4]) < .10)), ("wander", do == "cruise"), ("turning", (do == "cruise") & (easy > .20)),
                     ("glass", do == "glass"), ("  close", (do == "glass") & (z > -2.2)), ("breathe", do == "breathe"), ("all of it", np.ones(n, bool))):
        on = on & moving
        ACTS.setdefault(name, []).append([on.sum(), log[on, 3].sum(), beats[on].sum(), np.degrees(log[on, 8]).sum(), np.abs(np.degrees(log[on, 8])).sum(), (slip[on] > .10).sum(), (held[on] > .5).sum()])
    return dict(breaths=began.get("breathe", 0) * ten, rests=began.get("rest", 0) * ten, glass=began.get("glass", 0) * ten, resting=100 * log[:, 6].mean(),
                window=100 * seen.mean(), gap=gap, close=(np.diff(close.astype(int)) == 1).sum() * ten, front=100 * (z > -4).mean(), nearest=-z.max(),
                out=max(x.max() - x1, x0 - x.min(), back - z.min()), air=100 * log[:, 7].min(), head_out=(log[:, 5] > 0).sum() * DT / max(began.get("breathe", 0), 1),
                right=100 * (log[do == "cruise", 4] > 0).mean(), turning=np.degrees(np.abs(log[:, 4])).mean(), speed=log[~(log[:, 6] > 0), 3].mean(),
                slip=100 * (slip > .10).mean(), slip_max=slip.max(), beat_acc=np.percentile(jerk[held[1:-1] < .02], 99), ease_acc=np.percentile(jerk[into], 99) if into.any() else 0, acc_max=jerk.max(),
                depth=y.std(), ms=1e3 * cost.mean(), p99=1e3 * np.percentile(cost, 99))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seeds", type=int, default=6)
    ap.add_argument("--minutes", type=float, default=20)
    ap.add_argument("--room", default="-10.5,10.5,-15")
    ap.add_argument("--habit", action="append", default=[], help="name=number or name=a,b,c")
    a = ap.parse_args()
    habits = {}
    for h in a.habit:
        k, v = h.split("=")
        v = [float(q) for q in v.split(",")]
        habits[k] = v[0] if len(v) == 1 else tuple(v)
    rows = [live(s, a.minutes, tuple(float(q) for q in a.room.split(",")), habits) for s in range(1, a.seeds + 1)]
    print(f"room {a.room}, {a.minutes:g} min a seed, {habits or 'habits as in the file'}. breaths, rests, glass, close passes: in ten minutes")
    print("seed " + " ".join("%8s" % k for k in rows[0]))
    for s, row in enumerate(rows, 1):
        print("%4d " % s + " ".join("%8.2f" % v for v in row.values()), flush=True)
    print("\n%-9s %8s %8s %10s %8s %8s %9s %6s %6s" % ("", "minutes", "m/s", "beats/min", "nose up", "off level", "L a beat", "slip%", "glide%"))
    for name, v in ACTS.items():
        k, far, beats, up, off, skid, glide = np.sum(v, 0)
        print("%-9s %8.1f %8.2f %10.1f %8.1f %8.1f %9.2f %6.1f %6.0f" % (name, k * DT / 60, far / max(k, 1), beats / max(k * DT / 60, 1e-9), up / max(k, 1), off / max(k, 1), far * DT / max(beats, 1e-9), 100 * skid / max(k, 1), 100 * glide / max(k, 1)))
    print("mean " + " ".join("%8.2f" % np.mean([row[k] for row in rows]) for k in rows[0]))


if __name__ == "__main__":
    main()
