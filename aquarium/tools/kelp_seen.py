"""What a viewer of the kelp forest can see of an animal: the plants' blades, the ledge and the boulders stand between it and the eye. For the counter
(aquarium/tools/encounters.py, through `SEEN` in aquarium/service/world/kelp.py) and for finding the moments to look at.

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_seen measure            # how much of each plant's column its drawn blades cover, by distance from its axis
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_seen count 20 --seed=1  # the counter's table with the plants hiding, and the big two's passes
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_seen passes 20 --seed=1 # only the big two's passes: when, which TV, how near, how big
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_seen lanes 12 --seed=1 [--shark=0.3 --seal=0.2]   # the same passes from their choice of places alone (cheap; for the weights)
    aquarium/tools/builder_cpu.sh python -m aquarium.tools.kelp_seen trace 20 --seed=1  # the real big two every half second while in a picture: where, how big, what hides them
                                                                                      # (the world as kelp_skins and kelp_world_film step it: their moments are these)

A plant is drawn as many blades round a bundle of stems (kelp_plant.py on kelp_motion.py's nodes). `measure` draws each plant alone through the TV that
sees it (kelp_look.cover, the drawing's own rasteriser, the blades cut out by their maps) and, for every point of the picture, works out how near its sight line
passes to the plant's axis (b, in shares of the column's radius, `set.tall`/`young`/`frond` in kelp.json). The share of those sight lines that meet a blade,
by b, is that plant's cover; kelp.json `seen.blades` holds it for each kind of plant. A sight line through several columns gets through each by (1 - cover).

An animal is hidden when less than `seen.blades.least` of it can be seen: five points from its snout to its tail, each by the product over the columns its sight
line crosses in front of it, the far forest's included (kelp_far.stands), and nothing at all where the ledge or a boulder is in the way.
"""
from __future__ import annotations

import json
import sys
from collections import Counter

import numpy as np

from aquarium.service.world import kelp as KW

ALONG = np.array([-.45, -.22, 0.0, .22, .45])          # points along an animal, shares of its length from its middle (+ toward the tail)


# ---------------------------------------------------------------------------------------------------------------- the sight line's test

