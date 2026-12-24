"""The terrarium's two enclosures as plain grey solids through the real TVs, without Unreal: for arranging the set (24 Dec 2026).

    chrt -i 0 taskset -c 14-19 nice -n 19 env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=. \
        ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.terrarium_sketch [--width 640] [--empty] [--raise 0.0] [--strength 0.5] [--out x.jpg]

A zoo enclosure behind each TV, life size, dressed as an Amazon riverbank with a pool over the bottom third of the glass. South (the left TV)
has the boa and turtles; north (the right TV) turtles, fish and frogs. Rays from the room's eye through each pane (aquarium/service/views.py)
against flat walls, ellipsoids, capsules and a ground that is one height function per enclosure. Below the waterline a ray bends at the glass
as light does (1.33), so the pool is as deep and as wide as it will look; from above, the surface is a half mirror. Prints each window's shares.

Each enclosure has its own frame: u to the viewer's right from the middle of its pane, y up from the pane's middle, d back from the glass.
The glass stands RETURN behind the pane, in a dark return. Every number of the layout is a constant in this file for now.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from aquarium.service import panes as service_panes
from aquarium.tools.common import renders

SCREENS = ("south-screen", "north-screen")          # the left TV, the right TV
WATER_SHARE = 1 / 3                                  # of the pane's height, from its bottom edge (the owner's brief: the bottom third)
EYE_RAISE = 0.20                                     # the eye above the room's own point, so that the pool's surface is seen as a surface
# The view's eye, written once (until aquarium/scene/terrarium.json exists): what aquarium/service/panes.py is given. 2.50 m back is the room's
# own distance; 0.135 m above the pane's middle is the room's own height (0.065 below the middle) raised by EYE_RAISE.
EYE_BACK = 2.50
EYE_DROP = -0.135
RETURN = 0.05                                        # the dark return between the pane and the glass
N_WATER = 1.33
MURK = 0.85                                          # of a thing's light lost per metre of pool water (tea-coloured, clear)
VEIL = 0.13                                          # the water's own grey
FLOOR, WATER, SURFACE, SET, WALL, RIM, ANIMAL, LAMP, SECTION = range(9)
ALBEDO = {FLOOR: .40, SET: .33, WALL: .60, RIM: .07, ANIMAL: .78, LAMP: 1.0, SECTION: .22}

# ---------------------------------------------------------------------------------------------------------------------------------------
# The layout. One record per enclosure; `side` is the wall its window looks towards (the room's eye stands between the TVs).


def _smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def _ground(s, land, deep, slope, cut=0.05):
    """Height above the waterline, from the distance s inland of the water's edge: a cut bank, then land rising; a shelf, then the pool's floor."""
    up = cut * _smooth(s / 0.05) + land * _smooth((s - 0.04) / 0.7)
    down = -cut * _smooth(-s / 0.05) - np.minimum(deep - cut, slope * np.maximum(-s - 0.03, 0))
    return np.where(s >= 0, up, down)


def edge_south(u):
    """Where the water ends, metres behind the glass, across the enclosure: a cove at the back on the left, the bank coming forward to the
    glass on the right."""
    return 0.12 + 1.02 * _smooth((0.42 - u) / 0.95) + 0.16 * np.exp(-((u + 0.80) / 0.35) ** 2)


def edge_north(u):
    """A pool the whole width of the glass, a sand beach coming forward on the right, a low back bank."""
    return 1.18 - 0.66 * _smooth((u - 0.05) / 0.95) + 0.10 * np.sin(3.1 * u + 0.4)


LOG_LOW, LOG_HIGH, LOG_R = (-0.20, -0.05, 0.36), (0.62, 0.21, 0.47), 0.14      # the south pool's log: (u, above the waterline, behind the glass) of its axis at each end; its radius
SOUTH = {
    "name": "south (left TV): the boa and turtles", "side": -1,
    "back": 1.45, "ceiling": 0.80,
    "left": (-0.90, -1.22), "right": (0.92, 1.00),                    # each wall's u at the glass and at the back wall: the far wall splays out
    "edge": edge_south, "land": 0.16, "deep": 0.46, "slope": 0.62,
    "lamps": [((0.26, 0.46, 0.50), 1.5), ((-0.55, 0.74, 0.95), 0.9)],  # (u, y, d), strength: the basking lamp over the log, the plant lamp
}
NORTH = {
    "name": "north (right TV): turtles, fish and frogs", "side": 1,
    "back": 1.60, "ceiling": 0.80,
    "left": (-0.92, -1.00), "right": (0.90, 1.26),
    "edge": edge_north, "land": 0.13, "deep": 0.50, "slope": 0.55,
    "lamps": [((0.52, 0.47, 0.72), 1.5), ((-0.30, 0.74, 1.05), 0.9)],
}


def _cap(a, b, r, cls=SET):
    return {"k": "cap", "a": np.array(a, float), "b": np.array(b, float), "r": r, "cls": cls}


def _ell(c, r, cls=SET, yaw=0.0, pitch=0.0):
    cy, sy, cp, sp = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch)
    rot = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]) @ np.array([[cp, -sp, 0], [sp, cp, 0], [0, 0, 1]])
    return {"k": "ell", "c": np.array(c, float), "r": np.array(r, float), "rot": rot, "cls": cls}


def _quad(p, e1, e2, cls=WALL):
    return {"k": "quad", "p": np.array(p, float), "e1": np.array(e1, float), "e2": np.array(e2, float), "cls": cls}


def _turtle(at, yaw=0.0, pitch=0.0, size=0.36):
    """A stand-in: a shell `size` long, a head on a short neck. `at` is the middle of the shell."""
    at = np.array(at, float)
    f = np.array([np.cos(yaw) * np.cos(pitch), np.sin(pitch), -np.sin(yaw) * np.cos(pitch)])
    return [_ell(at, (size / 2, size * 0.19, size * 0.38), ANIMAL, yaw, pitch),
            _cap(at + f * size * 0.42, at + f * size * 0.62 + (0, size * 0.04, 0), size * 0.055, ANIMAL)]


def _coil(mid, along, radius, tube, n=14):
    """The boa at rest: loops laid over a branch that runs along `along`, hanging lower at each side, the head in the middle."""
    mid, along = np.array(mid, float), np.array(along, float) / np.linalg.norm(along)
    side = np.cross((0, 1, 0), along)
    out = []
    for k, (rad, lift) in enumerate(((radius, 0.0), (radius * 0.70, tube * 1.1), (radius * 0.40, tube * 2.0))):
        pts = []
        for a in np.linspace(0, 2 * np.pi, n + 1):
            off = rad * np.sin(a)
            pts.append(mid + along * rad * np.cos(a) + side * off + (0, lift + tube - 0.45 * off * off / max(radius, 1e-6), 0))
        out += [_cap(p, q, tube * (1 - 0.1 * k), ANIMAL) for p, q in zip(pts[:-1], pts[1:])]
    out.append(_ell(mid + (0, tube * 3.3, 0) + along * 0.02, (tube * 1.5, tube * 0.8, tube * 1.0), ANIMAL))
    return out


def _fish(at, n, spread, size, seed):
    rng = np.random.default_rng(seed)
    return [_ell(np.array(at) + rng.uniform(-1, 1, 3) * spread, (size / 2, size * 0.42, size * 0.12), ANIMAL, rng.uniform(-0.5, 0.5)) for _ in range(n)]


def _plant(at, size, n, seed, lean=0.0):
    """A clump as broad leaves: thin ellipsoids fanned about a foot."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        yaw, tilt = rng.uniform(0, 2 * np.pi), rng.uniform(0.5, 1.25)
        reach = size * rng.uniform(0.55, 1.0)
        tip = np.array([np.cos(yaw) * np.cos(tilt) + lean, np.sin(tilt), np.sin(yaw) * np.cos(tilt)]) * reach
        out.append(_ell(np.array(at) + tip * 0.62, (reach * 0.42, reach * 0.035, reach * 0.20), SET, -yaw, tilt * 0.75))
    return out


