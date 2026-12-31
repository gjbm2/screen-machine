"""What stands in the goldfish tanks, as meshes: gravel of real grains, river stones, the castle, the clay pot, ribbon grass, broad leaves. No Unreal, no scans.
Where everything is comes from aquarium/service/world/goldfish_set.py, so a fish steers clear of what is drawn. The tank's own frame (metres): the origin in the middle of
the picture's bottom edge, x right, y up, the water at z < 0.

    CPU="aquarium/tools/builder_cpu.sh python -m aquarium.tools.goldfish_props"
    $CPU close OUT.jpg [names]         # each thing from near, under one lamp from above
    $CPU tv OUT.jpg [PX] [bare]        # both tanks through their real panes at life size, with fish
    $CPU window OUT.jpg SCREEN x y wide PX     # a piece of one TV (its middle, metres from the pane's middle), enlarged
    $CPU export                        # meshes and maps into <workspace>/assets/goldfish

A Mesh: points, faces, normals, uv (metres on the thing's own skin: the tiled map repeats every TILE), colours (linear r, g, b, and a: grass and leaves: how freely the point
sways, 0 the foot .. 1 the tip; elsewhere how open the point is to the light), two (a second pair of numbers: grass and leaves: the blade's own beat 0..1, and how far through the sheet lets light).
Colour is in the points: the meshes are fine enough for it (Nanite), with one tiled map of gravel and one of fine grain for relief.

What each is made from, looked at: gravel, photographs "aquarium gravel, close" and "mixed rounded gravel under a goldfish"; ribbon grass, "Vallisneria, whole plant" and "with an air diffuser";
leaves, "a broad-leaved plant (anubias) in gravel"; the castle and the pot, what every pet shop sells: moulded resin, stone courses, washed dark in the joints and green on top. (references/photos_set.jpg)
"""
from __future__ import annotations

import functools
import json
import math
import sys
import time
from collections import namedtuple

import numpy as np
from numba import njit

from aquarium.service.world import goldfish_set as GS
from aquarium.tools import noise as N

Mesh = namedtuple("Mesh", "points faces normals uv colours two")
WIDE, HIGH = 1.65, .928125
PITS = 0                                        # v2: a kept tank's gravel lies level; v1's 26 dug bowls drew as pale ovals in the engine
TILE, TILE_PX = .36, 1536                       # the gravel's map: metres across, and its points (.23 mm each)
lin = lambda *c: np.array(c, float) ** 2.2      # noqa: E731  (a colour as the eye names it, to light)


def tanks() -> dict:
    from aquarium.service.world import base
    return {t["screen"]: t for t in base.read("goldfish")["tanks"]}


def smooth(P, F):
    n = np.zeros_like(P)
    a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
    fn = np.cross(b - a, c - a)
    for i in range(3):
        for k in range(3):
            n[:, k] += np.bincount(F[:, i], fn[:, k], len(P))
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15)


def grid_faces(nu, nv, wrap=False):
    """Of points laid u by v (u fastest); counter-clockwise when u is right and v is up."""
    u, v = np.meshgrid(np.arange(nu if wrap else nu - 1), np.arange(nv - 1))
    a, b = (v * nu + u).ravel(), (v * nu + (u + 1) % nu).ravel()
    c, d = b + nu, a + nu
    return np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])


def join(ms):
    at, F = 0, []
    for m in ms:
        F.append(m.faces + at)
        at += len(m.points)
    return Mesh(np.concatenate([m.points for m in ms]), np.concatenate(F), *(np.concatenate([getattr(m, k) for m in ms]) for k in ("normals", "uv", "colours", "two")))


def fbm(P, scale, octaves=4, seed=0):
    return N.fbm(np.asarray(P, float) / scale, octaves, seed)


# ---------------------------------------------------------------------------------------------------------------- the gravel

GRAINS = [(.30, lin(.80, .72, .58)), (.18, lin(.86, .81, .72)), (.14, lin(.66, .54, .40)), (.10, lin(.55, .42, .31)), (.10, lin(.63, .60, .56)), (.08, lin(.93, .91, .86)), (.06, lin(.44, .41, .39)), (.04, lin(.70, .45, .30))]


@njit(cache=True)
def _stamp(n, C, half, R, top, col, H, K, who):
    """Lay each rounded grain (an ellipsoid) onto the tile, round its edges: the highest skin is what is seen."""
    for i in range(len(C)):
        r = max(half[i, 0], half[i, 1], half[i, 2])
        A = np.zeros((3, 3))
        for a in range(3):                                       # the quadratic form of the turned ellipsoid
            for b in range(3):
                for k in range(3):
                    A[a, b] += R[i, a, k] * R[i, b, k] / half[i, k] ** 2
        for y in range(int(C[i, 1] - r) - 1, int(C[i, 1] + r) + 2):
            for x in range(int(C[i, 0] - r) - 1, int(C[i, 0] + r) + 2):
                dx, dy = x + .5 - C[i, 0], y + .5 - C[i, 1]
                b, c = A[0, 2] * dx + A[1, 2] * dy, A[0, 0] * dx * dx + A[1, 1] * dy * dy + 2 * A[0, 1] * dx * dy - 1
                q = b * b - A[2, 2] * c
                if q <= 0:
                    continue
                h = top[i] + (-b + math.sqrt(q)) / A[2, 2]
                yy, xx = y % n, x % n
                if h > H[yy, xx]:
                    H[yy, xx], who[yy, xx] = h, i


@functools.lru_cache(maxsize=1)
def gravel_tile(n=TILE_PX, seed=4):
    """(height in metres, colour linear, roughness): grains 3 to 9 mm, mostly 5, lying as they fell, the same past every edge."""
    rng, per = np.random.default_rng(seed), n / TILE
    m = int(TILE ** 2 / .0052 ** 2 * 3.2)
    size = np.clip(rng.lognormal(math.log(.0026), .28, m), .0014, .0046) * per          # half a grain's length, in points of the tile
    half = np.stack([size, size * rng.uniform(.66, .97, m), size * rng.uniform(.52, .85, m)], 1)
    q = rng.normal(size=(m, 4)) * [1, .28, .28, 1]                                      # they lie flat, more or less
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    w, x, y, z = q.T
    R = np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)], 1), np.stack([2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)], 1),
                  np.stack([2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], 1)], 1)
    C = rng.uniform(0, n, (m, 2))
    top = rng.beta(2.2, 1.6, m) * .0046 * per - half[:, 2] * .6
    H, who = np.full((n, n), -9.0 * per / 1000), np.full((n, n), -1, np.int64)
    _stamp(n, C, half, R, top, None, H, None, who)
    share = np.cumsum([g[0] for g in GRAINS]) / sum(g[0] for g in GRAINS)
    tone = np.array([g[1] for g in GRAINS])[np.searchsorted(share, rng.uniform(size=m))] * rng.uniform(.66, 1.02, (m, 1)) * rng.normal(1, .035, (m, 3))
    v, u = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
    P = np.stack([u, v, np.zeros_like(u)], -1).reshape(-1, 3) / per
    fine = N.fbm(P * 1400, 3, 7).reshape(n, n)                                          # specks and bands within a grain
    band = np.sin((P[:, 0].reshape(n, n) + .6 * P[:, 1].reshape(n, n)) * 5200 + 9 * fine + (who % 17))
    c = tone[np.maximum(who, 0)] * (1 + .16 * fine + .05 * band)[..., None]
    H = np.maximum(H, -.0016 * per) / per
    low = np.clip((H - np.percentile(H, 4)) / (np.percentile(H, 70) - np.percentile(H, 4)), 0, 1)
    c = c * (.42 + .58 * low)[..., None] * np.where(who < 0, .35, 1)[..., None]         # dirt and shade between them
    return H, np.clip(c, 0, 1), .48 + .22 * (1 - low)


@functools.lru_cache(maxsize=1)
def gravel_relief(blur=.00022):
    """The tile's own slopes (along x, along y): the grains' roundness, for the light; the mesh carries only the lumps."""
    from scipy import ndimage
    H, cell = ndimage.gaussian_filter(gravel_tile()[0], blur / TILE * TILE_PX, mode="wrap"), TILE / TILE_PX
    slope = [(np.roll(H, -1, a) - np.roll(H, 1, a)) / (2 * cell) for a in (1, 0)]
    k = 1 / np.sqrt(1 + (np.hypot(*slope) / 1.6) ** 2)                                  # where one grain hides another there is a cliff: a shadow does that, not the slope
    return slope[0] * k, slope[1] * k


