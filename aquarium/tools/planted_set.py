"""The discus tank's set (left TV): roots, leaf litter, sand; their meshes and their skins. Everything is read off aquarium/scene/planted.json, never moved here:
a fish steers clear of exactly what is drawn.

    CPU="aquarium/tools/builder_cpu.sh python -m aquarium.tools.planted_set"
    $CPU tiles OUT.jpg                      # the three skins, flat, to look at

    from aquarium.tools import planted_set as P
    P.wood(), P.leaves(), P.sand()          # Mesh: points, faces, normals, uv0, uv1, colours; the tank's own frame
    P.maps()                                # {"wood_BC": h x w x 3 bytes, "wood_N", "wood_ORM", "leaf_...", "sand_..."}

The tank's frame (metres): the origin in the middle of the picture's bottom edge, x to the viewer's right, y up, z towards the viewer (inside is z < 0).

**Wood** (the film pKf5hRhO_e8 at 0:06, photographs 031 and 021): each limb of the scene is a soft curve through its own points, never round: flattened, ribbed along its
grain, swollen where it forks, thinning to a worn point. All of them are melted into one body: a point of a limb's tube goes out along its own ray until it stands on the
surface of the whole, so a fork has a web and no seam. `ROUGH` is the most the skin leaves the scene's capsule by, as a share of its radius.

**Leaves** (the film; WLx_xAjcFWc; photograph 102): four shapes, brown from the tannin, each bent its own way and laid on what lies there already; the scene's own
eighteen big ones lie where the scene has them. Twigs and crumbs between them.

**Sand**: pale and fine, risen to the back, a little heaped and scoured, crumbs of leaf in its hollows.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

from aquarium.tools import noise as N
from aquarium.tools import planted_skins
from aquarium.tools.planted_skins import CELLS, SAND_TILE, SHAPES, WOOD_TILE, _half

SCENE = Path(__file__).resolve().parents[1] / "scene" / "planted.json"           # the world's: only read here
TANK = next(t for t in json.loads(SCENE.read_text())["tanks"] if t["key"] == "discus")
WIDE, HIGH, DEEP, WATER = 1.65, .928125, TANK["shell"]["depth"], json.loads(SCENE.read_text())["water"]["surface"]
ROUGH = .30
step = N.smoothstep


@dataclass
class Mesh:
    points: np.ndarray
    faces: np.ndarray
    normals: np.ndarray
    uv0: np.ndarray
    uv1: np.ndarray
    colours: np.ndarray                                            # n x 4, 0..1


def _normals(P, F):
    n = np.zeros_like(P)
    c = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    for i in range(3):
        np.add.at(n, F[:, i], c)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15)


def sound(m: Mesh) -> Mesh:
    """Fit to be written: no triangle without size, no point that none uses, every normal of length one (at a leaf's tip points fall together and have none: they take their neighbour's)."""
    c = np.cross(m.points[m.faces[:, 1]] - m.points[m.faces[:, 0]], m.points[m.faces[:, 2]] - m.points[m.faces[:, 0]])
    f = m.faces[np.linalg.norm(c, axis=1) > 2e-12]
    used = np.unique(f)
    back = np.full(len(m.points), -1)
    back[used] = np.arange(len(used))
    p, n = m.points[used], m.normals[used].copy()
    bad = np.linalg.norm(n, axis=1) < .5
    if bad.any():
        n[bad] = n[~bad][cKDTree(p[~bad]).query(p[bad])[1]]
    return Mesh(p, back[f], n / np.linalg.norm(n, axis=1, keepdims=True), m.uv0[used], m.uv1[used], m.colours[used])


def _join(ms) -> Mesh:
    at, out = 0, {k: [] for k in Mesh.__dataclass_fields__}
    for m in ms:
        for k in out:
            out[k].append(getattr(m, k) + (at if k == "faces" else 0))
        at += len(m.points)
    return Mesh(**{k: np.concatenate(v) for k, v in out.items()})


def floor(x, z):
    """The bed's height: the scene's own rule (planted_sketch.Set.floor)."""
    s0, s1 = TANK["shell"]["substrate"]
    k = np.clip(-np.asarray(z) / DEEP, 0, 1)
    h = s0 + (s1 - s0) * k * k * (3 - 2 * k)
    for xc, zc, sx, sz, a in TANK["floor"]["mounds"]:
        h = h + a * np.exp(-((x - xc) / sx) ** 2 - ((z - zc) / sz) ** 2)
    return h


def bare(x, z):
    """How far inside the patch of open sand: below 1 is in it."""
    a, b, c, d = TANK["floor"]["bare"]
    return ((x - a) / c) ** 2 + ((z - b) / d) ** 2


# ------------------------------------------------------------------------------------------------------------------------------- the wood

class Limb:
    """One limb of the scene as a soft curve: samples every 3 mm, each with its frame, its radius and its way round."""

    def __init__(self, i, spec, joined):
        rng = np.random.default_rng(100 + i)
        p, r0, r1 = np.asarray(spec["at"], float), spec["r"][0], spec["r"][-1]
        chord = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1) ** .75)])
        from scipy.interpolate import CubicSpline, PchipInterpolator
        if len(p) > 2:                                             # half a free curve, half a taut one: it bends, and does not swing out
            q = np.linspace(0, chord[-1], 400)
            c = .55 * CubicSpline(chord, p)(q) + .45 * PchipInterpolator(chord, p)(q)
        else:
            c = p[0] + np.linspace(0, 1, 400)[:, None] * (p[1] - p[0])
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
        self.long = s[-1]
        n = max(int(self.long / .003), 8)
        self.s = np.linspace(0, self.long, n)
        c = np.stack([np.interp(self.s, s, c[:, k]) for k in range(3)], 1)
        self.r = np.interp(self.s, np.interp(chord, np.linspace(0, chord[-1], len(s)), s), spec["r"])
        ends = np.minimum(np.minimum(self.s, self.long - self.s) / .06, 1)
        for k in range(3):                                         # it wanders, by less than half its own thickness; not at its ends, which other limbs hold
            for wave, a in ((.23, .42 * np.minimum(1, .030 / self.r)), (.085, .20 * np.minimum(1, .013 / self.r))):      # nor so sharply that a thick one folds on itself
                c[:, k] += a * self.r * ends * N.perlin(np.stack([self.s / wave + 7.1 * i, 0 * self.s + k * 3.7, 0 * self.s], -1), 31) * 1.6
        lump = N.fbm(np.stack([self.s / .11 + i * 3.3, 0 * self.s, 0 * self.s], -1), 2, 5)
        self.r = self.r * (1 + .34 * lump) * (1 + .22 * np.exp(-self.s / (1.6 * r0)) * joined[0])
        if not joined[1]:                                          # a free end thins to a worn point; one in the sand or through the surface does not
            self.r *= np.sqrt(np.clip((self.long - self.s + .002) / min(5.0 * r1, .3 * self.long), 0, 1) ** .9 * .94 + .06) ** 1.0
        if not joined[0]:                                          # broken off, and worn round since
            self.r *= np.sqrt(np.clip((self.s + .0015) / (.9 * r0), 0, 1) ** 1.2 * .96 + .04)
        t = np.gradient(c, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        u = np.zeros_like(t)
        u[0] = np.cross(t[0], [0, 0, 1.0]) if abs(t[0, 2]) < .8 else np.cross(t[0], [1.0, 0, 0])
        u[0] /= np.linalg.norm(u[0])
        for j in range(1, n):                                      # carried along without twisting
            u[j] = u[j - 1] - t[j] * (u[j - 1] @ t[j])
            u[j] /= np.linalg.norm(u[j])
        self.c, self.t, self.u, self.v = c, t, u, np.cross(t, u)
        self.flat, self.turn, self.i, self.tone = rng.uniform(.10, .24), rng.uniform(0, 6.3), i, rng.uniform()
        self.tree = cKDTree(c)

    def radius(self, j, a):
        """The radius at sample j, a radians round: flattened, three-sided here and there, ribbed along its grain."""
        r, s = self.r[j], self.s[j]
        way = self.turn + 2.6 * N.perlin(np.stack([s / .30, 0 * s + self.i, 0 * s], -1), 41)
        rib = N.fbm(np.stack([np.cos(a) * (1.1 + 26 * r) + 5.3 * self.i, np.sin(a) * (1.1 + 26 * r), s / .13 + .7 * np.sin(a + way)], -1), 3, 47)
        deep = np.abs(rib)                                         # a sharp furrow where the noise crosses nothing, a round rib between
        return r * (1 + self.flat * np.cos(2 * (a - way)) + .07 * np.cos(3 * a + way) + .40 * (np.minimum(deep, .30) - .15) * step(.004, .012, r) + .16 * rib)

    def near(self, P):
        """For places P: (metres to its skin, sample, way round)."""
        _, j = self.tree.query(P)
        q = P - self.c[j]
        along = (q * self.t[j]).sum(1)
        q = q - self.t[j] * np.clip(along, -.003, .003)[:, None]
        a = np.arctan2((q * self.v[j]).sum(1), (q * self.u[j]).sum(1))
        return np.linalg.norm(q, axis=1) - self.radius(j, a), j, a


def _joined(spec) -> list:
    """The scene's limbs, those that go on from another's end carried on as one: of all that begin there, the one nearest to it in thickness."""
    spec = [{"at": [tuple(p) for p in l["at"]], "r": list(np.linspace(*l["r"], len(l["at"])))} for l in spec]
    k = 0
    while k < len(spec):
        on = [m for m, l in enumerate(spec) if m != k and l["at"][0] == spec[k]["at"][-1]]
        if on:
            m = min(on, key=lambda m: abs(spec[m]["r"][0] - spec[k]["r"][-1]))
            spec[k] = {"at": spec[k]["at"] + spec[m]["at"][1:], "r": spec[k]["r"][:-1] + [max(spec[k]["r"][-1], spec[m]["r"][0])] + spec[m]["r"][1:]}
            del spec[m]
            k -= m < k
        else:
            k += 1
    return spec


@lru_cache(None)
def limbs() -> list:
    spec = _joined([l for l in TANK["set"]["limbs"] if l["what"] == "wood"])
    ends = np.array([[l["at"][0], l["at"][-1]] for l in spec], float)
    body = [(np.asarray(l["at"], float), l["r"]) for l in spec]

    def held(k, e):
        """Whether an end is in another limb, in the sand or through the surface."""
        p = ends[k, e]
        if p[1] > WATER - .02 or p[1] < float(floor(p[0], p[2])) - .3 * max(body[k][1]):                      # so deep that its end is under
            return True
        for m, (q, r) in enumerate(body):
            if m != k:
                for a, b in zip(q[:-1], q[1:]):
                    h = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
                    if np.linalg.norm(p - a - h * (b - a)) < max(r) * 1.1:
                        return True
        return False
    return [Limb(k, l, (held(k, 0), held(k, 1))) for k, l in enumerate(spec)]


def melted(P, own, soft):
    """Metres from places P to the skin of all the limbs melted together; and to each limb's near P (own limb first)."""
    LL = limbs()
    d = np.full((len(P), len(LL)), 9.0)
    for k, l in enumerate(LL):
        lo, hi = l.c.min(0) - .13, l.c.max(0) + .13
        on = ((P > lo) & (P < hi)).all(1)
        if on.any():
            d[on, k] = l.near(P[on])[0]
    k = soft[:, None]
    m = d.min(1)
    return m - soft * np.log(np.exp(-np.minimum((d - m[:, None]) / k, 40)).sum(1)), d