class Sight:
    """The forest's columns, ready for many sight lines: the near plants (they go with the swell) and the far ones (still)."""

    def __init__(self, scene: dict, geo: dict | None = None):
        from aquarium.tools import kelp_far
        self.scene, self.geo = scene, geo if geo is not None else KW.geometry(scene)
        bl = scene["seen"]["blades"]
        self.at = np.asarray(bl["at"], float)
        c = self.geo["cols"]
        nt, ny = self.geo["tall"], len(scene["set"]["young"])
        which = ["near" if -c[k, 1] < bl["near_m"] else "tall" for k in range(nt)] + ["young"] * ny + ["frond"]
        self.cover = np.array([bl[w] for w in which], float)                       # (plants, bins)
        self.reach = self.at[-1]
        st = kelp_far.stands(scene)["plants"]
        self.far = np.column_stack([st[:, 0], st[:, 2], st[:, 1], st[:, 1] + st[:, 5]])   # x, z, foot, top
        self.far_r = float(bl["far_radius"])
        self.far_cover = np.asarray(bl["far"], float)
        self.least = float(bl["least"])

    def _through(self, eye, P, x, z, foot, top, r, cover, lean=None, sway=None):
        """(n,) share of the light from each point P that gets through these columns (vertical, at x, z, from foot to top, radius r)."""
        d = P - eye                                                              # (n, 3)
        h2 = np.maximum(d[:, 0] ** 2 + d[:, 2] ** 2, 1e-9)
        t = ((x[None] - eye[0]) * d[:, 0:1] + (z[None] - eye[2]) * d[:, 2:3]) / h2[:, None]      # (n, plants): where the line comes nearest the axis
        y = eye[1] + t * d[:, 1:2]
        if lean is not None:                                                     # the column's axis at that height: its lean and the swell's travel
            f = np.clip((y - foot[None]) / np.maximum(top - foot, 1e-6)[None], 0, 1)
            s = np.interp(f, self.geo["table"][:, 0], self.geo["table"][:, 1])
            ax = x[None] + lean[None] * np.minimum(1, 1.6 * f) ** 1.5 + s * sway[None, :, 0]
            az = z[None] + s * sway[None, :, 2]
            t = ((ax - eye[0]) * d[:, 0:1] + (az - eye[2]) * d[:, 2:3]) / h2[:, None]
            y = eye[1] + t * d[:, 1:2]
        else:
            ax, az = x[None], z[None]
        bx, bz = eye[0] + t * d[:, 0:1] - ax, eye[2] + t * d[:, 2:3] - az
        b = np.sqrt(bx * bx + bz * bz) / r[None]
        on = (t > 0) & (t < 1) & (b < self.reach) & (y > foot[None]) & (y < top[None])
        if not on.any():
            return np.ones(len(P))
        k = np.interp(b, self.at, np.arange(len(self.at)))                       # cover at b, this plant's own row
        lo = np.floor(k).astype(int)
        hi = np.minimum(lo + 1, len(self.at) - 1)
        w = k - lo
        rows = np.arange(cover.shape[0])[None] if cover.ndim == 2 else None
        if rows is not None:
            cv = cover[rows, lo] * (1 - w) + cover[rows, hi] * w
        else:
            cv = cover[lo] * (1 - w) + cover[hi] * w
        return np.prod(np.where(on, 1 - cv, 1.0), axis=1)

    def seen_share(self, eye, X, R, L, sway=None):
        """(n,) how much of each animal can be seen from this eye: its points' mean light through the blades; 0 where the ledge or a boulder hides its middle."""
        g = self.geo
        P = (X[:, None] + ALONG[None, :, None] * L[:, None, None] * R[:, None, :, 2]).reshape(-1, 3)
        c = g["cols"]
        sway = np.zeros((len(c), 3)) if sway is None else sway
        near = self._through(eye, P, c[:, 0], c[:, 1], c[:, 2], c[:, 3], c[:, 4], self.cover, c[:, 5], sway)
        f = self.far
        far = self._through(eye, P, f[:, 0], f[:, 1], f[:, 2], f[:, 3], np.full(len(f), self.far_r), self.far_cover)
        share = (near * far).reshape(len(X), len(ALONG)).mean(1)
        return np.where(self.rock(eye, X), 0.0, share)

    def rock(self, eye, X):
        """(n,) the ledge or a boulder between the eye and each place."""
        from aquarium.tools.encounters import behind
        g = self.geo
        f = np.linspace(.08, .97, 30)[None, :, None]
        p = eye[None, None] + f * (X[:, None] - eye[None, None])
        under = (p[..., 1] < KW.sea_floor(g, p[..., 0], p[..., 2]) - .02) & (p[..., 2] < -.2)
        b = g["balls"][:g["boulders"]]
        return under.any(1) | behind(eye, X, b[:, :3], np.stack([b[:, 3], b[:, 3] * b[:, 4], b[:, 3]], 1))


_SIGHT: dict = {}


def sight_of(world) -> Sight:
    key = id(world)
    if key not in _SIGHT:
        _SIGHT.clear()
        _SIGHT[key] = Sight(world.scene, world.geo)
    return _SIGHT[key]


def axes_of(world, X):
    """The bodies' axes and lengths for the counter's middles (which are where each body was written, in the cast's order, the hidden left out)."""
    b = world.b
    d = np.linalg.norm(X[:, None] - b.X[None], axis=2)
    i = np.argmin(d, axis=1)
    return b.R[i], world.L[i]


def hidden(world, eye, X) -> np.ndarray:
    """For the counter: which places are hidden, by rock, or by blades over all but `least` of the animal."""
    s = sight_of(world)
    R, L = axes_of(world, np.asarray(X, float))
    return s.seen_share(np.asarray(eye, float), np.asarray(X, float), R, L, world.stems.moved) < s.least


# ---------------------------------------------------------------------------------------------------------------- measuring the blades

