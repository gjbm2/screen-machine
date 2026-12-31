"""The whole tank with the fusiliers in it, from a scratch copy of the live scene with aquarium/handover/wip/fusilier/row.json added (the live
scene file is not touched): does anything leave the tank, does each school read as a school, how much of the time the fusiliers are in each TV's
picture, and what a step of the whole world costs.

    aquarium/tools/bigtank_cpu.sh python aquarium/handover/wip/fusilier/tank.py [minutes=4] [fish=120] [seed=1] [key=value ...]

ROW.json ...: these rows are added in place of the fusilier's; the last is the one that `fish` and `key=value` are about.
`key=value` overrides numbers of the fusiliers' row for this run ("apart=1.2", "weights.align=2").
"""
import json
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from aquarium.service.world import bigtank as B
from aquarium.tools import bigtank_encounters as E
from aquarium.tools import bigtank_tank as T

HERE = Path(__file__).parent
rows = [Path(a) for a in sys.argv[1:] if a.endswith(".json")] or [HERE / "row.json"]
args = [a for a in sys.argv[1:] if "=" not in a and not a.endswith(".json")]
over = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a)
minutes, fish, seed = float(args[0]) if args else 4.0, int(args[1]) if len(args) > 1 else 120, int(args[2]) if len(args) > 2 else 1
d = json.loads(Path(B.SCENE).read_text())
*beside, row = [json.loads(p.read_text()) for p in rows]
row["count"] = fish
for key, v in over.items():
    at = row
    *first, last = key.split(".")
    for k in first:
        at = at[k]
    at[last] = json.loads(v)
d["species"] = [s for s in d["species"] if s["id"] not in [r["id"] for r in (*beside, row)]] + [*beside, row]
path = Path(tempfile.mkdtemp(prefix="fusilier-")) / "big-tank.json"
path.write_text(json.dumps(d))
panes, _ = T.panes()
tv = {n: p for n, p in panes.items() if abs(p["width"] - 1.65) < .2} or panes
views = [{"ll": [p["mid"][0] - p["width"] / 2, -E.TALL / 2, 0], "lr": [p["mid"][0] + p["width"] / 2, -E.TALL / 2, 0],
          "ul": [p["mid"][0] - p["width"] / 2, E.TALL / 2, 0]} for p in tv.values()]
w = B.World(None, seed, views, scene=path)
schools = {s.row["name"]: s for _, s in w.schools}
print("animals:", [type(a).__name__ for a in w.animals], "| schools:", {n: s.n for n, s in schools.items()}, "| propel", w.tank.get("propel"), flush=True)
floor, top = w.tank["floor"], w.tank["surface"]
own = {n: [] for n in schools}                                         # each school's own step, timed apart from the rest of the world


def timed(name, step):
    def run(*a, **k):
        c = time.process_time()
        out = step(*a, **k)
        own[name].append(time.process_time() - c)
        return out
    return run


for n, s in schools.items():
    s.step = timed(n, s.step)
out, cost, m = {n: 0 for n in schools}, [], {n: {"pol": [], "nnd": [], "ang": [], "pitch": [], "y": [], "z": []} for n in schools}
inpic = {n: {t: [] for t in tv} for n in schools}
both = {}
steps = int(minutes * 3600)
for i in range(steps):
    c = time.process_time()
    w.step()
    if i % 2 == 0:
        w.message(i, w.t)
    cost.append(time.process_time() - c)
    if i % 30 or i < 20 * 60:
        continue
    for n, s in schools.items():
        p = s.pos
        out[n] += int((~np.isfinite(p).all(1) | (p[:, 0] < s.room[0]) | (p[:, 0] > s.room[1]) | (p[:, 2] > 0.0) | (p[:, 2] < s.room[2]) | (p[:, 1] < floor) | (p[:, 1] > top)).sum())
        h = s.fwd()
        D = np.linalg.norm(p[:, None] - p[None], axis=2) + np.eye(len(p)) * 1e9
        j = D.argmin(1)
        m[n]["pol"].append(np.linalg.norm(h.mean(0)))
        m[n]["nnd"].append(np.median(D.min(1) / s.len))
        m[n]["ang"].append(np.degrees(np.arccos(np.clip((h * h[j]).sum(1), -1, 1))).mean())
        m[n]["pitch"].append(np.degrees(np.abs(s.pitch)).mean())
        m[n]["y"].append(p[:, 1].mean())
        m[n]["z"].append(p[:, 2].mean())
        for t, pane in tv.items():
            inpic[n][t].append(int(E.fish_seen(s, pane).sum()))
    b = schools[row["name"]]                                           # how near its fish come to each other school's
    for n, a in schools.items():
        if a is not b:
            D = np.linalg.norm(a.pos[:, None] - b.pos[None], axis=2)
            both.setdefault(n, []).append((D.min(), int((D.min(0) < .3).sum())))
cost = np.array(cost) * 1e3
print(f"{minutes:g} min, {fish} {row["name"]}s, seed {seed}: a step of the whole world: median {np.median(cost):.2f} ms, 95% {np.percentile(cost, 95):.2f}, "
      f"99% {np.percentile(cost, 99):.2f}, worst {cost.max():.2f}")
o = np.array([own[n][-steps:] for n in schools]).sum(0)[600:] * 1e3           # (the first ten seconds left out: loading)
print(f"all the schools together, a step ({', '.join(f'{s.n} {n}' for n, s in schools.items())}; room {[s.room for s in schools.values()][0]}): mean {o.mean():.2f} ms, "
      f"p50 {np.median(o):.2f}, p99 {np.percentile(o, 99):.2f}, worst {o.max():.2f} (processor time, one thread)")
for n, s in schools.items():
    q = m[n]
    print(f"{n}: fish-samples out of the tank {out[n]}; polarisation {np.mean(q['pol']):.2f} (10% of the time under {np.percentile(q['pol'], 10):.2f}); "
          f"nearest neighbour {np.mean(q['nnd']):.2f} body lengths; a fish and its nearest neighbour {np.mean(q['ang']):.0f} degrees apart; "
          f"slope {np.mean(q['pitch']):.0f} degrees; height {np.mean(q['y']):.2f} m, {-np.mean(q['z']):.1f} m behind the glass")
    for t in tv:
        c = np.array(inpic[n][t])
        print(f"   {t}: a fish in the picture {np.mean(c > 0):.0%} of the time, five or more {np.mean(c >= 5):.0%}, twenty or more {np.mean(c >= 20):.0%}; "
              f"middle {np.median(c):.0f}, most {c.max()}")
    print("   stopped by the last resort, per fish-minute:", s.report()["stopped per fish-minute"])
    o = np.array(own[n]) * 1e3
    print(f"   its own step: mean {o.mean():.3f} ms, median {np.median(o):.3f}, 99% {np.percentile(o, 99):.2f}, worst {o.max():.2f} ({s.n} fish)")
for n, q in both.items():
    q = np.array(q)
    print(f"{row['name']} and {n}: nearest fish of one to a fish of the other {q[:, 0].min():.2f} m at the least, {np.median(q[:, 0]):.2f} m at the middle; "
          f"{row['name']}s within 0.3 m of one: {q[:, 1].mean():.1f} at a time on average, most {q[:, 1].max():.0f}")
print("history:", getattr(w, "history", ""))
