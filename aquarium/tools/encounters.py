"""What a scene shows, measured: run its world for an hour of its own time without drawing and count what each TV would have seen. Nothing in a
world schedules any of it and no animal knows where the TVs are: this is how a scene file's numbers are judged and tuned (the numbers, never the outcome).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.encounters cichlid [minutes=60] [--seed=1,2,3] [--night=0] [--scene=PATH] [--md] [--json=OUT.json]

The scene is a view's name (its record in aquarium/exhibits/, else aquarium/service/world/<name>.py) or "module:Class". Its file's `seen` holds the numbers:

    "seen": {"close": 0.12,       metres behind the glass: nearer than this an animal is close
             "squash": 1.36,      how much nearer the glass things look than they are (a tank: tank_shell.K); 1 without it
             "sight": 7.7,        metres of water through which one can still be made out; without it, any
             "moving_bl": 0.3,    lengths a second: faster than this it is going somewhere
             "meet": 0.0,         metres between two animals, end to end, that counts as together
             "crowd": ["tetra"]}  the many: counted, but apart from the rest

What needs more than numbers a scene gives as functions, in its module's `SEEN` (a dict) or to run():
    project(X, pane) -> (x, y, deep)      where places are seen on the glass (metres from its lower left corner) and how far behind it: a dome
    hidden(world, eye, X) -> (n,) bool    behind something: `behind` below does ellipsoids
    also(world, seen, tally)              its own counts, twice a second: seen {screen: slots in the picture}; tally[name] += 1 becomes a share of the time
    bodies(world) -> base.Bodies          for a world that is not base.World

Twice a second. "In the picture" is an animal's middle, widened by half its size, through the eye, on the TV's glass. Rock and plants hide nobody unless `hidden` says so.
"""
from __future__ import annotations

import importlib
import json
import sys
import time
from collections import Counter, defaultdict

import numpy as np

from aquarium.service import panes as PN
from aquarium.service.world.tanks import windows

EVERY = 30                                       # ticks between two looks: twice a second
NUMBERS = {"close": 1.0, "squash": 1.0, "sight": None, "moving_bl": .3, "meet": 0.0, "crowd": ()}


def find(name: str):
    """(the World class, what its module's SEEN adds, its scene's name) of a view's name, or of "module:Class"."""
    if ":" in name:
        module, cls = name.split(":")
    else:
        from aquarium.service import config
        e = config.EXHIBITS.get(name)
        module, cls = e.world.split(":") if e else (f"aquarium.service.world.{name.replace('-', '_')}", "World")
    m = importlib.import_module(module)
    return getattr(m, cls), getattr(m, "SEEN", {}), name


def panes_of(scene: dict) -> dict[str, dict]:
    """The room's TVs, left to right, each seen by the scene's own eye: its file's (`eye_back`, `eye_drop`, `eye_strength`, or `eye` {back, drop}), else
    somebody standing in front of it. A Lab screen that shows the same glass is left out."""
    eye = scene.get("eye") if isinstance(scene.get("eye"), dict) else {k[4:]: scene[k] for k in ("eye_back", "eye_drop", "eye_strength") if k in scene}
    if "back" not in eye:
        from aquarium.service.world import tank_shell
        got = tank_shell.panes()
    else:
        got = PN.panes(scale=float(scene.get("scale", 1.0)), eye_back=eye["back"], eye_drop=eye["drop"], strength=eye.get("strength"))
    first = [w[0] for w in windows(PN.as_views(got))]
    return {next(s for s, p in got.items() if np.allclose(p["ll"], v["ll"]) and np.allclose(p["eye"], v["eye"])): next(
        p for p in got.values() if np.allclose(p["ll"], v["ll"]) and np.allclose(p["eye"], v["eye"])) for v in first}


def _frame(pane):
    ll = np.asarray(pane["ll"], float)
    right, up = (np.asarray(pane[k], float) - ll for k in ("lr", "ul"))
    w, h = np.linalg.norm(right), np.linalg.norm(up)
    right, up = right / w, up / h
    return ll, right, up, np.cross(right, up), w, h


def behind(eye, X, centres, radii) -> np.ndarray:
    """Which places have one of these ellipsoids (axes along the world's) between them and the eye."""
    X, d = np.asarray(X, float), np.asarray(X, float) - eye
    o, v = (eye - centres[None]) / radii[None], d[:, None] / radii[None]
    a, b, c = (v * v).sum(2), (o * v).sum(2), (o * o).sum(2) - 1
    disc = b * b - a * c
    t = (-b - np.sqrt(np.maximum(disc, 0))) / np.maximum(a, 1e-12)
    return ((disc > 0) & (t > 0) & (t < .985)).any(1)