@functools.lru_cache(maxsize=1)
def gravel_lumps():
    from scipy import ndimage
    return ndimage.gaussian_filter(gravel_tile()[0], .0009 / TILE * TILE_PX, mode="wrap")


def _tile_at(a, x, y):
    """A map of the tile at places in metres."""
    n = a.shape[0]
    u, v = (np.asarray(x) / TILE * n - .5) % n, (np.asarray(y) / TILE * n - .5) % n
    i, j = v.astype(int), u.astype(int)
    f, g = v - i, u - j
    if a.ndim == 3:
        f, g = f[..., None], g[..., None]
    i1, j1 = (i + 1) % n, (j + 1) % n
    return (a[i, j] * (1 - g) + a[i, j1] * g) * (1 - f) + (a[i1, j] * (1 - g) + a[i1, j1] * g) * f


def _tint(P):
    """Slow patches over the whole bed, so that the tile does not show: a little darker, a little browner, a breath of green to the back."""
    a, b = fbm(P, .23, 3, 21), fbm(P, .11, 3, 22)
    return np.stack([1 + .20 * a + .06 * b, 1 + .20 * a + .02 * b, 1 + .19 * a - .08 * b], 1)


def gravel(tank, fine=1.0):
    """The bed, its grains standing up out of it: finest near the glass, and the cut face of it that lies against the front glass."""
    H = gravel_lumps()
    deep = tank["shell"]["depth"]
    zs = [0.0]
    while zs[-1] < deep:                                          # a step grows with the distance: it is seen ever more aslant and smaller
        zs.append(zs[-1] + (.0011 + .0035 * zs[-1] / deep) * fine)
    zs = -np.minimum(np.array(zs), deep)
    nx = int(WIDE / (.0013 * fine))
    x, z = np.meshgrid(np.linspace(-WIDE / 2, WIDE / 2, nx), zs)
    x, z = x.ravel(), z.ravel()
    y = GS.bed(tank, x, z)
    pit = np.zeros(len(x))                                        # they have dug: shallow bowls along the front
    rng = np.random.default_rng(int(1000 * tank["shell"]["substrate"][0]))
    for _ in range(PITS):
        px, pz, r, d = rng.uniform(-.75, .75), -rng.uniform(.04, .36), rng.uniform(.03, .075), rng.uniform(.002, .007)
        e = ((x - px) ** 2 + ((z - pz) * 1.2) ** 2) / r ** 2
        pit += d * (np.exp(-1.2 * (np.sqrt(e) - 1.25) ** 2 * 3) * .5 - np.exp(-e * 1.3))
    h = _tile_at(H, x, z)
    P = np.stack([x, y + np.clip(pit, -.008, .005) - .0008 + h, z], 1)
    F = grid_faces(nx, len(zs))
    top = Mesh(P, F, smooth(P - np.stack([0 * h, h, 0 * h], 1), F),              # its normals are the bed's own; the grains are in the map
                np.stack([x, z], 1), np.column_stack([np.clip(_tint(P), 0, 1.6) / 1.6, np.ones(len(P))]), np.zeros((len(P), 2)))
    # the face against the glass: from the picture's bottom edge up to the first row; grains pressed flat on the pane
    front = P[:nx]
    k = np.linspace(0, 1, 60)
    Q = np.stack([np.tile(front[:, 0], len(k)), (k[:, None] * front[None, :, 1]).ravel(), np.zeros(nx * len(k))], 1)
    Q[:, 2] = np.minimum(np.clip(_tile_at(H, Q[:, 0], Q[:, 1] + .13), -.0015, .0045) - .0045, 0) * np.repeat(1 - k ** 8, nx)
    f = grid_faces(nx, len(k))
    shade = np.repeat(.50 + .42 * k ** 2, nx)
    return join([top, Mesh(Q, f, np.tile([0, 0, 1.0], (len(Q), 1)), np.stack([Q[:, 0], Q[:, 1] + .13], 1), np.column_stack([np.clip(_tint(Q) * shade[:, None], 0, 1.6) / 1.6, shade]), np.ones((len(Q), 2)))])


# ---------------------------------------------------------------------------------------------------------------- stones

STONES = [lin(.47, .45, .42), lin(.56, .50, .43), lin(.40, .41, .43), lin(.60, .57, .52), lin(.46, .38, .33)]


def algae(P, n, seed, much=1.0, up=.25):
    """Where a film of green grows: on what faces the lamp, in patches."""
    return np.clip((n[:, 1] - up) * 1.3, 0, 1) * np.clip(.55 + 1.5 * fbm(P, .035, 4, seed), 0, 1) * much


GREEN, BROWN = lin(.36, .42, .22), lin(.36, .29, .20)


def stone(tank, k, step=.0018):
    x, z, a, b, c, deg = tank["stones"][k]
    seed = int(1000 * abs(x) + 10000 * a) + k
    rng = np.random.default_rng(seed)
    p = next(q for q in [q for q in GS.parts(tank) if q["name"] == "stone"][k:])
    nu = int(np.clip(2 * math.pi * a / step, 60, 620))
    nv = nu // 2
    th, ph = np.meshgrid(np.linspace(0, 2 * math.pi, nu, False), np.linspace(-math.pi / 2, math.pi / 2, nv))
    D = np.stack([np.cos(ph) * np.cos(th), np.sin(ph), -np.cos(ph) * np.sin(th)], -1).reshape(-1, 3)
    r = 1 + .085 * N.fbm(D * 1.3 + seed, 2, seed) + .020 * N.fbm(D * 5 + seed, 3, seed + 1)        # river-worn: slow lumps, hardly any small ones
    for _ in range(3):                                            # a worn flat or two
        d = rng.normal(size=3)
        d /= np.linalg.norm(d)
        lie = rng.uniform(.86, .95)
        t = D @ d * r
        r = r - .75 * np.maximum(t - lie, 0)
    P = p["at"] + (D * r[:, None] * p["half"]) @ p["turn"].T
    q = (D * p["half"]) * (1 + 0 * r[:, None])
    grain = N.fbm(q / .0016, 3, seed + 3)
    n0 = D / p["half"]
    n0 = (n0 / np.linalg.norm(n0, axis=1, keepdims=True)) @ p["turn"].T
    P = P + n0 * (.00025 * grain[:, None] + .0009 * N.fbm(q / .009, 3, seed + 4)[:, None])
    F = grid_faces(nu, nv, wrap=True)
    n = smooth(P, F)
    base = STONES[seed % len(STONES)]
    vein = np.exp(-(np.abs(q @ rng.normal(size=3) / .028 + 1.1 * N.fbm(q / .05, 3, seed + 6)) / .035) ** 2) * (rng.uniform() < .4) * np.clip(.35 + 1.8 * N.fbm(q / .022, 3, seed + 9), 0, 1)
    c = base * (1 + .30 * N.fbm(q / .03, 4, seed + 5) + .22 * grain)[:, None] * rng.uniform(.85, 1.15)
    c = c + vein[:, None] * lin(.80, .78, .72) * .6
    g = algae(P, n, seed, .75)[:, None]
    c = c * (1 - g) + g * GREEN * (1 + .3 * grain)[:, None]
    foot = np.clip((P[:, 1] - GS.bed(tank, P[:, 0], P[:, 2])) / .02, 0, 1)
    ao = .35 + .65 * foot
    return Mesh(P, F, n, np.stack([th.ravel() * a, ph.ravel() * b], 1), np.column_stack([np.clip(c, 0, 1), ao]), np.zeros((len(P), 2)))


# ---------------------------------------------------------------------------------------------------------------- the castle