def _vines(at, width, n, top, seed):
    """Thin hanging roots down the back wall, from `top` above the waterline to near the water."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        u = at[0] + rng.uniform(-0.5, 0.5) * width
        out.append(_cap((u, at[1] + top, at[2]), (u + rng.uniform(-0.08, 0.08), at[1] + rng.uniform(0.02, 0.30), at[2] + rng.uniform(0.0, 0.12)), rng.uniform(0.008, 0.016)))
    return out


def solids(e: dict, wl: float, animals: bool = True) -> list[dict]:
    """Everything but the ground, in the enclosure's own frame (u, y, -d)."""
    def at(u, h, d):                                 # h above the waterline
        return np.array([u, wl + h, -d])
    B, C = e["back"], e["ceiling"]
    (l0, l1), (r0, r1) = e["left"], e["right"]
    low = wl - e["deep"] - 0.3
    out = [_quad((l0, low, 0), (l1 - l0, 0, -B), (0, C - low, 0)), _quad((r0, low, 0), (r1 - r0, 0, -B), (0, C - low, 0)),
           _quad((l1, low, -B), (r1 - l1, 0, 0), (0, C - low, 0)), _quad((l1 - .5, C, 0), (r1 - l1 + 1, 0, 0), (0, 0, -B))]
    if e is SOUTH:
        out += [
            # the basking log: from the bank on the right down to the pool, side-on to the glass, 28 cm thick (a grown turtle is 27 cm wide).
            # Run 2, motion: its low end stands 9 cm out of the water as a rounded lip over 0.34 m of water (it was sunk, and before that a
            # thin ramp): the film's turtles hang on a lip, heave up and tip over it. LOG_LOW and LOG_HIGH are read by terrarium_motion.
            _cap(at(*LOG_HIGH), at(*LOG_LOW), LOG_R), _cap(at(*LOG_HIGH), at(0.80, 0.24, 0.30), 0.125),
            _cap(at(0.36, 0.14, 0.57), at(0.26, 0.50, 0.74), 0.035),                                   # a broken limb standing up from its far side
            # the boa's branch: level, from the far wall's corner across the cove
            _cap(at(-1.12, 0.36, 1.12), at(0.22, 0.33, 0.62), 0.036), _cap(at(-0.50, 0.35, 0.88), at(-0.74, 0.62, 0.70), 0.022),
            _cap(at(-0.05, 0.34, 0.72), at(0.30, 0.66, 1.30), 0.030),
            # roots from the back wall into the cove, and a sunk branch on the floor
            _cap(at(-0.92, 0.50, 1.40), at(-0.70, -0.30, 1.02), 0.050), _cap(at(-0.78, 0.30, 1.42), at(-0.40, -0.26, 1.12), 0.035),
            _cap(at(-1.08, 0.20, 1.30), at(-0.95, -0.34, 0.80), 0.040), _cap(at(-0.60, -0.36, 0.34), at(0.02, -0.30, 0.20), 0.030),
            # rocks at the water's edge and on the floor
            _ell(at(0.36, 0.02, 0.26), (0.13, 0.08, 0.10)), _ell(at(-0.30, -0.36, 0.52), (0.14, 0.07, 0.11)),
            _ell(at(-0.72, -0.30, 0.72), (0.10, 0.06, 0.09)), _ell(at(0.05, 0.03, 1.12), (0.16, 0.09, 0.12)),
        ]
        out += _plant(at(0.66, 0.10, 0.22), 0.42, 7, 3) + _plant(at(0.30, 0.14, 1.25), 0.50, 9, 5) + _plant(at(-0.55, 0.14, 1.36), 0.42, 8, 7)
        out += _plant(at(0.85, 0.16, 0.95), 0.55, 8, 9) + _plant(at(-0.74, 0.62, 0.70), 0.16, 6, 11)       # the last: a bromeliad on the branch
        out += _plant(at(-0.20, 0.50, 1.40), 0.36, 8, 13) + _plant(at(0.55, 0.62, 1.40), 0.40, 8, 15) + _plant(at(-1.02, 0.56, 1.20), 0.34, 7, 17, lean=0.3)
        out += _plant(at(0.10, 0.80, 1.42), 0.30, 7, 19) + _vines(at(-0.45, 0.0, 1.38), 0.9, 5, C - wl, 41)
        if animals:
            out += _coil(at(-0.36, 0.36 + 0.036, 0.845), (1.34, -0.03, 0.50), 0.14, 0.032)
            out += _turtle(at(0.44, 0.345, 0.446), yaw=0.13, pitch=0.30)                                 # basking, up on the log
            out += _turtle(at(-0.30, 0.03, 0.347), yaw=0.13, pitch=0.75)                               # half out, hanging on the log's lip
            out += _turtle(at(-0.62, -0.11, 0.62), yaw=2.6, pitch=0.25, size=0.30)                      # in the cove, coming up for air
            out += _fish(at(-0.42, -0.14, 0.40), 12, (0.26, 0.06, 0.14), 0.05, 35)                      # tetras (the owner's line has none here)
    else:
        out += [
            # a stump and its arching root standing in the pool, left of the middle
            _cap(at(-0.36, -0.44, 0.60), at(-0.30, 0.22, 0.66), 0.085), _cap(at(-0.30, 0.10, 0.66), at(0.10, -0.40, 0.42), 0.040),
            _cap(at(-0.34, 0.05, 0.66), at(-0.72, -0.42, 0.80), 0.045), _cap(at(-0.30, 0.16, 0.66), at(-0.20, -0.40, 1.02), 0.035),
            # a long limb fallen from the beach into the water, running away from the glass
            _cap(at(0.72, 0.16, 0.34), at(0.16, -0.26, 1.00), 0.060),
            # the rock of the far wall: a shelf with a trickle, and blocks at the beach
            _ell(at(1.08, 0.24, 1.22), (0.20, 0.15, 0.22)), _ell(at(1.00, 0.16, 0.96), (0.16, 0.11, 0.18)), _ell(at(1.14, 0.44, 1.10), (0.14, 0.10, 0.16)), _ell(at(0.98, 0.07, 0.70), (0.16, 0.10, 0.20)), _ell(at(0.62, 0.05, 1.42), (0.24, 0.13, 0.16)),
            _ell(at(-0.66, -0.40, 0.36), (0.15, 0.08, 0.11)), _ell(at(0.20, -0.42, 0.62), (0.11, 0.06, 0.09)),
            # roots hanging down the back wall on the left
            _cap(at(-0.80, 0.62, 1.56), at(-0.70, -0.20, 1.30), 0.040), _cap(at(-0.52, 0.56, 1.57), at(-0.45, -0.05, 1.36), 0.030),
        ]
        out += _plant(at(-0.62, 0.12, 1.45), 0.50, 9, 21) + _plant(at(0.10, 0.12, 1.50), 0.40, 7, 23) + _plant(at(0.95, 0.38, 1.20), 0.34, 7, 25, lean=-0.3)
        out += _plant(at(0.84, 0.09, 0.24), 0.30, 6, 27, lean=-0.2)
        out += _plant(at(-0.15, 0.52, 1.55), 0.38, 8, 43) + _plant(at(0.45, 0.66, 1.55), 0.36, 8, 45) + _plant(at(-0.85, 0.60, 1.50), 0.34, 7, 47)
        out += _plant(at(1.12, 0.62, 1.30), 0.30, 7, 49, lean=-0.3) + _vines(at(0.05, 0.0, 1.54), 0.8, 5, C - wl, 51)
        if animals:
            out += _turtle(at(0.50, 0.105, 0.82), yaw=-0.5, pitch=0.12)                                 # on the beach
            out += _turtle(at(0.47, 0.01, 0.56), yaw=-1.25, pitch=0.30, size=0.40)                      # walking out, half in the water
            out += _turtle(at(-0.52, -0.22, 0.34), yaw=0.2, pitch=-0.1, size=0.33)                      # swimming
            out += _fish(at(0.02, -0.24, 0.52), 10, (0.30, 0.09, 0.20), 0.13, 31)                       # silver dollars
            out += _fish(at(-0.40, -0.08, 0.90), 16, (0.30, 0.05, 0.16), 0.05, 33)                      # tetras under the roots
            out += [_ell(at(0.98, 0.19, 0.70), (0.022, 0.016, 0.018), ANIMAL), _ell(at(0.72, 0.245, 0.36), (0.022, 0.016, 0.018), ANIMAL)]  # frogs
    for (u, y, d), _ in e["lamps"][:1]:              # the basking lamp's hood and its cable; the pipe with the mist nozzle
        out += [_ell((u, y + 0.03, -d), (0.10, 0.07, 0.10), RIM), _ell((u, y - 0.02, -d), (0.07, 0.02, 0.07), LAMP), _cap((u, y + 0.08, -d), (u, C, -d), 0.008, RIM)]
    out += [_cap((l1, C - 0.22, -B + 0.25), (r1, C - 0.22, -B + 0.25), 0.012, RIM), _cap((0.1 * e["side"], C - 0.22, -B + 0.25), (0.1 * e["side"], C - 0.27, -B + 0.25), 0.010, RIM)]
    return out