def _raster(Pt, F, kind, uv, alpha, pane, size):
    from aquarium.tools import kelp_look as KL
    from aquarium.tools import scene_film as SF
    w, h = size
    eye, ll, right, up, toward, width, height, glass = SF.frame(pane)
    rel = eye - Pt
    k = rel @ toward
    hit = eye - rel * (glass / np.maximum(k, 1e-3))[:, None] - ll
    scr = np.ascontiguousarray(np.stack([hit @ right / width * w, (1 - hit @ up / height) * h], 1))
    zb, ids, bary = np.zeros((h, w)), np.full((h, w), -1, np.int64), np.zeros((h, w, 2))
    KL.cover(scr, np.ascontiguousarray(k), np.ascontiguousarray(F), np.ascontiguousarray(kind), np.ascontiguousarray(uv), alpha, zb, ids, bary)
    return ids >= 0


def _rays(pane, size):
    from aquarium.tools import scene_film as SF
    w, h = size
    eye, ll, right, up, toward, width, height, glass = SF.frame(pane)
    u, v = (np.arange(w) + .5) / w, 1 - (np.arange(h) + .5) / h
    G = ll[None, None] + right[None, None] * width * u[None, :, None] + up[None, None] * height * v[:, None, None]
    return eye, G - eye


def _profile(eye, D, hit, axis_y, axis_xz, r, foot, top, bins):
    """Cover by b/r of the sight lines (D, h x w x 3) that pass the column within reach, below `top` and above `foot`."""
    d = D.reshape(-1, 3)
    h2 = np.maximum(d[:, 0] ** 2 + d[:, 2] ** 2, 1e-9)
    c = axis_xz(np.full(len(d), .5 * (foot + top)))
    for _ in range(3):
        t = ((c[:, 0] - eye[0]) * d[:, 0] + (c[:, 1] - eye[2]) * d[:, 2]) / h2
        y = eye[1] + t * d[:, 1]
        c = axis_xz(y)
    b = np.hypot(eye[0] + t * d[:, 0] - c[:, 0], eye[2] + t * d[:, 2] - c[:, 1]) / r
    ok = (y > foot) & (y < top) & (t > 0)
    hv = hit.reshape(-1)
    out, n = [], []
    for a, z in zip(bins[:-1], bins[1:]):
        m = ok & (b >= a) & (b < z)
        out.append(float(hv[m].mean()) if m.sum() > 30 else float("nan"))
        n.append(int(m.sum()))
    return out, n


def _axis(Pp, foot, top):
    """The plant's own axis from its drawn points: the middle of its points in each band of height."""
    edges = np.linspace(foot, top, 25)
    mid = .5 * (edges[:-1] + edges[1:])
    cx, cz = [], []
    for a, z in zip(edges[:-1], edges[1:]):
        m = (Pp[:, 1] >= a) & (Pp[:, 1] < z)
        cx.append(np.median(Pp[m, 0]) if m.sum() > 5 else np.nan)
        cz.append(np.median(Pp[m, 2]) if m.sum() > 5 else np.nan)
    cx, cz = np.array(cx), np.array(cz)
    good = ~np.isnan(cx)
    cx, cz = np.interp(mid, mid[good], cx[good]), np.interp(mid, mid[good], cz[good])
    return lambda y: np.stack([np.interp(y, mid, cx), np.interp(y, mid, cz)], 1)