def _box(p, c, h, r=.0):
    q = np.abs(p - c) - (np.asarray(h) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r


def _soft(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def _courses(u, v, seed, long=.026, high=.0125):
    """Stone courses on a wall's own skin (u along, v up, metres): (how deep in a joint 0..1, each stone's own number 0..1, its proudness)."""
    row = np.floor(v / high + .12 * np.sin(u * 60))
    fv = v / high + .12 * np.sin(u * 60) - row
    rnd = lambda a, s: np.modf(np.abs(np.sin(a * 127.1 + s * 311.7) * 43758.5453))[0]      # noqa: E731
    stretch = .78 + .5 * rnd(row, seed)
    w = u / (long * stretch) + .5 * (row % 2) + rnd(row, seed + 1)
    col = np.floor(w)
    fu = w - col
    me = rnd(col * 7.3 + row * 3.1, seed + 2)
    d = np.minimum(np.minimum(fu, 1 - fu) * long * stretch, np.minimum(fv, 1 - fv) * high)
    return np.clip(1 - d / .0019, 0, 1), me, rnd(col * 1.7 + row * 9.2, seed + 3)


def castle_field(p):
    """The castle before its `size`: signed distance (m), with its joints, windows and the wear of a mould. p (..., 3): its own frame, y up from its foot."""
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    out = np.full(x.shape, 1.0)
    joint, me = np.zeros(x.shape), np.zeros(x.shape)

    def put(d, u, v, seed, deep=.0021):
        nonlocal out, joint, me
        j, stone_, proud = _courses(u, v, seed)
        d = d + deep * j ** 1.4 - .0011 * proud * (1 - j)
        near = d < out
        joint, me = np.where(near, j, joint), np.where(near, stone_, me)
        out = _soft(d, out, .004)
    for k, (tx, r, top) in enumerate(((-.135, .053, .352), (.135, .045, .252))):
        a, rr = np.arctan2(z, x - tx), np.hypot(x - tx, z)
        lean = r * (1 + .10 * np.clip((.10 - y) / .10, 0, 1) ** 2)                       # a foot a little wider
        put(np.maximum(rr - lean, np.abs(y - top / 2) - top / 2), a * r, y, 5 + k)
        lip = np.maximum(np.abs(rr - r * 1.02) - .013, np.abs(y - top - .006) - .010)     # the ledge that carries the battlements, on its corbels
        put(np.minimum(lip, 9), a * r, y + .004, 8 + k)
        cor = np.maximum(np.maximum(np.abs(rr - r * 1.05) - .010, np.abs(y - top + .012) - .010), np.abs(np.modf(np.abs(a / (2 * np.pi) * 14 + 7.25))[0] - .5) * .30 * r / .6 - .035 * r / .6 * 1.6)
        out = np.minimum(out, cor)
        mer = np.maximum(np.maximum(np.abs(rr - r * 1.12) - .0065, np.abs(y - top - .026) - .013), (np.abs(np.modf(np.abs(a / (2 * np.pi) * 8 + 4.0))[0] - .5) - .29) * 2 * np.pi * r / 8)
        put(mer, a * r, y, 11 + k)
        out = np.maximum(out, -np.maximum(rr - r * .86, np.abs(y - top - .03) - .026))     # hollow at the top
        for (ang, h) in (((.9, .27), (1.9, .17), (2.5, .30)) if k == 0 else ((1.35, .17), (.35, .20))):      # window slits, with a round head
            da = (a - ang + np.pi) % (2 * np.pi) - np.pi
            u, v = da * r, y - h
            slot = np.maximum(np.where(v > .010, np.hypot(u, v - .010) - .0062, np.maximum(np.abs(u) - .0062, -v - .014)), r - .012 - rr)
            frame = np.maximum(np.where(v > .010, np.hypot(u, v - .010) - .0105, np.maximum(np.abs(u) - .0105, -v - .018)), rr - r * 1.0 - .0035)
            out = np.where((np.abs(da) < 1.2) & (rr > .5 * r), np.maximum(np.minimum(out, np.maximum(frame, r - .02 - rr)), -slot), out)
    # the wall between, with the arch through it
    ax, ay = GS.ARCH
    wall = _box(p, (0, .118, 0), (.100, .132, .038), .003)
    hole = np.where(y > ay - ax, np.hypot(x, y - (ay - ax)) - ax, np.abs(x) - ax)
    put(wall, x + .011 * np.sign(z), y, 14)
    ring = np.maximum(np.maximum(np.abs(hole - .008) - .008, np.abs(z) - .0415), -(y - .002))
    ang = np.arctan2(y - (ay - ax), x)
    gap = np.where(y > ay - ax, np.abs(np.modf(np.abs(ang / np.pi * 9))[0] - .5), np.abs(np.modf(np.abs(y / .0125))[0] - .5))
    out = np.minimum(out, ring + .0018 * np.clip((gap - .43) / .07, 0, 1))
    joint = np.where(ring < out + .001, np.clip((gap - .43) / .07, 0, 1), joint)
    out = np.maximum(out, -np.maximum(hole, np.abs(z) - .2))
    walk = _box(p, (0, .253, 0), (.100, .005, .044), .002)
    put(walk, x, y, 17, .001)
    for mx in (-.066, -.022, .022, .066):
        for side in (-1, 1):
            put(_box(p, (mx, .268, side * .037), (.0125, .013, .0065), .002), x, y, 18, .0014)
    plinth = np.maximum(_box(p, (0, -.004, 0), (.20, .020, .070), .012), -np.maximum(np.abs(x) - ax + .006, .010 - y))
    out = _soft(out, plinth + .0035 * N.fbm(p.reshape(-1, 3) / .016, 3, 3).reshape(x.shape), .010)
    return out, joint, me


def castle(tank, cell=.0021):
    """The ornament in the tank: one skin from its field, painted as moulded resin is: grey-buff, dark washed into the joints, light on the edges, green on top."""
    from aquarium.tools.reef_mesh import compact, surface_nets
    at, R, size = GS.castle_frame(tank)
    lo, hi = np.array([-.215, -.01, -.085]), np.array([.215, .405, .085])
    h = cell / size
    n = np.ceil((hi - lo) / h).astype(int) + 1
    D = np.empty(n, np.float32)
    ys, zs = lo[1] + h * np.arange(n[1]), lo[2] + h * np.arange(n[2])
    Y, Z = np.meshgrid(ys, zs, indexing="ij")
    for i in range(0, n[0], 16):
        xs = lo[0] + h * np.arange(i, min(i + 16, n[0]))
        p = np.stack(np.broadcast_arrays(xs[:, None, None], Y[None], Z[None]), -1)
        D[i:i + len(xs)] = castle_field(p)[0] + .0009 * N.fbm(p.reshape(-1, 3) / .012, 3, 9).reshape(p.shape[:3])
    V, F = surface_nets(D, lo, h)
    V, F = compact(V, F)
    d, joint, me = castle_field(V)
    e = .0015                                                     # how proud a point stands of what is round it: edges light, corners dark
    ways = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]]) * 3 * e
    nl = smooth(V, F)
    round_ = np.mean([castle_field(V + w)[0] for w in ways], 0) / (3 * e)
    open_ = np.clip(np.mean([np.clip(castle_field(V + nl * s)[0] / s, 0, 1) for s in (.006, .014, .030)], 0), 0, 1)
    P = at + (V * size) @ R.T
    n = smooth(P, F)
    mott = N.fbm(V / .011, 4, 31)
    c = (lin(.60, .555, .475)[None] * (.80 + .42 * me[:, None]) + (me[:, None] > .82) * lin(.30, .20, .12) * .35) * (1 + .22 * mott[:, None])
    c = c * (1 - .72 * joint[:, None] ** .8) * (.55 + .45 * open_[:, None])
    c = c + np.clip(round_ - .18, 0, 1)[:, None] * lin(.80, .76, .68) * .9                # rubbed edges
    g = algae(P, n, 41, .85, .10)[:, None]
    low = np.clip(1 - (P[:, 1] - GS.bed(tank, P[:, 0], P[:, 2])) / .10, 0, 1)[:, None] * np.clip(.5 + 1.4 * N.fbm(V / .03, 3, 44), 0, 1)[:, None] * .55
    c = c * (1 - g) + g * GREEN * (1 + .4 * mott[:, None])
    c = c * (1 - low) + low * (.5 * GREEN + .5 * BROWN)
    keep = P[:, 1] > GS.bed(tank, P[:, 0], P[:, 2]) - .012         # what is deep in the gravel is nobody's
    F = F[keep[F].any(1)]
    foot = np.clip((P[:, 1] - GS.bed(tank, P[:, 0], P[:, 2])) / .025, 0, 1)
    col = np.column_stack([np.clip(c, 0, 1), open_ * (.4 + .6 * foot)])
    P, F, n, uv, col = compact(P, F, n, np.stack([V[:, 0] + V[:, 2], V[:, 1]], 1) * size, col)
    return Mesh(P, F, n, uv, col, np.zeros((len(P), 2)))