# ---------------------------------------------------------------------------------------------------------------------------------------
# Rays


def _hit(pr: dict, o: np.ndarray, d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(metres along each ray, the surface's normal there); inf where it misses."""
    t = np.full(len(o), np.inf)
    n = np.zeros_like(o)
    if pr["k"] == "quad":
        nn = np.cross(pr["e1"], pr["e2"])
        nn /= np.linalg.norm(nn)
        den = d @ nn
        with np.errstate(divide="ignore", invalid="ignore"):
            tt = ((pr["p"] - o) @ nn) / den
        q = o + tt[:, None] * d - pr["p"]
        a, b = (q @ pr["e1"]) / (pr["e1"] @ pr["e1"]), (q @ pr["e2"]) / (pr["e2"] @ pr["e2"])
        ok = (tt > 1e-5) & (a >= 0) & (a <= 1) & (b >= 0) & (b <= 1)
        t[ok] = tt[ok]
        n[:] = nn
        n[den > 0] *= -1
    elif pr["k"] == "ell":
        oo, dd = ((o - pr["c"]) @ pr["rot"]) / pr["r"], (d @ pr["rot"]) / pr["r"]
        a, b, c = (dd * dd).sum(1), (oo * dd).sum(1), (oo * oo).sum(1) - 1
        h = b * b - a * c
        ok = h > 0
        tt = (-b[ok] - np.sqrt(h[ok])) / a[ok]
        good = tt > 1e-5
        i = np.flatnonzero(ok)[good]
        t[i] = tt[good]
        n[i] = ((oo[i] + tt[good, None] * dd[i]) / pr["r"]) @ pr["rot"].T
    else:
        ba, oa = pr["b"] - pr["a"], o - pr["a"]
        baba, bard, baoa, rdoa, oaoa = ba @ ba, d @ ba, oa @ ba, (d * oa).sum(1), (oa * oa).sum(1)
        A, Bq, Cq = baba - bard * bard, baba * rdoa - baoa * bard, baba * oaoa - baoa * baoa - pr["r"] ** 2 * baba
        h = Bq * Bq - A * Cq
        ok = (h >= 0) & (np.abs(A) > 1e-12)
        tt = np.where(ok, (-Bq - np.sqrt(np.maximum(h, 0))) / np.where(ok, A, 1), np.inf)
        y = baoa + tt * bard
        body = ok & (y > 0) & (y < baba) & (tt > 1e-5)
        t[body] = tt[body]
        for end, yy in ((pr["a"], y <= 0), (pr["b"], y >= baba)):       # the rounded ends
            oc = o - end
            b2, c2 = (d * oc).sum(1), (oc * oc).sum(1) - pr["r"] ** 2
            h2 = b2 * b2 - c2
            cap = ok & yy & (h2 > 0)
            t2 = -b2 - np.sqrt(np.maximum(h2, 0))
            cap &= (t2 > 1e-5) & (t2 < t)
            t[cap] = t2[cap]
        i = np.isfinite(t)
        pa = o[i] + t[i, None] * d[i] - pr["a"]
        n[i] = pa - np.clip(pa @ ba / baba, 0, 1)[:, None] * ba
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    return t, n / np.maximum(ln, 1e-12)


class Room:
    """One enclosure: its solids, its ground, its waterline."""

    def __init__(self, e: dict, wl: float, animals: bool = True):
        self.e, self.wl = e, wl
        self.solids = solids(e, wl, animals)

    def height(self, p: np.ndarray) -> np.ndarray:
        e = self.e
        return self.wl + _ground(-p[:, 2] - e["edge"](p[:, 0]), e["land"], e["deep"], e["slope"])

    def trace(self, o: np.ndarray, d: np.ndarray, surface: bool = False, limit: np.ndarray | None = None, ground: bool = True):
        """(t, class, normal) of the first thing each ray meets. `surface`: the water's top counts, for rays in air."""
        t = np.full(len(o), np.inf) if limit is None else limit.astype(float).copy()
        cls = np.full(len(o), -1)
        n = np.zeros_like(o)
        for pr in self.solids:
            tt, nn = _hit(pr, o, d)
            near = tt < t
            t[near], cls[near], n[near] = tt[near], pr["cls"], nn[near]
        if not ground:
            return t, cls, n
        # the ground: walk each ray to its first solid, find where it first goes under, close in
        reach = np.where(np.isfinite(t), t, 4.0)
        lo, found = np.zeros(len(o)), np.zeros(len(o), bool)
        steps = 56
        for k in range(1, steps + 1):
            tk = reach * k / steps
            p = o + tk[:, None] * d
            under = ~found & (p[:, 1] < self.height(p))
            lo = np.where(found | under, lo, tk)
            hi_new = under
            if k == 1:
                hi = np.where(hi_new, tk, reach)
            else:
                hi = np.where(hi_new, tk, hi)
            found |= under
        for _ in range(7):
            mid = (lo + hi) / 2
            p = o + mid[:, None] * d
            und = p[:, 1] < self.height(p)
            hi, lo = np.where(und, mid, hi), np.where(und, lo, mid)
        g = found & (hi < t)
        if g.any():
            p = o[g] + hi[g, None] * d[g]
            eps = 0.01
            hx = (self.height(p + (eps, 0, 0)) - self.height(p - (eps, 0, 0))) / (2 * eps)
            hz = (self.height(p + (0, 0, eps)) - self.height(p - (0, 0, eps))) / (2 * eps)
            nn = np.stack([-hx, np.ones(len(p)), -hz], 1)
            t[g], cls[g], n[g] = hi[g], FLOOR, nn / np.linalg.norm(nn, axis=1, keepdims=True)
        if surface:
            with np.errstate(divide="ignore", invalid="ignore"):
                ts = np.where(d[:, 1] < -1e-6, (self.wl - o[:, 1]) / d[:, 1], np.inf)
            top = (ts > 1e-5) & (ts < t)
            t[top], cls[top] = ts[top], SURFACE
            n[top] = (0, 1, 0)
        return t, cls, n

    def shade(self, p: np.ndarray, n: np.ndarray, cls: np.ndarray, wet: np.ndarray) -> np.ndarray:
        """Grey of each point: two lamps with their shadows, a little light from everywhere. `wet`: the point is under water."""
        e = self.e
        alb = np.zeros(len(p))
        for c, a in ALBEDO.items():
            alb[cls == c] = a
        wall = cls == WALL
        line = wall & (np.abs(p[:, 1] - self.wl) < 0.007)                 # the stain along the walls at the waterline
        seam = wall & (np.abs((-p[:, 2]) % 0.72 - 0.36) < 0.004) & (np.abs(n[:, 2]) < 0.6) & (e["side"] * p[:, 0] > 0)   # the far wall is plain, with seams
        alb[line | seam] *= 0.6
        alb[wall & (p[:, 1] < self.wl)] *= 0.75
        out = 0.20 * (0.65 + 0.35 * n[:, 1])
        for k, ((u, y, dd), power) in enumerate(e["lamps"]):
            to = np.array([u, y - 0.03, -dd]) - p
            dist = np.linalg.norm(to, axis=1)
            to /= dist[:, None]
            cos = np.clip((n * to).sum(1), 0, 1)
            lit = cos > 0
            sh = np.ones(len(p))
            if lit.any() and k == 0:
                tt, cc, _ = self.trace(p[lit] + n[lit] * 2e-3, to[lit], limit=dist[lit] - 0.10, ground=False)
                sh[np.flatnonzero(lit)[cc >= 0]] = 0.0
            out += power * cos * sh * 0.45 / (0.25 + dist * dist)
        out = alb * out * np.where(wet, 0.62, 1.0)
        out[cls == LAMP] = 1.0
        return out


def panes(strength: float = 0.5, lift: float = EYE_RAISE) -> dict[str, dict]:
    """Each TV at life size, each in the frame of its own enclosure: the pane's middle, width and height, and the eye that looks through it.
    The windows are aquarium/service/panes.py's and nothing else, given this view's two eye numbers (EYE_BACK, EYE_DROP); `lift` other than
    EYE_RAISE moves the eye up or down from there (the sketch's --raise), `strength` is how far each eye leans to the room's point."""
    out = {}
    wins = service_panes.panes(scale=1.0, eye_back=EYE_BACK, eye_drop=EYE_DROP - (lift - EYE_RAISE), strength=strength)
    for s in SCREENS:
        w = wins[s]
        eye = w["eye"] - w["mid"]
        out[s] = {"mid_x": float(w["mid"][0]), "width": w["width"], "height": w["height"], "eye": np.array([eye[0], eye[1], RETURN + eye[2]])}
    return out


def window(e: dict, pane: dict, size: tuple[int, int], animals: bool, keep: dict | None = None, extra=()) -> tuple[np.ndarray, dict]:
    """(the grey picture through one pane, each kind's share of it). `extra`: more solids (terrarium_motion's still animals). `keep`: a dict
    that is given what a film needs to draw a moving thing into this still picture, each H x W: `kind`, `depth` (metres behind the glass of what
    is seen; for the water's surface, of the surface), `under` (seen through the glass below the waterline), and for the surface seen from above
    `mirror` (its share of mirror), `seen` (the grey in the mirror), `down` (the grey through the water), `su`, `sd` (where on the surface)."""
    W, H = size
    w, h, eye = pane["width"], pane["height"], pane["eye"]
    wl = -h / 2 + WATER_SHARE * h
    room = Room(e, wl, animals)
    room.solids += list(extra)
    K = {k: np.zeros(W * H) for k in ("depth", "mirror", "seen", "down", "su", "sd")}
    gx, gy = np.meshgrid(((np.arange(W) + .5) / W - .5) * w, (.5 - (np.arange(H) + .5) / H) * h)
    o = np.stack([gx.ravel(), gy.ravel(), np.full(W * H, RETURN)], 1)
    d = o - eye
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    img, kind, under = np.zeros(W * H), np.full(W * H, -1), np.zeros(W * H, bool)
    far = np.zeros(W * H, bool)                                       # seen through more than half a metre of water
    # the return: four dark faces from the pane's edge back to the glass
    tg = -o[:, 2] / d[:, 2]
    g = o + tg[:, None] * d
    inside = (np.abs(g[:, 0]) <= w / 2) & (np.abs(g[:, 1]) <= h / 2)
    kind[~inside], img[~inside] = RIM, 0.035 + 0.05 * (g[~inside, 1] < -h / 2)                 # the sill catches a little light
    live = np.flatnonzero(inside)
    g, d = g[live], d[live]
    soil = g[:, 1] < room.height(g)
    below = (g[:, 1] < wl) & ~soil
    kind[live[soil]] = SECTION
    img[live[soil]] = ALBEDO[SECTION] * (0.8 + 0.25 * np.sin(g[soil, 1] * 90 + 3 * np.sin(g[soil, 0] * 7)))   # the bank cut by the glass, in layers
    under[live[below]] = True

    def bend(v, axis):                                                # into water through a flat face whose normal is `axis`
        s = v / N_WATER
        s[:, axis] = -np.sqrt(np.maximum(1 - (np.delete(s, axis, 1) ** 2).sum(1), 0))
        return s

    def through_water(i, at, way):
        """The grey seen along rays that start under water: what they meet, dimmed and veiled by the water between."""
        t, c, n = room.trace(at, way)
        t = np.where(np.isfinite(t), t, 3.0)
        p = at + t[:, None] * way
        up = p[:, 1] > wl                                             # met the surface from below first: a mirror (rare from this eye)
        col = np.where(c >= 0, room.shade(p, n, np.where(c >= 0, c, WALL), ~up), 0.0)
        keep = np.exp(-MURK * t)
        return col * keep + VEIL * (1 - keep), c, t

    if below.any():
        i = np.flatnonzero(below)
        col, c, t = through_water(i, g[i], bend(d[i].copy(), 2))
        img[live[i]] = col
        K["depth"][live[i]] = -t * bend(d[i].copy(), 2)[:, 2]
        k = np.where(c == WALL, WATER, c)                             # water to the far wall: open water
        kind[live[i]] = k
        far[live[i]] = t > 0.5
    air = ~soil & ~below
    if air.any():
        i = np.flatnonzero(air)
        t, c, n = room.trace(g[i], d[i], surface=True)
        t = np.where(np.isfinite(t), t, 3.0)
        p = g[i] + t[:, None] * d[i]
        col = np.zeros(len(i))
        dry = c != SURFACE
        col[dry] = np.where(c[dry] >= 0, room.shade(p[dry], n[dry], np.where(c[dry] >= 0, c[dry], WALL), np.zeros(dry.sum(), bool)), 0.0)
        if (~dry).any():
            j = np.flatnonzero(~dry)
            way = d[i][j]
            cos = np.abs(way[:, 1])
            mirror = 0.02 + 0.98 * (1 - cos) ** 5
            up = way * (1, -1, 1)
            t2, c2, n2 = room.trace(p[j] + (0, 1e-4, 0), up)
            t2 = np.where(np.isfinite(t2), t2, 3.0)
            seen = np.where(c2 >= 0, room.shade(p[j] + t2[:, None] * up, n2, np.where(c2 >= 0, c2, WALL), np.zeros(len(j), bool)), 0.0)
            ripple = 1 + 0.10 * np.sin(p[j][:, 0] * 46 + 5 * np.sin(p[j][:, 2] * 23)) * np.sin(p[j][:, 2] * 61)
            down, _, _ = through_water(j, p[j] - (0, 1e-4, 0), bend(way.copy(), 1))
            col[j] = mirror * seen * ripple + (1 - mirror) * down
            for name, val in (("mirror", mirror), ("seen", seen * ripple), ("down", down), ("su", p[j][:, 0]), ("sd", -p[j][:, 2])):
                K[name][live[i][j]] = val
        img[live[i]] = col
        kind[live[i]] = c
        K["depth"][live[i]] = -p[:, 2]
    img = img.reshape(H, W)
    kind2 = kind.reshape(H, W)
    # the line the water draws on the glass: bright above, dark below
    row = int(round((0.5 - (wl / h)) * H - 0.5))
    wetglass = (g[:, 1] < wl + h / H * 2) & ~soil
    cols = np.zeros(W * H, bool)
    cols[live[wetglass]] = True
    cols = cols.reshape(H, W)
    if 1 <= row < H - 1:
        on = cols[min(row + 2, H - 1)] & (kind2[row] != RIM)
        img[row - 1, on] = np.minimum(img[row - 1, on] + 0.22, 1)
        img[row, on] *= 0.45
    if keep is not None:
        keep.update({k: v.reshape(H, W) for k, v in K.items()}, kind=kind2.copy(), under=under.reshape(H, W).copy(), waterline=wl)
    n = float(W * H)
    wetm = under
    share = {
        "floor": ((kind == FLOOR) | (kind == SECTION)).sum() / n, "open water": (kind == WATER).sum() / n, "water surface": (kind == SURFACE).sum() / n,
        "set": (kind == SET).sum() / n, "walls": (kind == WALL).sum() / n, "rim": ((kind == RIM) | (kind == LAMP)).sum() / n,
        "animals": (kind == ANIMAL).sum() / n, "under water": wetm.sum() / n, "through over 0.5 m of water": far.sum() / n,
        "floor under water": ((kind == FLOOR) & wetm).sum() / n, "set under water": ((kind == SET) & wetm).sum() / n,
        "bank cut by the glass": (kind == SECTION).sum() / n, "nothing": (kind < 0).sum() / n,
    }
    surf = (kind2 == SURFACE).sum(0)
    share["surface band, tallest"] = float(surf.max()) / H
    share["surface band, middle"] = float(np.median(surf[surf > 0])) / H if (surf > 0).any() else 0.0
    return img, share


def _font(px: int):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        if Path(p).is_file():
            return ImageFont.truetype(p, px)
    return ImageFont.load_default()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--empty", action="store_true", help="the set alone, no stand-ins for the animals")
    ap.add_argument("--raise", dest="lift", type=float, default=EYE_RAISE, help="the eye this many metres above the room's own")
    ap.add_argument("--strength", type=float, default=0.5, help="how far each eye leans to the room's point: 0 is straight on")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    size = a.width, a.width * 9 // 16
    ps = panes(a.strength, a.lift)
    shots = []
    for s, e in zip(SCREENS, (SOUTH, NORTH)):
        p = ps[s]
        img, share = window(e, p, size, not a.empty)
        print(f"{s}: pane {p['width']:.2f} x {p['height']:.2f} m; eye {p['eye'][0]:+.2f} m to the side, {p['eye'][1] - (-p['height'] / 2 + WATER_SHARE * p['height']):+.3f} m above the water, "
              f"{p['eye'][2] - RETURN:.2f} m back", flush=True)
        print("   " + "; ".join(f"{k} {v:.1%}" for k, v in share.items()), flush=True)
        shots.append((e["name"], img))
    gap, head = 16, max(22, size[0] // 22)
    sheet = Image.new("RGB", (2 * size[0] + gap, size[1] + head + 6), (12, 12, 12))
    dr = ImageDraw.Draw(sheet)
    for k, (name, img) in enumerate(shots):
        x = k * (size[0] + gap)
        sheet.paste(Image.fromarray((255 * np.clip(img, 0, 1) ** (1 / 2.2)).astype(np.uint8)).convert("RGB"), (x, head + 6))
        dr.text((x + 4, 3), name, fill=(230, 230, 230), font=_font(head - 6))
    out = Path(a.out) if a.out else renders() / "terrarium_sketch.jpg"
    sheet.save(out, quality=92)
    print(out)


if __name__ == "__main__":
    main()