def picture(X, half, pane, squash=1.0, sight=None, project=None):
    """(which are in this TV's picture, how far each is behind the glass)."""
    ll, right, up, out, w, h = _frame(pane)
    eye = np.asarray(pane["eye"], float)
    glass = float((eye - ll) @ out)
    deep = (ll - X) @ out                                             # behind the glass, where it truly is
    shown = X + np.outer(deep * (1 - 1 / squash), out)
    rel = eye - shown
    k = np.maximum(rel @ out, 1e-3)
    if project is None:
        hit = eye - rel * (glass / k)[:, None] - ll
        x, y = hit @ right, hit @ up
    else:
        x, y, deep = project(X, pane)
    grow = half * glass / k
    there = (x > -grow) & (x < w + grow) & (y > -.5 * grow) & (y < h + .5 * grow) & (deep > 0)
    if sight is not None:
        there &= np.linalg.norm(rel, axis=1) * (1 - glass / k) < sight
    return there, deep


class _Tv:
    def __init__(self):
        self.share, self.kinds, self.new, self.does = Counter(), Counter(), Counter(), Counter()
        self.run, self.longest = Counter(), Counter()
        self.close, self.since, self.stay, self.many, self.did = set(), {}, defaultdict(list), defaultdict(list), set()

    def streak(self, name, empty):
        self.run[name] = self.run[name] + 1 if empty else 0
        self.longest[name] = max(self.longest[name], self.run[name])


def run(World, minutes=60.0, seed=1, night=0.0, scene=None, *, panes=None, project=None, hidden=None, also=None, bodies=None, **numbers) -> dict:
    """The table. numbers: any of NUMBERS, over the file's own."""
    if panes is None:
        first = json.loads(open(scene).read()) if isinstance(scene, str) else scene
        panes = panes_of(first or _file(World))
    w = World(None, seed, PN.as_views(panes), night=night, **({"scene": scene} if scene is not None else {}))
    sc = getattr(w, "scene", None) or getattr(w.cast, "scene", {})
    q = {**NUMBERS, **sc.get("seen", {}), **numbers}
    look, crowd = bodies or type(w).bodies, set(q["crowd"])
    tv, tally = {s: _Tv() for s in panes}, Counter()
    was, looks, began = {}, 0, time.thread_time()
    for n in range(int(minutes * 3600)):
        w.step()
        if n % EVERY:
            continue
        looks += 1
        b = look(w)
        X, kind = np.asarray(b.X, float), np.asarray(b.kind, object)
        few = ~np.isin(kind, list(crowd))
        speed = np.array([np.linalg.norm(x - was[i]) if i in was else 0.0 for i, x in zip(b.slot.tolist(), X)]) * 60 / EVERY / np.maximum(2 * b.half, 1e-6)
        was = dict(zip(b.slot.tolist(), X.copy()))
        seen = {}
        for s, p in panes.items():
            t = tv[s]
            there, deep = picture(X, b.half, p, q["squash"], q["sight"], project)
            if hidden is not None:
                there &= ~hidden(w, np.asarray(p["eye"], float), X)
            seen[s] = b.slot[there]
            one, near, going = there & few, there & (deep < q["close"]), there & (speed > q["moving_bl"])
            ids = np.flatnonzero(one)
            gap = np.linalg.norm(X[ids][:, None] - X[ids][None], axis=2) - b.half[ids][:, None] - b.half[ids][None] - q["meet"] + 9e9 * np.eye(len(ids))
            unlike = kind[ids][:, None] != kind[ids][None]
            for name, yes in (("an animal in the picture", there.any()), ("one that is not of the crowd", one.any()), ("one close to the glass", near.any()),
                              ("one going somewhere", going.any()), ("two or more", one.sum() > 1), ("two kinds", len(set(kind[there])) > 1),
                              ("two together", (gap < 0).any()), ("two kinds together", ((gap < 0) & unlike).any())):
                t.share[name] += bool(yes)
            t.streak("no animal", not there.any())
            t.streak("only the crowd, or none", not one.any())
            t.streak("nothing going anywhere", not going.any())
            t.many[""].append(int(there.sum()))
            for name in set(kind):
                count = int((there & (kind == name)).sum())
                t.kinds[name] += count > 0
                t.many[name].append(count)
            close = set(b.slot[near & few].tolist())
            t.new.update(kind[np.isin(b.slot, list(close - t.close))].tolist())
            t.close = close
            now = {int(b.slot[i]): kind[i] for i in ids}
            for i in [i for i in t.since if i not in now]:
                start, name = t.since.pop(i)
                t.stay[name].append(w.t - start)
            for i, name in now.items():
                t.since.setdefault(i, (w.t, name))
            did = {(int(b.slot[i]), f"{kind[i]} {b.doing[i]}") for i in np.flatnonzero(there) if b.doing[i]}
            t.does.update(word for _, word in did - t.did)
            t.did = did
        if also is not None:
            also(w, seen, tally)
    for t in tv.values():                                             # those still there: as long as they have been so far
        for start, name in t.since.values():
            t.stay[name].append(w.t - start)
    ten, hour, half = 10 / minutes, 60 / minutes, EVERY / 60
    out = {"minutes": minutes, "seed": seed, "night": night, "animals": w.cast.n, "numbers": q, "processor s": round(time.thread_time() - began), "tv": {},
           "per hour": {k: round(v * hour, 1) for k, v in sorted(getattr(w, "counts", {}).items())}, "touched": w.touched() if callable(getattr(w, "touched", None)) else {},
           "also": {k: round(v / looks, 3) for k, v in sorted(tally.items())}}
    for s, t in tv.items():
        out["tv"][s] = {
            **{k: round(v / looks, 3) for k, v in t.share.items()},
            **{f"longest with {k} s": v * half for k, v in t.longest.items()},
            "in the picture, middle and most": [float(np.median(t.many[""])), max(t.many[""])],
            "share of the time, by kind": {k: round(v / looks, 2) for k, v in sorted(t.kinds.items())},
            "how many of a kind, middle and most": {k: [float(np.median(v)), max(v)] for k, v in sorted(t.many.items()) if k},
            "close visits per 10 min": {k: round(v * ten, 1) for k, v in sorted(t.new.items())},
            "visits per hour, and seconds each (middle, longest)": {k: [round(len(v) * hour, 1), round(float(np.median(v)), 1), round(max(v), 1)] for k, v in sorted(t.stay.items())},
            "seen doing, per hour": {k: round(v * hour, 1) for k, v in sorted(t.does.items())}}
    return out