# ---------------------------------------------------------------------------------------------------------------- the pot

def pot(tank, step=.0016):
    """A thrown terracotta pot on its side: a rolled rim, throwing lines, lime bloom, green on its upper side; hollow, with a hole in its foot."""
    at, R, r, long = GS.pot_frame(tank)
    y0, y1, t = -long / 2, long / 2, .0062
    # its outline out of the axis: outside from the foot to the rim, then back down the inside
    k = np.array([[.012, y0], [r * .80 - .003, y0], [r * .80, y0 + .003], [r * .955, y1 - .040], [r * .955, y1 - .0375], [r * 1.035, y1 - .036], [r * 1.05, y1 - .033], [r * 1.06, y1 - .003], [r * 1.045, y1], [r * .985, y1],
                  [r * .965, y1 - .003], [r * .93, y1 - .040], [r * .80 - t, y0 + t], [.012, y0 + t], [.012, y0]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(k, axis=0), axis=1))]
    q = np.unique(np.r_[np.arange(0, s[-1], step), s])
    rad, y = np.interp(q, s, k[:, 0]), np.interp(q, s, k[:, 1])
    nu = int(2 * math.pi * r / step)
    a, j = np.meshgrid(np.linspace(0, 2 * math.pi, nu, False), np.arange(len(q)))
    a, j = a.ravel(), j.ravel()
    V = np.stack([np.cos(a) * rad[j], y[j], -np.sin(a) * rad[j]], 1)
    lines = np.sin(y[j] * 2 * math.pi / .0047 + 1.5 * np.sin(y[j] * 90)) * .00022 + .0007 * N.fbm(V / .03, 3, 51) + .00018 * N.fbm(V / .0016, 2, 52)
    V = V * (1 + (lines / np.maximum(rad[j], .02))[:, None] * [1, 0, 1])
    P = at + V @ R.T
    F = grid_faces(nu, len(q), wrap=True)
    n = smooth(P, F)
    inside = q[j] > s[9]
    c = lin(.70, .40, .27) * (1 + .20 * N.fbm(V / .02, 4, 53) + .12 * N.fbm(V / .002, 2, 54))[:, None]
    bloom = np.clip(.15 + 1.6 * N.fbm(V / .028, 4, 55), 0, 1)[:, None] * .45
    c = c * (1 - bloom) + bloom * lin(.80, .72, .62)
    g = algae(P, n, 56, .85, .05)[:, None] * np.where(inside, .4, 1)[:, None]
    c = c * (1 - g) + g * GREEN
    foot = np.clip((P[:, 1] - GS.bed(tank, P[:, 0], P[:, 2])) / .02, 0, 1)
    open_ = np.where(inside, np.clip(.16 + .84 * ((V[:, 1] - y0) / long) ** 2, 0, 1), 1.0) * (.4 + .6 * foot)
    return Mesh(P, F, n, np.stack([a * r, q[j]], 1), np.column_stack([np.clip(c, 0, 1), open_]), np.zeros((len(P), 2)))


# ---------------------------------------------------------------------------------------------------------------- the plants

