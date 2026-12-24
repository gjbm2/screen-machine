"""What the home reef shows, measured: run its world for an hour of its own time without drawing and count what each TV would have seen.
Nothing in the world schedules these; this is how the scene file's numbers (aquarium/scene/home-reef.json) are judged and tuned.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.home_reef_encounters [minutes=60] [seed=1] [--night=0.0] [--scene=PATH] [--json=OUT.json]
    python -m aquarium.tools.home_reef_encounters merge A.json B.json ...        # an hour in pieces, each its own seed, as one table

Each TV is the front glass of its own tank and shows all of it, so "in the picture" is not the question here. Twice a second, for each TV:
- in sight: an animal whose middle the eye can see (in the pane, no rock or coral between: the water's depth squashed as it is drawn);
- travelling: one of those moving faster than `TRAVEL` (everything here also moves in place: a clownfish waddles, a seahorse sways);
- close: one of them within `CLOSE` of the front glass;
- two meet: two in sight whose middles are within the longer one's length;
- the longest stretch with nothing travelling in sight;
and what the view's note says must be seen (aquarium/handover/home-reef.md, section 3), and how often each kind does each of its things.
"""
from __future__ import annotations

import json
import sys
import time
from collections import Counter

import numpy as np

from aquarium.service.world import home_reef as H

CLOSE = .12                                   # metres behind the front glass
TRAVEL = .01                                  # metres a second, middle to middle over half a second
AT_CROWN = .13                                # metres from the middle of the nearest crown (less for a smaller one): a clownfish "at the anemone" (the motion stage's measure)
IN_CROWN = .10


def drawn(p, squash):
    """A place of the world as it is drawn: the water's depth squashed toward the glass."""
    q = np.array(p, float)
    q[..., 2] = q[..., 2] / squash
    return q


def hidden(eye, at, c, r):
    """Is the line from the eye to `at` cut by one of these ellipsoids before it gets there."""
    d = at - eye
    for cc, rr in zip(c, r):
        o, v = (eye - cc) / rr, d / rr
        a, b, k = v @ v, o @ v, o @ o - 1
        disc = b * b - a * k
        if disc > 0:
            t = (-b - np.sqrt(disc)) / a
            if 0 < t < .985:
                return True
    return False


def run(minutes=60.0, seed=1, night=0.0, scene=None, every=30):
    from aquarium.service import panes as PN
    panes = H.windows(H.read(scene))
    tv, names = list(panes.values()), list(panes)
    w = H.World(None, seed, PN.as_views({n: p for n, p in zip(names, tv)}), night=night, **({"scene": scene} if scene else {}))
    squash = float(w.scene["physics"]["squash"])
    T = len(w.tanks)
    hard = [np.flatnonzero((w.sol_tank == k) & (w.sol_kind <= H.CORAL)) for k in range(T)]
    blocks = [(drawn(w.sol_c[ix], squash), w.sol_r[ix] / [1, 1, squash]) for ix in hard]
    stat = [{"sight": 0, "travel": 0, "close": 0, "two": 0, "still": 0, "longest": 0, "who": Counter(), "trav": Counter(), "n_sight": []} for _ in range(T)]
    must = Counter()
    ticks, was = 0, None
    tips_was, tip_speed, lean_gust, lean_calm = None, [], [], []
    began = time.perf_counter()
    cost = []
    hero = int(np.argmax(w.nem_size)) if len(w.nem_c) else -1
    for n in range(int(minutes * 3600)):
        if n % every == every - 1 and hero >= 0:
            lo, hi = w.nem_strands[hero]
            tips_was = w.nx[lo:hi, -1].copy()
        t0 = time.thread_time()
        w.step()
        cost.append(time.thread_time() - t0)
        if n % every:
            continue
        ticks += 1
        A = w.animals()
        pos = np.array([a["pos"] for a in A])
        speed = np.zeros(len(A)) if was is None else np.linalg.norm(pos - was, axis=1) / (every * H.DT)
        was = pos
        for k in range(T):
            s, eye = stat[k], np.asarray(tv[min(k, len(tv) - 1)]["eye"], float)
            mine = [i for i, a in enumerate(A) if a["tank"] == k]
            seen = [i for i in mine if not hidden(eye, drawn(pos[i], squash), *blocks[k])]
            trav = [i for i in seen if speed[i] > TRAVEL]
            s["sight"] += bool(seen)
            s["travel"] += bool(trav)
            s["close"] += any(pos[i, 2] > w.origin[k, 2] - CLOSE for i in seen)
            s["two"] += any(np.linalg.norm(pos[i] - pos[j]) < max(A[i]["length"], A[j]["length"]) for a_, i in enumerate(seen) for j in seen[a_ + 1:])
            s["still"] = 0 if trav else s["still"] + 1
            s["longest"] = max(s["longest"], s["still"])
            s["n_sight"].append(len(seen))
            for i in seen:
                s["who"][f"{A[i]['kind']}{A[i]['slot']}"] += 1
            for i in trav:
                s["trav"][A[i]["kind"]] += 1
        # what must be seen (the hero anemone and its clownfish)
        if hero >= 0:
            lo, hi = w.nem_strands[hero]
            clowns = [i for i, a in enumerate(A) if a["kind"] == "clown"]
            far = [min(float(np.linalg.norm(pos[i] - w.nem_c[a] - [0, .04, 0]) / (.4 + .6 * w.nem_size[a])) for a in np.flatnonzero(w.nem_k == w.nem_k[hero])) for i in clowns]
            touching = bool(w.ntouch.any())
            must["a fish among the fingers (touching)"] += touching
            must["a clownfish within 10 cm of the crown's middle"] += any(f < IN_CROWN for f in far)
            must["every clownfish at the anemone (13 cm)"] += len(far) > 1 and all(f < AT_CROWN for f in far)
            must["no clownfish at the anemone (all beyond 13 cm)"] += all(f >= AT_CROWN for f in far)
            for i, f in zip(clowns, far):
                must[f"clown{A[i]['slot']} within 10 cm"] += f < IN_CROWN
            tips = w.nx[lo:hi, -1]
            tip_speed.append(float(np.linalg.norm(tips - tips_was, axis=1).mean() / H.DT) if tips_was is not None else 0.0)
            lean = float((tips.mean(0) - w.nem_c[hero])[0] * w.nem_side[hero])
            (lean_gust if w.gust_level(int(w.nem_k[hero])) > .9 else lean_calm).append(lean)
            must["the crown's tips moving faster than 5 mm/s (mean)"] += tip_speed[-1] > .005
        for m in w.minds:
            must[f"{m.s['name']}: {m.do}"] += 1 / max(sum(1 for q in w.minds if q.s["name"] == m.s["name"]), 1)
    per_hour = 60.0 / minutes
    cost = np.array(cost[600:] or cost) * 1000
    out = {"minutes": minutes, "seed": seed, "night": night, "world ms a step": {"mean": round(float(cost.mean()), 2), "p99": round(float(np.percentile(cost, 99)), 2),
                                                                                  "worst": round(float(cost.max()), 2)},
           "processor s": round(time.perf_counter() - began), "tv": {}, "must": {k: round(v / ticks, 3) for k, v in sorted(must.items())},
           "per hour": {k: round(v * per_hour, 1) for k, v in sorted(w.counts.items())},
           "anemone": {"tips mm/s, mean": round(1000 * float(np.mean(tip_speed)), 1) if tip_speed else None,
                       "crown's tips down the stream from the disc in a gust, cm": round(100 * float(np.mean(lean_gust)), 1) if lean_gust else None,
                       "between gusts, cm": round(100 * float(np.mean(lean_calm)), 1) if lean_calm else None}}
    for k in range(T):
        s = stat[k]
        out["tv"][f"{names[min(k, len(names) - 1)]} ({w.tanks[k]['name']})"] = {
            "something in sight": s["sight"] / ticks, "something travelling in sight": s["travel"] / ticks, "something close to the glass": s["close"] / ticks,
            "two meet": s["two"] / ticks, "longest with nothing travelling s": s["longest"] * every * H.DT, "animals in sight, mean": float(np.mean(s["n_sight"])),
            "in sight, share by animal": {a: round(v / ticks, 2) for a, v in sorted(s["who"].items())},
            "travelling, share by kind": {a: round(v / ticks, 2) for a, v in sorted(s["trav"].items())}}
    return out