def measure(size=(960, 540), out=None, near=True):
    from aquarium.tools import kelp_far
    from aquarium.tools import kelp_look as KL
    from aquarium.tools import kelp_plant as P
    from aquarium.tools import kelp_plant_skin as S
    sc = KW.load()
    geo = KW.geometry(sc)
    bins = np.array([0, .25, .5, .75, 1.0, 1.25, 1.5, 1.75, 2.0])
    panes = KL._panes()
    forest = P.forest()
    maps = S.maps()
    rays = {s: _rays(p, size) for s, p in panes.items()}
    first = next(iter(panes.values()))
    mesh = P.build(forest, first["eye"], None, rock=False)
    alpha = KL.with_far(maps)["alpha"]
    fo = mesh["owner"][mesh["F"][:, 0]]
    rows = {}
    for k, c in enumerate(geo["cols"] if near else []):
        F = mesh["F"][fo == k]
        Pp = mesh["P"][np.unique(F)]
        axis = _axis(Pp, c[2], c[3])
        best = None
        for s, p in panes.items():
            hit = _raster(mesh["P"], F, mesh["kind"][fo == k], mesh["uv"], alpha, p, size)
            eye, D = rays[s]
            prof, n = _profile(eye, D, hit, None, axis, c[4], c[2], c[3], bins)
            if best is None or n[0] > best[1][0]:
                best = (prof, n, s)
        rows[k] = {"x": c[0], "behind": -c[1], "r": c[4], "cover": best[0], "n": best[1], "tv": best[2]}
        print(k, f"x {c[0]:.2f} behind {-c[1]:.2f} r {c[4]:.2f} on {best[2]}:", " ".join(f"{v:.2f}" for v in best[0]), " n", best[1][:5], flush=True)
    # the far forest: each kind of far plant by itself, 10 m behind the left TV
    from aquarium.tools import scene_film as SF
    pane = panes[next(iter(panes))]
    eye, D = rays[next(iter(panes))]
    e, ll, right, up, toward, width, height, glass = SF.frame(pane)
    mid = ll + right * width / 2 + up * height / 2 - e                        # 10 m behind the glass on the line through the picture's middle
    cx = float(e[0] + mid[0] * (e[2] + 10.0) / (e[2] - (e[2] + mid[2])))
    far = []
    for kind in range(kelp_far.KINDS_):
        for tall in (True, False):
            Q, F, uv, tint, where, leaf = kelp_far.plant(kind, kelp_far.TALL[tall], 1.0)
            foot = KW.sea_floor(geo, cx, -10.0) if tall else geo["ledge"][0] - geo["ledge"][1] * -10.0
            Qw = Q + [cx, float(foot), -10.0]
            hit = _raster(Qw, F, np.full(len(F), -1, np.int64), uv, alpha, pane, size)          # kind -1, as kelp_far.into adds them
            axis = _axis(Qw, float(foot), float(foot) + kelp_far.TALL[tall])
            prof, n = _profile(eye, D, hit, None, axis, .5, float(foot), float(foot) + kelp_far.TALL[tall], bins)
            far.append(prof)
            print("far", kind, tall, " ".join(f"{v:.2f}" for v in prof), " n", n[:5], flush=True)
    res = {"bins": bins.tolist(), "plants": rows, "far": far}
    if out:
        json.dump(res, open(out, "w"), indent=1)
    return res


# ---------------------------------------------------------------------------------------------------------------- the big two's passes

def apparent(pane, X, R, L):
    """How long each animal looks on this TV, as a share of its width (snout to tail through the eye, onto the glass)."""
    from aquarium.tools import scene_film as SF
    eye, ll, right, up, toward, width, height, glass = SF.frame(pane)
    out = []
    for e in (-.5, .5):
        p = X + e * L[:, None] * R[:, :, 2]
        rel = eye - p
        k = np.maximum(rel @ toward, 1e-3)
        hit = eye - rel * (glass / k)[:, None] - ll
        out.append(np.stack([hit @ right, hit @ up], 1))
    return np.linalg.norm(out[0] - out[1], axis=1) / width


class Passes:
    """The counter's `also`: each time the shark or the seal is in a TV, unhidden and at least a sixth of the width long, a pass begins; it ends
    when it is not. Kept: when, which TV, how long, how near at its nearest, how big at its biggest."""
    BIG = 1 / 6

    def __init__(self, panes):
        self.panes, self.on, self.done = panes, {}, []

    def __call__(self, world, seen, tally):
        b, names = world.b, [s["name"] for s in world.cast.species]
        for s, pane in self.panes.items():
            slots = set(int(i) for i in seen[s])
            for who in ("shark", "seal"):
                for i in np.arange(world.cast.n)[world.cast.slots(who)]:
                    i = int(i)
                    key = (s, who, i)
                    there = i in slots
                    size = float(apparent(pane, b.X[i:i + 1], b.R[i:i + 1], world.L[i:i + 1])[0]) if there else 0.0
                    big = there and size >= self.BIG
                    if big:
                        tally[f"{who} big in {s}"] += 1
                        p = self.on.setdefault(key, {"tv": s, "who": who, "from": world.t, "near": 99.0, "size": 0.0})
                        p["near"], p["size"], p["to"] = min(p["near"], -float(b.X[i, 2])), max(p["size"], size), world.t
                    elif key in self.on:
                        self.done.append(self.on.pop(key))
        del names

    def table(self, minutes):
        rows = self.done + list(self.on.values())
        hour = 60 / minutes
        out = {}
        for s in self.panes:
            for who in ("shark", "seal"):
                m = [p for p in rows if p["tv"] == s and p["who"] == who and p.get("to", p["from"]) - p["from"] >= 1.0]
                out[f"{who}, {s}"] = {"passes an hour (a second or more)": round(len(m) * hour, 1),
                                     "within 4 m, an hour": round(sum(p["near"] < 4 for p in m) * hour, 1),
                                     "seconds each (middle)": round(float(np.median([p["to"] - p["from"] for p in m])), 1) if m else 0,
                                     "nearest (middle), m": round(float(np.median([p["near"] for p in m])), 1) if m else 0,
                                     "biggest (middle), width": round(float(np.median([p["size"] for p in m])), 2) if m else 0}
        return out, rows