def _tube(l: Limb, fine):
    """One limb's part of the melted body."""
    every = max(int(round(.0032 * fine / .003)), 1)
    rows = np.unique(np.concatenate([np.arange(0, len(l.s), every), [len(l.s) - 1]]))
    n = int(np.clip(2 * np.pi * l.r.max() / (.0021 * fine), 12, 170))
    a = np.linspace(0, 2 * np.pi, n + 1)
    A, J = np.meshgrid(a, rows)
    j, aa = J.ravel(), np.where(A.ravel() > 6.2831, 0, A.ravel())
    way = l.u[j] * np.cos(aa)[:, None] + l.v[j] * np.sin(aa)[:, None]
    r = l.radius(j, aa)
    soft = np.clip(.22 * l.r[j], .0012, .010)
    P = l.c[j] + way * r[:, None]
    for _ in range(5):                                             # out along its own ray to the skin of the whole
        d, _all = melted(P, l.i, soft)
        r = np.clip(r - np.clip(d, -.03, .03) * .9, .2 * l.r[j], l.r[j] * 1.5 + .05)
        P = l.c[j] + way * r[:, None]
    _, each = melted(P, l.i, soft)
    me = each[:, l.i]
    others = np.delete(each, l.i, 1).min(1)
    if rows[-1] == len(l.s) - 1:                                   # the tip closes
        P[-(n + 1):] = l.c[-1] + (P[-(n + 1):] - l.c[-1]) * .15
        P[:n + 1] = l.c[0] + (P[:n + 1] - l.c[0]) * .15
    J2 = np.arange(len(rows) * (n + 1)).reshape(len(rows), n + 1)
    p, q, u, v = J2[:-1, :-1].ravel(), J2[:-1, 1:].ravel(), J2[1:, 1:].ravel(), J2[1:, :-1].ravel()
    F = np.concatenate([np.stack([p, q, u], 1), np.stack([p, u, v], 1)])
    F = F[(me[F] < others[F] + .0025).any(1)]                      # what lies under another limb's part is left out
    if len(F) == 0:
        return None
    big = 2 * np.pi * l.r.mean() / WOOD_TILE[0]
    round_ = max(round(big), 1) if big > .7 else big               # a thin root shows a strip of the tile: its seam lies behind
    behind = np.argmin((l.u.mean(0) * np.cos(a)[:, None] + l.v.mean(0) * np.sin(a)[:, None])[:, 2])
    turn = np.mod(A - a[behind], 2 * np.pi) if big <= .7 else A
    uv0 = np.stack([turn.ravel() / (2 * np.pi) * round_ + .37 * l.i, l.s[j] / WOOD_TILE[1] + .61 * l.i], 1)
    if big <= .7:                                                  # cut at the back
        w = turn.ravel()[F]
        F = F[np.ptp(w, axis=1) < 3.5]
    crease = np.exp(-np.abs(me - others) / .006)
    used = np.unique(F)
    back = np.full(len(P), -1)
    back[used] = np.arange(len(used))
    return P[used], back[F], uv0[used], crease[used], np.full(len(used), l.tone), l.r[j][used]