def _file(World) -> dict:
    """A world's numbers before it is made: its Cast's file, for the eye."""
    from aquarium.service.world import base
    cast = getattr(World, "Cast", None)
    if isinstance(cast, type) and issubclass(cast, base.Cast) and cast.view and (base.SCENES / f"{cast.view}.json").is_file():
        return base.read(cast.view)
    path = getattr(sys.modules[World.__module__], "SCENE", None)
    return json.loads(open(path).read()) if path else {}


def show(results: list[dict], md=False) -> None:
    """A column for each TV of each run."""
    r = results[0]
    print(f"{r['minutes']:g} minutes of the world, night {r['night']:g}, {r['animals']} animals; seen by {r['numbers']}")
    for x in results:
        print(f"seed {x['seed']}: per hour {x['per hour']}; touched {x['touched']}; also {x['also']}; {x['processor s']} s of processor")
    cols = [(f"{s.removesuffix('-screen')} {x['seed']}", t) for x in results for s, t in x["tv"].items()]

    def say(k, v):
        if isinstance(v, dict):
            return ", ".join(f"{a} {'/'.join(f'{c:g}' for c in b) if isinstance(b, list) else b}" for a, b in v.items()) or "none"
        return f"{v[0]:g}, {v[1]:g}" if isinstance(v, list) else f"{v:.0f}" if k.startswith("longest") else f"{v:.0%}"
    if md:
        print("| | " + " | ".join(c for c, _ in cols) + " |\n|" + "---|" * (len(cols) + 1))
    for k in cols[0][1]:
        cells = [say(k, t[k]) for _, t in cols]
        if md:
            print(f"| {k} | " + " | ".join(cells) + " |")
        elif isinstance(cols[0][1][k], dict):
            print(f"  {k}")
            for (c, _), v in zip(cols, cells):
                print(f"      {c:<10} {v}")
        else:
            print(f"  {k:<40}" + "".join(f"{c}: {v:<12}" for (c, _), v in zip(cols, cells)))


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    if not a:
        raise SystemExit(__doc__)
    World, more, _ = find(a[0])
    got = [run(World, float(a[1]) if len(a) > 1 else 60.0, int(s), float(opt.get("night", 0)), opt.get("scene"), **more) for s in opt.get("seed", "1").split(",")]
    show(got, "--md" in sys.argv)
    if "json" in opt:
        with open(opt["json"], "w") as f:
            json.dump(got, f, indent=1)


if __name__ == "__main__":
    main()