def count(minutes, seed, passes_only=False):
    from aquarium.tools import encounters as E
    sc = KW.load()
    panes = E.panes_of(sc)
    ps = Passes(panes)
    r = E.run(KW.World, minutes, seed, panes=panes, hidden=hidden, also=ps)
    if not passes_only:
        E.show([r], md=True)
    tab, rows = ps.table(minutes)
    for k, v in tab.items():
        print(f"{k:<26}", "; ".join(f"{a} {b}" for a, b in v.items()))
    for p in sorted(rows, key=lambda p: p["from"]):
        if p.get("to", p["from"]) - p["from"] >= 1.0:
            print(f"  {p['who']:<6} {p['tv']:<13} {p['from']:7.1f} to {p.get('to', p['from']):7.1f} s  nearest {p['near']:.1f} m  biggest {p['size']:.2f} of the width")
    return r, tab, rows


def lanes(hours, seed, house=None, quiet=False):
    """How often each of the big two passes a TV unhidden and a sixth of its width or more, from its choice of places alone: the world's own places
    (lifted off the rock as the world lifts them), its open ways and Travel.next's rule, but straight legs at `range.go` m/s and no breathing. Cheap
    (hours of it in a minute), for setting the weights; the world's count says what really happens. house: {name: weight of its places by the house}."""
    from aquarium.tools import encounters as E
    sc = KW.load()
    w = KW.World(None, seed)
    s, panes, rng = sight_of(w), E.panes_of(sc), np.random.default_rng(seed)
    q = {**E.NUMBERS, **sc.get("seen", {})}
    res = {}
    for who in ("shark", "seal"):
        i = int(np.arange(w.cast.n)[w.cast.slots(who)][0])
        k, row = int(w.life.kind[i]), w.cast.by_name[who]
        r, L = row["range"], float(w.L[i])
        ln = w.lanes[k].copy()
        if house and who in house:
            ln[ln[:, 4] > 0, 3] = house[who]
        room = .5 * w.life.clear[i] + w.life.high[i]
        ok_way = np.array([[w.open_way(a, b, room) for b in ln[:, :3]] for a in ln[:, :3]])
        at = int(rng.integers(len(ln)))
        X, f = ln[at, :3].copy(), np.array([1.0, 0, 0])
        t, dt, on, passes, inpic = 0.0, .5, {}, [], Counter()
        while t < hours * 3600:
            way = ln[:, :3] - X
            d = np.linalg.norm(way, axis=1)
            ang = np.degrees(np.arccos(np.clip((way[:, [0, 2]] @ f[[0, 2]]) / np.maximum(np.hypot(way[:, 0], way[:, 2]) * max(np.hypot(f[0], f[2]), 1e-6), 1e-6), -1, 1)))
            far = d >= r["hop_m"][0]
            ok = far & (d <= r["hop_m"][1])
            clear = ok_way[at]
            ok = ok & clear if (ok & clear).any() else far & clear if (far & clear).any() else far
            p = np.where(ok, ln[:, 3] / (1 + (ang / r["ahead_deg"]) ** 4), 0.0)
            at = int(rng.choice(len(ln), p=p / p.sum()))
            speed = float(rng.uniform(*r["go"]))
            while np.linalg.norm(ln[at, :3] - X) > r["arrive_m"] and t < hours * 3600:
                f = (ln[at, :3] - X) / np.linalg.norm(ln[at, :3] - X)
                X = X + f * speed * dt
                t += dt
                R = np.zeros((1, 3, 3))
                R[0, :, 2] = -f
                for tv, pane in panes.items():
                    there, _ = E.picture(X[None], np.array([L / 2]), pane, q["squash"], q["sight"])
                    big = False
                    if there[0]:
                        inpic[tv] += 1
                        eye = np.asarray(pane["eye"], float)
                        if s.seen_share(eye, X[None], R, np.array([L]))[0] >= s.least and apparent(pane, X[None], R, np.array([L]))[0] >= Passes.BIG:
                            big = True
                    if big:
                        on.setdefault(tv, [t, t, 99.0])
                        on[tv][1], on[tv][2] = t, min(on[tv][2], -float(X[2]))
                    elif tv in on:
                        a, b, near = on.pop(tv)
                        if b - a >= 1.0:
                            passes.append((tv, a, b, near))
        res[who] = {tv: {"passes an hour": round(sum(p[0] == tv for p in passes) / hours, 1),
                         "seconds each (middle)": round(float(np.median([p[2] - p[1] for p in passes if p[0] == tv])), 1) if any(p[0] == tv for p in passes) else 0,
                         "nearest (middle), m": round(float(np.median([p[3] for p in passes if p[0] == tv])), 1) if any(p[0] == tv for p in passes) else 0,
                         "in the picture at all, share": round(inpic[tv] * dt / (hours * 3600), 3)} for tv in panes}
        if not quiet:
            for tv, v in res[who].items():
                print(f"{who:<6} {tv:<13}", "; ".join(f"{a} {b}" for a, b in v.items()), flush=True)
    return res