def _strip(line, side, width, thick, across, colour, sway, beat, clear, cup=0.0, wave=None):
    """A thin leaf as two skins back to back along a line (n, 3), `side` (n, 3) its breadth's way, `width` (n,) its half breadth."""
    n = len(line)
    t = np.gradient(line, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    side = side - t * (side * t).sum(1, keepdims=True)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    up = np.cross(t, side)
    u = np.linspace(-1, 1, across)
    w = np.zeros((n, across)) if wave is None else wave
    out = []
    for face in (1, -1):
        P = line[:, None] + side[:, None] * (u[None, :, None] * width[:, None, None]) + up[:, None] * ((cup * u[None] ** 2 * width[:, None] + w + face * thick * (1 - u[None] ** 2) ** .5) [..., None])
        P = P.reshape(-1, 3)
        F = grid_faces(across, n)
        F = F if face < 0 else F[:, ::-1]
        N_ = smooth(P, F)
        out.append(Mesh(P, F, N_, np.stack([np.tile(u, n) * np.repeat(width, across), np.repeat(np.linspace(0, 1, n), across)], 1),
                        np.column_stack([colour(np.repeat(np.linspace(0, 1, n), across), np.tile(u, n), P, face), np.repeat(sway, across)]), np.tile([beat, clear], (len(P), 1))))
    return join(out)


def grass(tank, clump, along=46):
    """Ribbon grass: flat limp ribbons from one crown, seven to eleven millimetres wide, faint lines along them, the ends worn and bent over under the surface."""
    out, deep = [], tank["shell"]["depth"]
    for k, g in enumerate(b for b in GS.grass(tank) if b["clump"] == clump):
        rng = np.random.default_rng([clump, k, 3])
        s = np.linspace(0, 1, along)
        tall, top = g["tall"] * 1.12, HIGH - .012
        d = np.array([math.cos(g["yaw"]), 0, math.sin(g["yaw"])])
        ang = g["lean"] + g["curl"] * 1.0 * s ** 2 + .20 * np.sin(4 * s + 9 * k) * s
        step = tall / (along - 1)
        L = g["at"] + np.r_[np.zeros((1, 3)), np.cumsum(np.stack([np.sin(ang) * d[0], np.cos(ang), np.sin(ang) * d[2]], 1)[1:] * step, 0)]
        over = np.maximum(L[:, 1] - top, 0)                       # one that reaches the surface lies along under it
        L[:, 1] -= over
        L += over[:, None] * d * .9
        L[:, 0], L[:, 2] = np.clip(L[:, 0], -WIDE / 2 + .006, WIDE / 2 - .006), np.clip(L[:, 2], -deep + .008, -.02)
        tw = g["yaw"] + math.pi / 2 + rng.normal(0, .5) + rng.normal(0, 1.1) * s
        side = np.stack([np.cos(tw), 0 * s, np.sin(tw)], 1)
        width = g["wide"] / 2 * np.clip(s / .06, .45, 1) * np.clip((1 - s) / .05, .15, 1) ** .6
        tone, old = g["shade"], rng.uniform() < .22

        def colour(v, u, P, face, tone=tone, old=old, k=k):
            c = lin(.40, .56, .20) * (1 - .45 * v[:, None]) + lin(.33, .52, .16) * .45 * v[:, None]
            c = c * (1 + .13 * np.cos(u * 14) + .25 * N.fbm(P / .02, 3, 60 + k))[:, None] * tone
            pale = np.clip(1 - v / .10, 0, 1)[:, None]            # white at the crown
            c = c * (1 - pale) + pale * lin(.72, .74, .52)
            worn = np.clip((v - (.72 if old else .955)) / .05, 0, 1)[:, None]
            film = np.clip(.2 + 1.8 * N.fbm(P / .013, 3, 80 + k), 0, 1)[:, None] * np.clip((v - .35) * 1.2, 0, 1)[:, None] * .45
            c = c * (1 - film) + film * BROWN
            return np.clip(c * (1 - .7 * worn) + .7 * worn * lin(.45, .36, .20), 0, 1)
        out.append(_strip(L, side, width, .00035, 7, colour, s ** 1.5, rng.uniform(), .55, cup=.18 * rng.normal()))
    return join(out)


def leaves(tank, plant, along=44, across=23):
    """A broad-leaved plant (an anubias, or with `narrow` an Amazon sword's rosette) tied to its stone: thick stalks from a creeping stem, stiff oval blades with a pale midrib and arching veins, older ones spotted."""
    out = []
    mine = [b for b in GS.leaves(tank) if b["plant"] == plant]
    size, narrow = tank["leaves"][plant]["size"], tank["leaves"][plant].get("narrow")      # narrow: a rosette of long blades from the gravel (an Amazon sword), half as wide as this of its length
    foot = np.mean([b["at"] for b in mine], 0)
    s = np.linspace(0, 1, 30)
    ring = lambda line, r, c, sway, beat: _tube(line, r, c, sway, beat)      # noqa: E731
    if not narrow:                                                       # an anubias's creeping stem
        stem = foot + np.stack([(s - .5) * size * 1.3, -.004 + .010 * np.sin(5 * s), .010 * np.sin(4 * s)], 1)
        out.append(ring(stem, np.full(30, .0052) * (1 + .16 * np.sin(s * 60)), lin(.33, .36, .19), np.zeros(30), .5))
    for k, g in enumerate(mine):
        rng = np.random.default_rng([plant, k, 5])
        a = g["yaw"]
        d = np.array([math.cos(a), 0, math.sin(a)])
        s = np.linspace(0, 1, 18)
        el = g["steep"] + .25 * (1 - s)
        L = g["at"] + np.r_[np.zeros((1, 3)), np.cumsum((np.cos(el)[:, None] * d + np.sin(el)[:, None] * [0, 1, 0])[1:] * g["stalk"] / 17, 0)]
        out.append(ring(L, np.full(18, .0019), lin(.36, .46, .20), .25 * s, .1 + .8 * rng.uniform()))
        s = np.linspace(0, 1, along)
        el = g["steep"] + .05 - .95 * s * rng.uniform(.6, 1.1)
        B = L[-1] + np.r_[np.zeros((1, 3)), np.cumsum((np.cos(el)[:, None] * d + np.sin(el)[:, None] * [0, 1, 0])[1:] * g["blade"] / (along - 1), 0)]
        side = np.cross(d, [0, 1.0, 0]) + np.array([0, 1.0, 0]) * math.sin(g["roll"])
        half = (narrow or .33) * g["blade"] * np.sin(np.pi * np.clip(s, 0, 1) ** (.72 if not narrow else .9)) ** .75 * (1 - .12 * s) + .0012
        u = np.linspace(-1, 1, across)
        S, U = np.meshgrid(s, u, indexing="ij")
        ribs = np.modf(np.abs(S * 9.0 - 2.4 * np.abs(U) ** 1.15 + 20))[0]
        rib = np.exp(-((ribs - .5) / .10) ** 2) * np.clip(1.1 - np.abs(U), 0, 1)
        wave = -.0011 * np.exp(-(U / .05) ** 2) + .0005 * rib + .0035 * np.sin(6 * S + 7 * k) * np.abs(U) ** 2 * g["blade"] / .1
        tone, old = g["shade"], rng.uniform() < .35

        def colour(v, w, P, face, tone=tone, old=old, k=k, rib=rib):
            c = (lin(.22, .42, .17) if not narrow else lin(.30, .52, .18)) * tone * (1 + .22 * N.fbm(P / .02, 4, 90 + k))[:, None]
            mid = np.exp(-(w / .045) ** 2)[:, None] * .75
            c = c * (1 + .35 * rib.ravel()[:, None]) * (1 - mid) + mid * lin(.52, .66, .34)
            spot = np.clip(3.2 * N.fbm(P / .006, 3, 120 + k) - (1.0 if old else 1.7), 0, 1)[:, None] * .7       # dark spots of algae
            c = c * (1 - spot) + spot * lin(.17, .20, .10)
            rim = np.clip((np.abs(w) - .9) / .1, 0, 1)[:, None] * (.6 if old else .25)
            c = c * (1 - rim) + rim * lin(.42, .36, .16)
            return np.clip(c * (1.0 if face > 0 else 1.35), 0, 1)
        out.append(_strip(B, np.tile(side, (along, 1)), half, .00045, across, colour, .25 + .35 * s, .1 + .8 * rng.uniform(), .30, cup=.16, wave=wave))
    return join(out)


def _tube(line, r, colour, sway, beat, around=10):
    n = len(line)
    t = np.gradient(line, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    a = np.cross(t, [.3, .2, .93])
    a /= np.linalg.norm(a, axis=1, keepdims=True)
    b = np.cross(t, a)
    q = np.linspace(0, 2 * math.pi, around, False)
    P = (line[:, None] + r[:, None, None] * (np.cos(q)[None, :, None] * a[:, None] + np.sin(q)[None, :, None] * b[:, None])).reshape(-1, 3)
    F = grid_faces(around, n, wrap=True)
    nn = smooth(P, F)
    if ((P - np.repeat(line, around, 0)) * nn).sum() < 0:
        F, nn = F[:, ::-1], -nn
    c = np.asarray(colour) * (1 + .25 * N.fbm(P / .008, 3, 7))[:, None]
    return Mesh(P, F, nn, np.stack([np.tile(q, n) * .002, np.repeat(np.linspace(0, 1, n), around)], 1), np.column_stack([np.clip(c, 0, 1), np.repeat(sway, around)]), np.tile([beat, .1], (len(P), 1)))


def meshes(screen, fine=1.0) -> dict:
    t = tanks()[screen]
    out = {"gravel": gravel(t, fine), "stones": join([stone(t, k, .0018 * fine) for k in range(len(t["stones"]))])}
    if "castle" in t:
        out["castle"] = castle(t, .0021 * fine)
    if "pot" in t:
        out["pot"] = pot(t, .0016 * fine)
    out["grass"] = join([grass(t, k) for k in range(len(t["grass"]))])
    out["leaves"] = join([leaves(t, k) for k in range(len(t["leaves"]))])
    return out


# ---------------------------------------------------------------------------------------------------------------- looking: one lamp above, shadows, soft light; no engine

@njit(cache=True, fastmath=True)
def _cover(scr, dep, F, first, zb, ids, bary):
    h, w = zb.shape
    for n in range(len(F)):
        a, b, c = F[n]
        if dep[a] <= .02 or dep[b] <= .02 or dep[c] <= .02:
            continue
        ax, ay, bx, by, cx, cy = scr[a, 0], scr[a, 1], scr[b, 0], scr[b, 1], scr[c, 0], scr[c, 1]
        area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(area) < 1e-9:
            continue
        for y in range(max(int(min(ay, by, cy)), 0), min(int(max(ay, by, cy)) + 1, h - 1) + 1):
            for x in range(max(int(min(ax, bx, cx)), 0), min(int(max(ax, bx, cx)) + 1, w - 1) + 1):
                px, py = x + .5, y + .5
                u = ((bx - px) * (cy - py) - (by - py) * (cx - px)) / area
                v = ((cx - px) * (ay - py) - (cy - py) * (ax - px)) / area
                if u < 0 or v < 0 or u + v > 1:
                    continue
                q = u / dep[a] + v / dep[b] + (1 - u - v) / dep[c]
                if q > zb[y, x]:
                    zb[y, x], ids[y, x] = q, first + n
                    bary[y, x, 0], bary[y, x, 1] = u / dep[a] / q, v / dep[b] / q


LAMP = np.array([.10, 1.45, -.12])              # above the water; it is a bar a metre long, so shadows run soft sideways
SHADE = .0015                                    # metres a point of the shadow map


class Shadow:
    """The height of the highest thing over each place, along the slanting light, as a soft shadow."""

    def __init__(self, things):
        self.k = np.array([-.10, -.16])          # how far the light drifts in x and z for each metre down
        w, d = int(1.75 / SHADE), int(.75 / SHADE)
        zb, ids, bary = np.zeros((d, w)), np.full((d, w), -1), np.zeros((d, w, 2))
        for m in things:
            P = m.points
            dep = 3 - P[:, 1]
            _cover(self.at(P), dep, m.faces, 0, zb, ids, bary)
        self.h = np.where(zb > 0, 3 - 1 / np.maximum(zb, 1e-9), -1)

    def at(self, P):
        return np.stack([(P[:, 0] + self.k[0] * P[:, 1] + .875) / SHADE, (P[:, 2] + self.k[1] * P[:, 1] + .70) / SHADE], 1)

    def lit(self, P, soft=.030):
        q, out = self.at(P), np.zeros(len(P))
        rng = np.random.default_rng(1)
        k = 24
        for i in range(k):                        # places round it, further the higher what shades it is: a long lamp's soft edge
            a, r = 2.4 * i, ((i + .5) / k) ** .5
            turn = rng.uniform(0, 6.3, len(P))
            dx, dz = r * np.cos(a + turn), r * np.sin(a + turn)
            j = np.clip((q + np.stack([dx, dz], 1) * .003 / SHADE).astype(int), 0, [self.h.shape[1] - 1, self.h.shape[0] - 1])
            over = np.maximum(self.h[j[:, 1], j[:, 0]] - P[:, 1], 0)
            wide = np.clip(over * .35, .002, soft * 2.2)
            j = np.clip((q + np.stack([dx * 1.8, dz * .8], 1) * wide[:, None] / SHADE).astype(int), 0, [self.h.shape[1] - 1, self.h.shape[0] - 1])
            out += self.h[j[:, 1], j[:, 0]] < P[:, 1] + .0035 + .35 * wide
        return out / k


def paint(things, eye, project, size, shadow, water=(.075, .092, .098), loss=(.42, .20, .24), back=None, glass=0.0):
    """things: {name: Mesh}. project(P) -> (pixels (n, 2), distance (n,)). Linear light, h x w x 3, and the distance map."""
    w, h = size
    zb, ids, bary = np.zeros((h, w)), np.full((h, w), -1), np.zeros((h, w, 2))
    first, rows = 0, []
    for name, m in things.items():
        scr, dep = project(m.points)
        _cover(np.ascontiguousarray(scr), np.ascontiguousarray(dep), m.faces, first, zb, ids, bary)
        rows.append((first, name, m))
        first += len(m.faces)
    pic = np.zeros((h, w, 3)) + np.asarray(water) if back is None else back.copy()
    grains = None
    for first, name, m in rows:
        y, x = np.nonzero((ids >= first) & (ids < first + len(m.faces)))
        if not len(y):
            continue
        F, b = m.faces[ids[y, x] - first], np.concatenate([bary[y, x], 1 - bary[y, x].sum(1, keepdims=True)], 1)
        at = lambda a: (a[F] * b[..., None]).sum(1)      # noqa: B023, E731
        P, n, c, uv = at(m.points), at(m.normals), at(m.colours), at(m.uv)
        rough, through = np.full(len(P), .62), np.zeros(len(P))
        if name == "gravel":
            grains = grains or gravel_tile()
            c = np.column_stack([c[:, :3] * 1.6 * _tile_at(grains[1], uv[:, 0], uv[:, 1]), c[:, 3]])
            rough = _tile_at(grains[2], uv[:, 0], uv[:, 1])
            sx, sy = (_tile_at(a, uv[:, 0], uv[:, 1]) for a in gravel_relief())
            face = at(m.two)[:, 0] > .5                            # (its second UV: 1 on the face that lies against the glass)
            n = n - np.column_stack([sx, np.where(face, sy, 0), np.where(face, 0, sy)])
        elif name in ("grass", "leaves"):
            through, c = at(m.two)[:, 1], np.column_stack([c[:, :3], np.ones(len(c))])
            rough[:] = .38
        elif name == "castle":
            rough[:] = .72
        elif name == "stones":
            rough[:] = .5
        v = eye - P
        v /= np.linalg.norm(v, axis=1, keepdims=True)
        n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        n = np.where((n * v).sum(1, keepdims=True) < -.15, -n, n)
        to = LAMP - P
        to[:, 0] = np.clip(0, to[:, 0] - .45, to[:, 0] + .45)
        l = to / np.linalg.norm(to, axis=1, keepdims=True)
        sun = shadow.lit(P)
        nl = (n * l).sum(1)
        k = 1.9 * np.clip(nl, 0, 1) * sun
        amb = (.30 + .34 * (n[:, 1] * .5 + .5)) * (.25 + .75 * c[:, 3])
        half = l + v
        half /= np.linalg.norm(half, axis=1, keepdims=True)
        a2 = np.clip(rough, .1, 1) ** 4
        g = a2 / (np.pi * ((n * half).sum(1).clip(0, 1) ** 2 * (a2 - 1) + 1) ** 2) * .012 * np.clip(nl * 3, 0, 1) * sun
        o = c[:, :3] * (k + amb)[:, None] + g[:, None] + c[:, :3] * [1.0, 1.05, .55] * (through * 1.5 * np.clip(-nl, 0, 1) * sun)[:, None]
        far = 1 / zb[y, x] - glass
        keep = np.exp(-np.asarray(loss) * np.maximum(far, 0)[:, None])
        pic[y, x] = o * keep + np.asarray(water) * (1 - keep)
    return pic, zb


def _show(pic, ss):
    h, w = pic.shape[:2]
    pic = pic.reshape(h // ss, ss, w // ss, ss, 3).mean((1, 3))
    pic = pic * (1 + pic / 6) / (1 + pic)
    return (np.clip(np.where(pic <= .0031308, pic * 12.92, 1.055 * np.maximum(pic, 1e-9) ** (1 / 2.4) - .055), 0, 1) * 255).astype(np.uint8)


def near(things, middle, toward, across, size=(760, 560), ss=2, shadow=None):
    """A thing from near: the eye `toward` (a direction) from `middle`, the picture `across` metres wide there."""
    d = np.asarray(toward, float) / np.linalg.norm(toward)
    eye = np.asarray(middle, float) + d * across * 2.4
    right = np.cross([0, 1.0, 0], d)
    right /= np.linalg.norm(right)
    up = np.cross(d, right)
    w, h = size[0] * ss, size[1] * ss

    def project(P):
        q = P - eye
        k = -(q @ d)
        s = w / across * across * 2.4 / np.maximum(k, 1e-6)
        return np.stack([w / 2 + (q @ right) * s, h / 2 - (q @ up) * s], 1), k
    pic, _ = paint(things, eye, project, (w, h), shadow or Shadow(things.values()), glass=across * 2.0)
    return _show(pic, ss)


# one fish of each picture of a TV: (screen, x, y above the bottom edge, z, the way its nose points (degrees from the viewer's right, + away), nose up, look, metres, pose)
FISH = [("south-screen", .42, .185, -.13, 180, -26, 0, .115, {"swing": .1, "mouth": .6, "k": (-.2, .2, .1), "pect": .3}), ("south-screen", .02, .47, -.30, 25, 4, 1, .105, {"swing": -.35, "pect": .7}),
        ("south-screen", -.52, .60, -.22, -60, 0, 4, .120, {"swing": .3, "pect": .1}), ("south-screen", .62, .235, -.36, 60, -20, 3, .095, {"swing": .2, "mouth": .7, "pect": .5}),
        ("north-screen", -.10, .18, -.11, 0, -24, 1, .120, {"swing": -.1, "mouth": .5, "pect": .4}), ("north-screen", -.55, .50, -.20, 40, 5, 2, .105, {"swing": .5, "pect": .2}),
        ("north-screen", .20, .62, -.34, 200, 0, 0, .110, {"swing": -.3, "pect": .8}), ("north-screen", .02, .33, -.05, -88, 3, 0, .100, {"mouth": 1.0, "k": (.3, .3, .2), "pect": .3})]


def _axes(yaw, pitch):
    a, p = math.radians(yaw), math.radians(pitch)
    nose = np.array([math.cos(a) * math.cos(p), math.sin(p), -math.sin(a) * math.cos(p)])
    tail = -nose
    right = np.cross(nose, [0, 1.0, 0])
    right /= np.linalg.norm(right)
    return np.stack([right, np.cross(tail, right), tail], 1)


class Still:
    """One tank through its real pane at life size, drawn once; then any fish in it, frame after frame. crop: (right, up of the pane's middle, wide): a piece of the same picture."""

    def __init__(self, screen, px=1280, ss=2, fine=1.0, crop=None):
        from aquarium.service.world.tank_shell import K
        from aquarium.tools import goldfish_sketch as S
        pane, t = S.panes()[screen], tanks()[screen]
        self.e = e = np.asarray(pane["eye"], float) - pane["mid"] + [0, HIGH / 2, 0]
        began = time.thread_time()
        said = lambda what: print(f"{what}: {time.thread_time() - began:.0f} s", flush=True)      # noqa: E731
        things = meshes(screen, fine)
        said("meshes")
        self.sh = Shadow(list(things.values()))
        self.cx, self.cy, wide = crop or (0.0, 0.0, WIDE)
        self.ss, self.size = ss, (px * ss, int(px * 9 / 16) * ss)
        self.sc, (w, h) = px * ss / wide, self.size
        said("shadows")
        back = _box_back(e, self.project, self.size, t, self.cx, self.cy, self.sc)          # the box itself: back wall, end glass, surface
        self.true = np.array([e[0], e[1], e[2] * K])
        self.pic, self.zb = paint(things, self.true, self.project, self.size, self.sh, back=back, glass=e[2])
        x, y = (np.arange(w) + .5 - w / 2) / self.sc + self.cx, (h / 2 - np.arange(h) - .5) / self.sc + self.cy + HIGH / 2
        k = 1 / np.maximum(self.zb, 1e-6)                                      # where each point of the picture lies in the water, for the fish's shadows
        self.at = np.stack([e[0] + (x[None] - e[0]) * k / e[2], e[1] + (y[:, None] - e[1]) * k / e[2], (e[2] - k) * K], -1)
        self.solid = self.zb > 1e-6
        said("the tank's picture")

    def project(self, P):
        from aquarium.service.world.tank_shell import K
        e, (w, h) = self.e, self.size
        q = P * [1, 1, 1 / K]                                                  # the water squashed toward the glass
        k = e[2] - q[:, 2]
        g = e[:2] + (q[:, :2] - e[:2]) * (e[2] / k)[:, None]
        return np.stack([(g[:, 0] - self.cx) * self.sc + w / 2, h / 2 - (g[:, 1] - HIGH / 2 - self.cy) * self.sc], 1), k

    def once(self):
        """The set averaged down to the picture's own size: what a long film uses (the fish are drawn twice the size of what they are laid on, whatever that is)."""
        k, (w, h) = self.ss, self.size
        small = lambda a: a.reshape(h // k, k, w // k, k, -1).mean((1, 3))      # noqa: E731
        self.pic, self.at = small(self.pic), small(self.at)
        self.zb, self.solid = small(self.zb)[..., 0], small(self.solid)[..., 0]
        self.size, self.sc, self.ss = (w // k, h // k), self.sc / k, 1
        return self

    def frame(self, swim, level=0):
        """swim: [(fish, mover, at, R, metres, pose), ...] in the tank's frame."""
        pic = self.pic.copy()
        for f, mv, at, R, metres, pose in swim:                                # a soft shadow under each: the lamp is a bar a metre long
            up = at[1] - .45 * metres - self.at[..., 1]
            r = .38 * metres + .35 * np.maximum(up, 0)
            d = (self.at[..., 0] - at[0]) ** 2 / (1.5 * r) ** 2 + (self.at[..., 2] - at[2] - .1 * np.maximum(up, 0)) ** 2 / r ** 2
            pic *= 1 - (self.solid * (up > -.01) * .62 * np.exp(-d) * np.minimum((.42 * metres / r) ** 1.5, 1))[..., None]
        for f, mv, at, R, metres, pose in sorted(swim, key=lambda q: q[2][2]):
            _sprite(pic, self.zb, f, mv, at, R, metres, pose, self.true, self.project, self.sc, self.sh, level)
        return _show(pic, self.ss)


def tv(screen, px=1280, ss=2, fine=1.0, bare=False, crop=None, fish=FISH):
    from aquarium.tools import goldfish_fish as G
    mv = G.Mover()
    swim = [] if bare else [(G.fish(look), mv, np.array([x, y, z]), _axes(yaw, pitch), metres, pose) for scr, x, y, z, yaw, pitch, look, metres, pose in fish if scr == screen]
    return Still(screen, px, ss, fine, crop).frame(swim)


def _box_back(e, project, size, t, cx, cy, sc):
    w, h = size
    from aquarium.service.world.tank_shell import K
    x, y = np.meshgrid((np.arange(w) + .5 - w / 2) / sc + cx, (h / 2 - np.arange(h) - .5) / sc + cy + HIGH / 2)
    d = np.stack([x - e[0], y - e[1], np.full(x.shape, -e[2])], -1)
    d[..., 2] *= K                                                  # in the true water
    deep, top = t["shell"]["depth"], HIGH
    with np.errstate(divide="ignore", invalid="ignore"):
        tb, te, ts = deep / -d[..., 2], np.where(d[..., 0] > 0, WIDE / 2 - x, -WIDE / 2 - x) / d[..., 0], np.where(d[..., 1] > 0, (top - y) / d[..., 1], 9e9)
    k = np.minimum(np.minimum(tb, te), ts)
    p = np.stack([x, y, 0 * x], -1) + k[..., None] * d
    light = .35 + .65 * np.clip(p[..., 1] / top, 0, 1) ** 1.3 * np.exp(-((p[..., 0] - .0) / .9) ** 2)
    c = np.array(t["shell"]["paint"]) * 1.1 * light[..., None]
    c = np.where((k == te)[..., None], c * .55 + .012, c)
    rip = N.fbm(np.stack([p[..., 0] / .05, p[..., 2] / .035, 0 * x], -1).reshape(-1, 3), 3, 9).reshape(x.shape)
    surf = np.array([.20, .25, .25]) * (1 + 1.6 * rip)[..., None] + np.array([.9, .95, .9]) * np.clip(rip - .32, 0, 1)[..., None] * 2
    c = np.where((k == ts)[..., None], surf, c)
    far = k * np.linalg.norm(d, axis=-1)
    keep = np.exp(-np.array([.42, .20, .24]) * far[..., None])
    return c * keep + np.array([.075, .092, .098]) * (1 - keep)


def _sprite(pic, zb, f, mv, at, R, metres, pose, eye, project, sc, sh, level=0):
    """A fish drawn by its own shaders from the eye's direction (scene_fish.picture), laid into the picture at its distance."""
    from aquarium.tools import goldfish_fish as G
    v = R.T @ ((eye - at) / np.linalg.norm(eye - at))              # the eye, as the fish has it: right, back, tail
    az, el = math.degrees(math.atan2(-v[0], -v[2])), math.degrees(math.asin(np.clip(v[1], -1, 1)))
    c, k = project(at[None])
    up_ = project((at + R[:, 1] * .02)[None])[0][0] - c[0]
    per = sc * eye_scale(k[0], eye)
    n = int(2 * metres * per * 1.35) // 2 * 2
    got = G.picture(f, mv, pose, view=(az, el), size=(2 * n, 2 * n), fill=(2 * metres * 135.0,), ss=1, centre=(0, 0, 0), up=(-R[1, 2], R[1, 0], R[1, 1]), light=3.2, level=level, water=(90, -90, 90))
    alpha = 1.0 - (got == [255, 0, 255]).all(2)                    # what no fish covers is this one colour: each point is fish or it is not
    p = np.minimum((got.astype(float) / 255) ** 2.2, .985)         # back through the shoulder that scene_fish.picture put on it: _show puts its own on
    a = 4.5 * (np.sqrt((1 - p) ** 2 + 4 * p / 9) - (1 - p)) * .95 * alpha[..., None]
    a, alpha = a.reshape(n, 2, n, 2, 3).mean((1, 3)), alpha.reshape(n, 2, n, 2).mean((1, 3))      # drawn at twice the size: a clear fin's points become a veil
    # upright in the picture: the turn between the fish's own back and the picture's up
    el_, az_ = math.radians(el), math.radians(az)
    e_ = np.array([math.cos(az_) * math.cos(el_), -math.sin(az_) * math.cos(el_), math.sin(el_)])
    fwd = -e_
    rt = np.cross([0, 0, 1.0], fwd)
    rt /= np.linalg.norm(rt)
    u_ = np.cross(fwd, rt)
    ang = math.degrees(math.atan2(up_[0], -up_[1])) - math.degrees(math.atan2(rt[2], u_[2]))
    from PIL import Image
    im = [Image.fromarray(c.astype(np.float32)).rotate(-ang, Image.BILINEAR) for c in (*np.moveaxis(a, 2, 0), alpha)]
    q = np.dstack([np.asarray(c) for c in im]).astype(float)
    col = q[..., :3]
    lit = .35 + .65 * float(sh.lit((at + [[0, .5 * metres, 0]]), .02)[0])
    x0, y0 = int(c[0, 0] - n / 2), int(c[0, 1] - n / 2)
    h, w = zb.shape
    ys, xs = slice(max(y0, 0), min(y0 + n, h)), slice(max(x0, 0), min(x0 + n, w))
    if ys.stop <= ys.start or xs.stop <= xs.start:
        return
    q, col = q[ys.start - y0:ys.stop - y0, xs.start - x0:xs.stop - x0], col[ys.start - y0:ys.stop - y0, xs.start - x0:xs.stop - x0]
    front = (zb[ys, xs] < 1 / k[0]) * q[..., 3]
    far = max((-at[2]) * 1.02, 0)
    keep = np.exp(-np.array([.42, .20, .24]) * far)
    pic[ys, xs] = pic[ys, xs] * (1 - front[..., None]) + (col * lit * keep + np.array([.075, .092, .098]) * (1 - keep) * q[..., 3:]) * (front / np.maximum(q[..., 3], 1e-3))[..., None]


def eye_scale(k, eye):
    from aquarium.service.world.tank_shell import K
    return (eye[2] / K) / k


def close(out, names=None):
    from PIL import Image, ImageDraw
    from aquarium.tools.goldfish_sketch import _font
    a, b = tanks()["south-screen"], tanks()["north-screen"]
    shots = [("castle", "south-screen", "the castle", (-.28, .37, -.396), (.15, .16, 1), .62), ("castle", "south-screen", "the castle, nearer", (-.40, .47, -.396), (.5, .1, 1), .24), ("pot", "north-screen", "the pot", (-.346, .23, -.42), (.1, .30, 1), .30),
             ("gravel", "south-screen", "gravel at the glass", (.10, .10, -.10), (.1, .45, 1), .22), ("stones", "north-screen", "stones", (.36, .24, -.38), (-.1, .28, 1), .62), ("leaves", "north-screen", "broad leaves", (.314, .44, -.408), (.2, .25, 1), .36),
             ("grass", "south-screen", "ribbon grass", (-.60, .50, -.52), (.2, .05, 1), .62), ("grass", "north-screen", "ribbon grass, near", (.66, .45, -.52), (-.2, .1, 1), .20)]
    pics, made = [], {}
    for name, screen, title, mid, way, across in shots:
        if names and name not in names:
            continue
        t = {"south-screen": a, "north-screen": b}[screen]
        if (name, screen) not in made:
            made[name, screen] = {"castle": lambda: castle(t), "pot": lambda: pot(t), "gravel": lambda: gravel(t, 1.0), "stones": lambda: join([stone(t, k) for k in range(len(t["stones"]))]),      # noqa: B023
                                  "grass": lambda: join([grass(t, k) for k in range(len(t["grass"]))]), "leaves": lambda: join([leaves(t, k) for k in range(len(t["leaves"]))])}[name]()      # noqa: B023
        if ("bed", screen) not in made:
            made["bed", screen] = made.get(("gravel", screen)) or gravel(t, 2.2)
        things = {name: made[name, screen], "gravel": made["bed", screen]}
        p = Image.fromarray(near(things, mid, way, across))
        ImageDraw.Draw(p).text((8, 6), f"{title}: {len(made[name, screen].faces)} triangles", fill=(255, 226, 150), font=_font(16))
        pics.append(np.asarray(p))
        print(title, len(made[name, screen].faces), flush=True)
    while len(pics) % 4 and len(pics) > 4:
        pics.append(np.zeros_like(pics[0]))
    rows = [np.concatenate(pics[i:i + 4], 1) for i in range(0, len(pics), 4)]
    Image.fromarray(np.concatenate(rows)).save(out, quality=90)
    print("wrote", out)


def export():
    """Meshes and maps into <workspace>/assets/goldfish, and shapes.json there as scene_glb.write_spec takes them; the fish's rows with them; then <view>.json itself."""
    from PIL import Image
    from aquarium.tools import goldfish_v2_fish as G
    from aquarium.tools import scene_glb as Z
    from aquarium.tools.assets_gltf import linear_to_srgb
    out, spec, table = Z.folder("goldfish"), {"meshes": {}, "maps": {}, "numbers": {}}, []
    fish_rows = G.export()
    spec["meshes"] |= fish_rows["meshes"]
    spec["maps"] |= fish_rows["maps"]
    spec["numbers"] |= fish_rows["numbers"]
    H, c, rough = gravel_tile()
    gx, gy = gravel_relief()                                                                          # all of the grains' relief: the mesh's normals are the bed's
    n = np.stack([-gx, gy, np.ones_like(gx)], -1)                                                    # green up, as the shared maps have it
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    low = np.clip((H - np.percentile(H, 4)) / (np.percentile(H, 70) - np.percentile(H, 4)), 0, 1)
    byte = lambda a: np.rint(np.clip(a, 0, 1) * 255).astype(np.uint8)      # noqa: E731
    for name, a, sort in (("BC", byte(linear_to_srgb(c)), "color"), ("N", byte(n * .5 + .5), "normal"), ("ORM", byte(np.stack([.35 + .65 * low, rough, 0 * low], -1)), "linear")):
        t = f"T_Goldfish_Gravel_{name}"
        Image.fromarray(a).save(out / f"{t}.png")
        spec["maps"][t] = (f"{t}.png", sort)
    material = {"gravel": "Set_Gravel", "stones": "Set_Stone", "castle": "Set_Resin", "pot": "Set_Clay", "grass": "Set_Leaf", "leaves": "Set_Leaf"}
    for screen, tag in (("south-screen", "Castle"), ("north-screen", "Stones")):
        for name, m in meshes(screen).items():
            mesh = f"SM_Goldfish_{tag}Tank_{name.capitalize()}"
            uv = m.uv / TILE if name == "gravel" else m.uv
            Z.glb(out / f"{mesh}.glb", mesh, m.points, m.faces, m.normals, [uv, m.two], m.colours, quiet=True)
            bad, q = Z.mesh_faults(mesh, out / f"{mesh}.glb", 2)
            if bad:
                raise ValueError(bad)
            spec["meshes"][mesh] = {"material": material[name], "nanite": True, "uv_sets": 2}
            table.append((mesh, f"{len(m.faces)} triangles", "x".join(f"{v:.2f}" for v in m.points.max(0) - m.points.min(0)) + " m", f"winding {q['winding_agrees']}, no size {q['flat_faces']}", f"{(out / f'{mesh}.glb').stat().st_size / 1e6:.0f} MB"))
    (out / "shapes.json").write_text(json.dumps(spec, indent=1, default=float))
    for t in table:
        print(*t, sep=" | ", flush=True)
    Z.write_spec("goldfish", spec["meshes"], spec["maps"], spec["numbers"])


def export_set(fine: float) -> None:
    """Only the set's meshes again, `fine` times coarser in each direction (2: a quarter of the triangles), into the same files; the fish, its paints and the gravel's
    maps as they are. For a build session that imports slowly (25 Dec: about 0.12 minutes a thousand triangles): the grains are in the gravel's maps, the mesh
    carries only the lumps. Then `goldfish_engine spec` writes goldfish.json again."""
    from aquarium.tools import scene_glb as Z
    out = Z.folder("goldfish")
    spec = json.loads((out / "shapes.json").read_text())
    for screen, tag in (("south-screen", "Castle"), ("north-screen", "Stones")):
        for name, m in meshes(screen, fine).items():
            mesh = f"SM_Goldfish_{tag}Tank_{name.capitalize()}"
            uv = m.uv / TILE if name == "gravel" else m.uv
            Z.glb(out / f"{mesh}.glb", mesh, m.points, m.faces, m.normals, [uv, m.two], m.colours, quiet=True)
            bad, q = Z.mesh_faults(mesh, out / f"{mesh}.glb", 2)
            if bad:
                raise ValueError(bad)
            print(mesh, len(m.faces), "triangles", f"{(out / f'{mesh}.glb').stat().st_size / 1e6:.1f} MB", flush=True)
    (out / "shapes.json").write_text(json.dumps(spec, indent=1, default=float))


def main(a):
    from PIL import Image
    if a[:1] == ["close"]:
        close(a[1], a[2:] or None)
    elif a[:1] == ["tv"]:
        px, bare = int(a[2]) if len(a) > 2 else 1280, "bare" in a
        Image.fromarray(np.concatenate([tv(s, px, 2, 1920 / px if px < 1920 else 1.0, bare) for s in ("south-screen", "north-screen")], 1)).save(a[1], quality=92)
        print("wrote", a[1])
    elif a[:1] == ["window"]:
        Image.fromarray(tv(a[2], int(a[6]), 2, 1.0, crop=(float(a[3]), float(a[4]), float(a[5])))).save(a[1], quality=93)
        print("wrote", a[1])
    elif a[:1] == ["export"]:
        export()
    elif a[:1] == ["export-set"]:
        export_set(float(a[1]))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    from aquarium.tools import goldfish_props
    goldfish_props.main(sys.argv[1:])