def _open(P, Nr, caster, rays=22, far=.30, seed=5):
    """How much of the light from above and the front each place sees: rays against a coarse grid of what is solid."""
    rng = np.random.default_rng(seed)
    grid, lo, cell = caster
    seen, total = np.zeros(len(P)), np.zeros(len(P))
    for _ in range(rays):
        d = rng.normal(size=3)
        d /= np.linalg.norm(d)
        w = np.clip(Nr @ d, 0, 1) * (1.0 + .9 * d[1])
        free = np.ones(len(P))
        for t in np.linspace(2.4 * cell, far, 14):
            q = ((P + Nr * cell * .8 + d * t - lo) / cell).astype(int)
            ok = ((q >= 0) & (q < grid.shape)).all(1)
            hit = np.zeros(len(P), bool)
            hit[ok] = grid[tuple(q[ok].T)]
            free[hit] = np.minimum(free[hit], t / far * .6)
        seen, total = seen + w * free, total + w
    return seen / np.maximum(total, 1e-6)


@lru_cache(None)
def solid(cell=.010):
    """The set as a coarse grid of what is solid, for the open-light rays."""
    lo = np.array([-WIDE / 2, 0, -DEEP])
    shape = np.ceil(np.array([WIDE, WATER, DEEP]) / cell).astype(int)
    c = np.stack(np.meshgrid(*((np.arange(n) + .5) * cell for n in shape), indexing="ij"), -1).reshape(-1, 3) + lo
    g = c[:, 1] < floor(c[:, 0], c[:, 2])
    for l in limbs():
        d, j = l.tree.query(c, distance_upper_bound=.09)
        on = np.isfinite(d)
        g[on] |= d[on] < l.r[j[on]]
    return g.reshape(shape), lo, cell