def trace(minutes, seed):
    """The real world's big two every half second while in a TV's picture: where, doing what, how big, and what hides them (rock, or the blades' share)."""
    from aquarium.tools import encounters as E
    sc = KW.load()
    panes = E.panes_of(sc)
    q = {**E.NUMBERS, **sc.get("seen", {})}
    w = KW.World(None, seed, E.PN.as_views(panes))
    s = sight_of(w)
    who = {n: int(np.arange(w.cast.n)[w.cast.slots(n)][0]) for n in ("shark", "seal")}
    for n in range(int(minutes * 3600)):
        w.step()
        if n % 30:
            continue
        for name, i in who.items():
            X, R, L = w.b.X[i:i + 1], w.b.R[i:i + 1], w.L[i:i + 1]
            for tv, pane in panes.items():
                there, deep = E.picture(X, L / 2, pane, q["squash"], q["sight"])
                if there[0]:
                    eye = np.asarray(pane["eye"], float)
                    rock = bool(s.rock(eye, X)[0])
                    share = float(s.seen_share(eye, X, R, L, w.stems.moved)[0])
                    print(f"{w.t:7.1f} {name:<5} {tv:<12} x {X[0, 0]:6.2f} y {X[0, 1]:5.2f} z {X[0, 2]:6.2f} {w.life.on[i] or '-':<8} size {apparent(pane, X, R, L)[0]:.2f}"
                          f" rock {int(rock)} light {share:.2f}", flush=True)


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict(x[2:].split("=", 1) for x in sys.argv[1:] if x.startswith("--") and "=" in x)
    if not a:
        raise SystemExit(__doc__)
    if a[0] == "measure":
        measure(out=opt.get("out"), near="--far" not in sys.argv)
    elif a[0] == "trace":
        trace(float(a[1]) if len(a) > 1 else 5.0, int(opt.get("seed", "1")))
    elif a[0] == "lanes":
        house = {who: float(opt[who]) for who in ("shark", "seal") if who in opt}
        for s in opt.get("seed", "1").split(","):
            print("seed", s, "house weights", house or "as in kelp.json")
            lanes(float(a[1]) if len(a) > 1 else 12.0, int(s), house)
    elif a[0] in ("count", "passes"):
        for s in opt.get("seed", "1").split(","):
            count(float(a[1]) if len(a) > 1 else 20.0, int(s), a[0] == "passes")


if __name__ == "__main__":
    main()