def show(r):
    print(f"{r['minutes']:g} minutes of the world, seed {r['seed']}, night {r['night']}; {r['processor s']} s of processor; a step {r['world ms a step']} ms")
    for name, t in r["tv"].items():
        print(f"{name}: in sight {t['something in sight']:.0%}, travelling in sight {t['something travelling in sight']:.0%}, close to the glass "
              f"{t['something close to the glass']:.0%}, two meet {t['two meet']:.0%}, longest with nothing travelling {t['longest with nothing travelling s']:.0f} s, "
              f"animals in sight {t['animals in sight, mean']:.1f}")
        print(f"   in sight, by animal: {t['in sight, share by animal']}")
        print(f"   travelling, by kind: {t['travelling, share by kind']}")
    print("must be seen, share of the time:")
    for k, v in r["must"].items():
        print(f"   {k}: {v:.0%}")
    print("the anemone:", r["anemone"])
    print("an hour of it:", r["per hour"])


def merge(paths):
    """Several counts as one (an hour in pieces, each its own seed: a turn at the processor is ten minutes): shares and rates by their minutes,
    the longest stretch the longest of any."""
    rs = [json.load(open(p)) for p in paths]
    w = np.array([r["minutes"] for r in rs]) / sum(r["minutes"] for r in rs)

    def mix(key, vs):
        some = next(v for v in vs if v is not None)
        if isinstance(some, dict):
            return {k: mix(k, [(v or {}).get(k) for v in vs]) for k in sorted({k for v in vs for k in (v or {})}, key=str)}
        if isinstance(some, str):
            return some
        return max(v or 0 for v in vs) if key.startswith(("longest", "worst")) else round(float(sum(q * (v or 0) for q, v in zip(w, vs))), 3)
    out = {k: mix(k, [r[k] for r in rs]) for k in rs[0]}
    return {**out, "minutes": sum(r["minutes"] for r in rs), "seed": ", ".join(str(r["seed"]) for r in rs), "processor s": sum(r["processor s"] for r in rs)}


def main():
    if sys.argv[1:2] == ["merge"]:
        return show(merge(sys.argv[2:]))
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    r = run(float(a[0]) if a else 60.0, int(a[1]) if len(a) > 1 else 1, float(opt.get("night", 0.0)), opt.get("scene"))
    show(r)
    if "json" in opt:
        with open(opt["json"], "w") as f:
            json.dump(r, f, indent=1)


if __name__ == "__main__":
    main()