def wood(fine=1.0) -> Mesh:
    parts = [q for q in (_tube(l, fine) for l in limbs()) if q]
    at, P, F, U, C, T, R = 0, [], [], [], [], [], []
    for p, f, uv, crease, tone, r in parts:
        P.append(p), F.append(f + at), U.append(uv), C.append(crease), T.append(tone), R.append(r)
        at += len(p)
    P, F, U, C, T, R = (np.concatenate(q) for q in (P, F, U, C, T, R))
    from aquarium.tools.scene_glb import smooth
    n = smooth(P, F)
    open_ = _open(P, n, solid())
    up = np.clip(n[:, 1], -1, 1)
    slow = N.fbm(P * 9, 3, 61)
    pale = np.clip(.42 + .42 * up + .55 * slow + .25 * (T - .5), 0, 1)                      # scoured and sun-bleached on top, dark and soaked below
    film = np.clip(step(.25, .95, up + .55 * N.fbm(P * 22, 3, 67)) * (.35 + .65 * step(.10, .02, P[:, 1] - floor(P[:, 0], P[:, 2]))), 0, 1)      # brown dust and algae where it settles
    return Mesh(P, F, n, U, np.stack([T, np.clip(R / .06, 0, 1)], 1), np.stack([pale, film, open_, 1 - .75 * C], 1))


# ----------------------------------------------------------------------------------------------------------------------------- the leaves

# half width along the leaf (0 the stalk .. 1 the tip), as a share of its length; lobes; side veins on a side
def _leaf(kind, long, rng, fine=1.0):
    """A leaf in its own frame (along x from -half to half, across z, up y), bent; uv0 on the map; how near its edge."""
    nt, nq = (int(26 * fine) if not SHAPES[kind]["lobes"] else int(44 * fine)), int(10 * fine) // 2 * 2
    t, q = np.meshgrid(np.linspace(0, 1, nt), np.linspace(-1, 1, nq + 1), indexing="ij")
    h = _half(kind, t)
    x, z = t - .5, q * h
    cup, arch, twist, roll = rng.normal(.5, .9), rng.normal(.20, .36), rng.normal(0, .45), rng.uniform(-1, 1)
    y = cup * 1.3 * z ** 2 - arch * .5 * (x * x - .08) + twist * x * z + .55 * np.maximum(roll * q - .35, 0) ** 2 * h * 2.2
    y += .016 * np.sin(q * 3.0 + t * rng.uniform(9, 16) + rng.uniform(0, 6)) * np.abs(q) ** 1.5 + .010 * N.fbm(np.stack([t * 5, q * 2, 0 * t + rng.uniform(0, 50)], -1), 2, 3)
    y -= .012 * np.exp(-(q * h / .02) ** 2)                                                       # the midrib lies in a crease
    z = z * (1 - .10 * abs(cup))
    x0, y0, w, hh = CELLS[kind]
    uv = np.stack([x0 + w * (.04 + .92 * t), y0 + hh * (.5 + q * h * 1.35)], -1)
    J = np.arange(t.size).reshape(t.shape)
    a, b, c, d = J[:-1, :-1].ravel(), J[:-1, 1:].ravel(), J[1:, 1:].ravel(), J[1:, :-1].ravel()
    F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    P = np.stack([x, y, z], -1).reshape(-1, 3) * long
    # its stalk
    m = 7
    s = np.linspace(0, 1, m)
    line = np.stack([-.5 - .16 * s, .02 * s + y.reshape(t.shape)[0, nq // 2] + .05 * s * s * roll, .05 * s * s * twist], 1) * long
    ring = np.linspace(0, 2 * np.pi, 5)[:-1]
    S = (line[:, None] + np.stack([0 * ring, np.cos(ring), np.sin(ring)], 1)[None] * (.0075 * long * (1 + .5 * s[:, None, None] ** 4))).reshape(-1, 3)
    k = np.arange(m * 4).reshape(m, 4)
    f = np.concatenate([np.stack([k[:-1, i], k[1:, i], k[1:, (i + 1) % 4]], 1) for i in range(4)] + [np.stack([k[:-1, i], k[1:, (i + 1) % 4], k[:-1, (i + 1) % 4]], 1) for i in range(4)])
    su = np.stack([np.full(len(S), x0 + w * .3), np.full(len(S), y0 + hh * .5)], 1)
    return np.concatenate([P, S]), np.concatenate([F, f + len(P)]), np.concatenate([uv.reshape(-1, 2), su])


class _Bed:
    """The height of what lies on the floor so far, on a 4 mm grid."""
    C = .004

    def __init__(self):
        self.nx, self.nz = int(WIDE / self.C) + 1, int(DEEP / self.C) + 1
        X, Z = np.meshgrid(np.arange(self.nx) * self.C - WIDE / 2, -np.arange(self.nz) * self.C, indexing="ij")
        self.h = lie(X, Z)

    def at(self, x, z):
        return map_coordinates(self.h, [(x + WIDE / 2) / self.C, -z / self.C], order=1, mode="nearest")

    def add(self, P):
        i, k = np.clip(np.rint((P[:, 0] + WIDE / 2) / self.C).astype(int), 0, self.nx - 1), np.clip(np.rint(-P[:, 2] / self.C).astype(int), 0, self.nz - 1)
        for di in (0, 1, -1):
            for dk in (0, 1, -1):
                np.maximum.at(self.h, (np.clip(i + di, 0, self.nx - 1), np.clip(k + dk, 0, self.nz - 1)), P[:, 1])


def _lay(bed, P, x, z, yaw, rng, stiff=.55, tip=9):
    """A flat thing laid down at a place: on the plane under it, sagging into the hollows by what is not stiff; it never goes under what is there."""
    c, s = np.cos(yaw), np.sin(yaw)
    X, Z = x + P[:, 0] * c + P[:, 2] * s, z - P[:, 0] * s + P[:, 2] * c
    X, Z = np.clip(X, -WIDE / 2 + .002, WIDE / 2 - .002), np.clip(Z, -DEEP + .002, -.0015)
    under = bed.at(X, Z)
    A = np.stack([np.ones(len(X)), X - x, Z - z], 1)
    k = np.linalg.lstsq(A, under, rcond=None)[0]
    k[1:] = np.clip(k[1:] + np.tan(np.radians(rng.normal(0, tip, 2))) * .4, -.42, .42)
    flat = A @ k
    y = flat * stiff + gaussian_filter(under, 2) * (1 - stiff) + P[:, 1]
    lift = np.quantile(under - y, .90)
    y = np.maximum(y + lift, under + .0006)
    return np.stack([X, y, Z], 1)


def leaves(count=190, seed=9) -> Mesh:
    """The litter, all in one mesh. Colours: r how wet and dark, g its own shade, b open to the light, a dust on it. uv1: its own number, how long it has lain."""
    rng, bed, parts = np.random.default_rng(seed), _Bed(), []

    def put(kind, long, x, z, yaw, lain, stiff=.55):
        P, F, uv = _leaf(kind, long, rng)
        Q = _lay(bed, P, x, z, yaw, rng, stiff)
        bed.add(Q)
        n = _normals(Q, F)
        n = np.where((n[:, 1:2] < 0), -n, n) if n[:, 1].mean() < 0 else n
        if _normals(Q, F)[:, 1].mean() < 0:
            F = F[:, ::-1]
        own = rng.uniform()
        dust = np.clip(.75 * lain + .3 * N.fbm(Q * 40, 2, 71), 0, 1)
        parts.append(Mesh(Q, F, n, uv, np.tile([own, lain], (len(Q), 1)), np.stack([np.full(len(Q), lain), np.full(len(Q), rng.uniform()), np.ones(len(Q)), dust], 1)))

    big = [(b["at"][0], b["at"][2], np.radians(b["yaw"]), 2 * b["half"][0]) for b in TANK["set"]["balls"] if b["what"] == "leaf"]
    n = 0
    while n < count:                                                              # the old ones first, low and broken down; thinner towards the open sand and towards the glass
        x, z = rng.uniform(-WIDE / 2 + .02, WIDE / 2 - .02), -rng.uniform(.012, DEEP - .012)
        want = np.clip((bare(x, z) - .80) * 1.3, .03, 1) * (.12 + .88 * step(-.10, .30, N.fbm(np.array([[x * 3.4, z * 4.2, 0]]), 2, 73)[0]))      # in drifts
        if rng.uniform() > want:
            continue
        kind = rng.choice(list(SHAPES), p=(.34, .28, .22, .16))
        long = {"almond": .105, "oak": .088, "guava": .080, "willow": .088}[kind] * np.exp(rng.normal(0, .20))
        put(kind, long, x, z, rng.uniform(0, 6.283), lain=np.clip(1.05 - n / count + rng.normal(0, .15), 0, 1))
        n += 1
    for x, z, yaw, long in big:                                                    # the scene's own, last, on top
        put(rng.choice(("almond", "oak", "guava"), p=(.5, .3, .2)), long, x, z, yaw, lain=rng.uniform(0, .35), stiff=.8)
    out = _join(parts)
    out.colours[:, 2] = _open(out.points, np.where(out.normals[:, 1:2] < 0, -out.normals, out.normals), solid(), rays=12)
    under = bed.at(out.points[:, 0], out.points[:, 2]) - out.points[:, 1]
    out.colours[:, 2] *= 1 - .72 * step(.0012, .012, under)                         # one that lies under others is in their shade
    return out


def twigs(count=46, seed=21) -> Mesh:
    """Thin twigs across the litter, in the wood's skin."""
    rng, parts = np.random.default_rng(seed), []
    for i in range(count):
        x, z = rng.uniform(-WIDE / 2 + .08, WIDE / 2 - .08), -rng.uniform(.02, DEEP - .05)
        if bare(x, z) < .8 and rng.uniform() < .8:
            continue
        long, r, yaw = rng.uniform(.05, .19), rng.uniform(.0009, .0026), rng.uniform(0, 6.283)
        m = int(long / .006)
        s = np.linspace(-.5, .5, m)
        bend = .10 * long * N.fbm(np.stack([s * 3 + i, 0 * s, 0 * s], -1), 2, 3)
        c = np.stack([x + s * long * np.cos(yaw) - bend * np.sin(yaw), 0 * s, z + s * long * np.sin(yaw) + bend * np.cos(yaw)], 1)
        c[:, 0], c[:, 2] = np.clip(c[:, 0], -WIDE / 2 + .004, WIDE / 2 - .004), np.clip(c[:, 2], -DEEP + .004, -.004)
        h = lie(c[:, 0], c[:, 2])
        c[:, 1] = np.maximum(np.polyval(np.polyfit(s, h, 1), s), h) + r + rng.uniform(.002, .013)
        ring = np.linspace(0, 2 * np.pi, 7)
        side = np.array([-np.sin(yaw), 0, np.cos(yaw)])
        rr = r * (1.15 - .5 * (s + .5)) * (1 + .25 * N.perlin(np.stack([s * 9 + i, 0 * s, 0 * s], -1), 7))
        P = (c[:, None] + (np.cos(ring)[None, :, None] * side + np.sin(ring)[None, :, None] * np.array([0, 1.0, 0])) * rr[:, None, None]).reshape(-1, 3)
        J = np.arange(m * 7).reshape(m, 7)
        a, b, d, e = J[:-1, :-1].ravel(), J[:-1, 1:].ravel(), J[1:, 1:].ravel(), J[1:, :-1].ravel()
        F = np.concatenate([np.stack([a, b, d], 1), np.stack([a, d, e], 1)])
        nn = _normals(P, F)
        mid = np.repeat(c, 7, 0)
        if ((P - mid) * nn).sum() < 0:
            F, nn = F[:, ::-1], -nn
        uv = np.stack([np.tile(ring / 6.283 * .12, m) + .13 * i, np.repeat(s * long / WOOD_TILE[1], 7) + .31 * i], 1)
        parts.append(Mesh(P, F, nn, uv, np.tile([rng.uniform(), .1], (len(P), 1)), np.tile([rng.uniform(.1, .6), rng.uniform(0, .5), .9, 1.0], (len(P), 1))))
    return _join(parts)


# ------------------------------------------------------------------------------------------------------------------------------- the sand

def _lumps(X, Z):
    p = np.stack([X, Z, 0 * X], -1)
    return N.fbm(p * 7, 3, 81) * .012 + N.fbm(p * 26, 2, 83) * .0035


def lie(X, Z):
    """The sand's own height: the scene's floor, heaped a little, drifted up against what stands in it and scoured in front of that."""
    X, Z = np.asarray(X, float), np.asarray(Z, float)
    y = floor(X, Z) + _lumps(X, Z) * (.80 + .20 * step(0, .05, -Z))
    near = np.exp(Z / .05)                                          # against the glass it stands higher here and lower there: heaped by fish and by hands, never a straight kerb
    y = y + near * (.016 * N.fbm(np.stack([X * 3.1, 0 * X + 5.5, 0 * X], -1), 2, 91) + .006 * N.perlin(np.stack([X * 17, 0 * X + 2.5, 0 * X], -1), 92))
    for l in limbs():
        foot = l.c[np.argmin(l.c[:, 1] - floor(l.c[:, 0], l.c[:, 2]))]
        d = np.hypot(X - foot[0], (Z - foot[2]) * 1.2)
        y = y + .010 * np.exp(-(d / .045) ** 2) - .0035 * np.exp(-((d - .075) / .03) ** 2)
    return y


def sand(cell=.0045) -> Mesh:
    """The bed. Colours: r crumbs and mulm in its hollows, g its own slow shade, b open to the light, a 1."""
    nx, nz = int(WIDE / cell) + 1, int(DEEP / cell) + 1
    X, Z = np.meshgrid(np.linspace(-WIDE / 2, WIDE / 2, nx), -np.linspace(0, DEEP, nz), indexing="ij")
    p = np.stack([X, Z, 0 * X], -1)
    y, lump = lie(X, Z), _lumps(X, Z)
    deep = 9                                                   # and its section against the glass: the same skin carried down the front
    down = np.linspace(0, 1, deep + 1)[1:][::-1]
    X, Z = np.concatenate([np.repeat(X[:, :1], deep, 1), X], 1), np.concatenate([np.zeros((nx, deep)) - .0006, Z - .0006 * (Z > -.0006)], 1)
    y = np.concatenate([y[:, :1] * (1 - down), y], 1)
    lump = np.concatenate([np.repeat(lump[:, :1], deep, 1), lump], 1)
    p, nz = np.stack([X, Z - y * (np.arange(nz + deep) < deep), 0 * X], -1), nz + deep
    P = np.stack([X, y, Z], -1).reshape(-1, 3)
    J = np.arange(nx * nz).reshape(nx, nz)
    a, b, c, d = J[:-1, :-1].ravel(), J[1:, :-1].ravel(), J[1:, 1:].ravel(), J[:-1, 1:].ravel()
    F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    n = _normals(P, F)
    if n[:, 1].mean() < 0:
        F, n = F[:, ::-1], -n
    hollow = np.clip(-gaussian_filter(lump, 1) / .006, 0, 1).ravel()
    litter = np.clip((bare(X, Z).ravel() - .6) * 1.2, 0, 1)
    dirt = np.clip(.65 * hollow + .55 * litter + .5 * N.fbm(p.reshape(-1, 3) * 34, 2, 87), 0, 1)
    front = np.arange(nz) < deep                                    # its section: a dark line of mulm just under the top, stains that have gone down with the water, and less light the deeper
    under = np.where(front, y[:, deep:deep + 1] - y, 0)
    q = np.stack([X, 0 * X, 0 * X + 3.3], -1)
    sunk = .010 + .022 * step(-.25, .45, N.fbm(q * 9, 3, 93))
    stain = .62 * np.exp(-((under - .35 * sunk) / (.55 * sunk)) ** 2) + .55 * step(.02, .5, N.fbm(np.stack([X * 26, under * 9, 0 * X], -1), 3, 94)) * np.exp(-under / .03)
    dirt = np.where(front, np.clip(stain + .10, 0, 1), dirt.reshape(X.shape)).ravel()
    uv = np.stack([X.ravel(), Z.ravel() + np.where(np.arange(nz) < deep, y[:, deep:deep + 1] - y, 0).ravel()], 1) / SAND_TILE
    slow = .5 + .5 * N.fbm(p.reshape(-1, 3) * 3, 2, 89)
    light = _open(P, n, solid(), rays=16) * np.where(front, .85 * np.exp(-under / .045), 1).ravel()
    return Mesh(P, F, n, uv, 0 * uv, np.stack([dirt, slow, light, np.ones(len(P))], 1))


# ------------------------------------------------------------------------------------------------------------------- the skins, and all of it

@lru_cache(None)
def maps() -> dict:
    from aquarium.tools.scene_film import kept

    def make():
        return {f"{k}_{q}": a for k, t in (("wood", planted_skins.tile_wood()), ("leaf", planted_skins.tile_leaves()), ("sand", planted_skins.tile_sand())) for q, a in t.items()}
    return kept("planted_set_tiles", make, planted_skins.__file__)


def meshes(names=("wood", "leaves", "twigs", "sand"), fine=1.0) -> dict:
    """{name: Mesh}, kept until this file or the scene changes."""
    from aquarium.tools.scene_film import kept
    out = {}
    for n in names:
        d = kept(f"planted_set_{n}_{fine}", lambda n=n: vars(wood(fine) if n == "wood" else {"leaves": leaves, "twigs": twigs, "sand": sand}[n]()), __file__, str(SCENE))
        out[n] = Mesh(**d)
    return out


def main() -> None:
    from PIL import Image
    a = sys.argv[1:]
    if a[:1] != ["tiles"] or len(a) < 2:
        raise SystemExit(__doc__)
    m = maps()
    Image.fromarray(np.concatenate([np.asarray(Image.fromarray(m[f"{k}_{q}"]).resize((700, 700), Image.LANCZOS)) for k in ("wood", "leaf", "sand") for q in ("BC", "N")], 1)).resize((2520, 420)).save(a[1], quality=90)


if __name__ == "__main__":
    main()
