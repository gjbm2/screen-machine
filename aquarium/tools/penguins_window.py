"""The penguins' pool as meshes and maps: its floor, its rocks, grille and inlet, the leaf, and a test board (the window itself is the TV's curved panel, which the
engine draws as a bend of everything else: aquarium/unreal/Shaders/penguins_lens.hlsl).

    aquarium/tools/builder_cpu.sh python -m aquarium.tools.penguins_window export      # meshes and maps into <workspace>/assets/penguins/

Where everything stands is the scene's file (aquarium/scene/penguins.json) and its pool (aquarium/service/world/penguins_set.py), not repeated here. What it looks like is from the owner's picture of London's window (dark red-brown sculpted rock,
cracked, a slab course above; a pale concrete rim, pitted and stained, with an arc of ochre round its top; a pale floor scoured in streaks; a leaf on the surface), from
its film at 2:43 (the same window), and from the open photographs in references/photos-set.jpg.

Metres; x to the viewer's right, y up, z towards the viewer, the TV's surface at z = 0. Rocks stand on y = 0 at their own middle.
"""
from __future__ import annotations

import functools
import sys

import numpy as np
from numba import njit
from PIL import Image
from scipy.ndimage import gaussian_filter

from aquarium.service.world import base
from aquarium.service.world import penguins_set as PS
from aquarium.tools import penguins_sketch as K
from aquarium.tools import scene_film as F

rgb = lambda *v: np.array(v, np.float32)
SET = K.SCENE["set"]
WALL_MAP, RIM_MAP, STONE_MAP = (2048, 4096), (1024, 4096), (2048, 2048)       # rows, columns
STONE_SIDE, FLOOR_SIDE = 1.2, 3.0             # metres over which the stone's and the floor's maps repeat


def ss(a, b, x):
    t = np.clip((np.asarray(x) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------------------------------------------------- noise

_R = np.random.default_rng(77).uniform(0, 1, (256, 256))
_J = np.random.default_rng(78).uniform(0, 1, (256, 256, 3))


@njit(cache=True, fastmath=True)
def _n(x, y, px, py, shift):
    """Smooth noise 0..1 that repeats after px, py whole steps."""
    fi, fj = np.floor(x), np.floor(y)
    u, v = x - fi, y - fj
    i, j = int(fi) % px, int(fj) % py
    i1, j1 = (i + 1) % px, (j + 1) % py
    i, i1, j, j1 = (i + shift) & 255, (i1 + shift) & 255, (j + 3 * shift) & 255, (j1 + 3 * shift) & 255
    u, v = u * u * u * (u * (6 * u - 15) + 10), v * v * v * (v * (6 * v - 15) + 10)
    a, b, c, d = _R[i, j], _R[i1, j], _R[i, j1], _R[i1, j1]
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v


@njit(cache=True, fastmath=True)
def fbm(h, w, nx, ny, octaves, gain, shift, ridged, bend):
    """h x w of noise over nx by ny steps, joined at its edges. ridged: sharp crests. bend: how far it is dragged about by a slower noise."""
    out = np.empty((h, w), np.float32)
    for y in range(h):
        for x in range(w):
            u, v = (x + .5) / w * nx, (y + .5) / h * ny
            if bend:
                a, b = _n(u, v, nx, ny, shift + 50) - .5, _n(u, v, nx, ny, shift + 90) - .5
                u, v = u + bend * a, v + bend * b
            q, amp, tot, px, py = 0.0, 1.0, 0.0, nx, ny
            for o in range(octaves):
                n = _n(u, v, px, py, shift + 7 * o)
                if ridged:
                    n = 1 - abs(2 * n - 1)
                    n = n * n
                q += amp * n
                tot += amp
                amp *= gain
                u, v, px, py = u * 2, v * 2, px * 2, py * 2
            out[y, x] = q / tot
    return out


@njit(cache=True, fastmath=True)
def cells(h, w, nx, ny, shift, bend):
    """(distance to the nearest edge between scattered cells, each cell's own number), joined at the edges: broken stone."""
    edge, own = np.empty((h, w), np.float32), np.empty((h, w), np.float32)
    for y in range(h):
        for x in range(w):
            u, v = (x + .5) / w * nx, (y + .5) / h * ny
            u, v = u + bend * (_n(u * 2, v * 2, nx * 2, ny * 2, shift + 11) - .5), v + bend * (_n(u * 2, v * 2, nx * 2, ny * 2, shift + 23) - .5)
            iu, iv = int(np.floor(u)), int(np.floor(v))
            d1, d2, k = 9.0, 9.0, 0.0
            for a in range(-2, 3):
                for b in range(-2, 3):
                    i, j = (iu + a) % nx, (iv + b) % ny
                    ox, oy, oz = _J[(i + shift) & 255, (j + 2 * shift) & 255]
                    d = np.sqrt((iu + a + ox - u) ** 2 + (iv + b + oy - v) ** 2)
                    if d < d1:
                        d2, d1, k = d1, d, oz
                    elif d < d2:
                        d2 = d
            edge[y, x], own[y, x] = d2 - d1, k
    return edge, own


def tilt(relief, dx, dy, wrap=True):
    """A normal map 0..1 (x along the columns, y down the rows) from metres of relief."""
    if wrap:
        gx, gy = (np.roll(relief, -1, 1) - np.roll(relief, 1, 1)) / (2 * dx), (np.roll(relief, -1, 0) - np.roll(relief, 1, 0)) / (2 * dy)
    else:
        gy, gx = np.gradient(relief, dy, dx)
    n = np.stack([-gx, -gy, np.ones_like(gx)], -1).astype(np.float32)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) * .5 + .5


def _blend(c, other, amount):
    return c + (other - c) * np.clip(amount, 0, 1)[..., None]


@functools.lru_cache(2)
def stone():
    """The pool's rockwork, a square that repeats: sculpted concrete, brown grey, slimed with algae."""
    h, w = STONE_MAP
    big, rough = fbm(h, w, 4, 4, 5, .5, 121, False, 1.0), fbm(h, w, 14, 14, 6, .55, 122, False, .8)
    ridge = fbm(h, w, 7, 7, 5, .5, 123, True, 1.0)
    edge, own = cells(h, w, 5, 5, 124, 1.0)
    crack = ss(.040, .006, edge) * ss(.40, .60, fbm(h, w, 5, 5, 2, .5, 125, False, 0))
    grit = fbm(h, w, 200, 200, 3, .6, 126, False, 0)
    c = rgb(.36, .285, .21) * (.60 + .75 * big)[..., None] * (.85 + .3 * own)[..., None]
    c = _blend(c, rgb(.58, .51, .41), .60 * ss(.50, .80, ridge))
    slime = ss(.42, .68, fbm(h, w, 6, 6, 6, .58, 127, False, .8))
    c = _blend(c, rgb(.085, .105, .055) * (.7 + .6 * rough)[..., None], .75 * slime)
    c = c * (1 - .65 * crack)[..., None] * (.82 + .36 * grit)[..., None] * (.75 + .5 * rough)[..., None]
    relief = .010 * ridge + .012 * rough + .010 * big - .014 * crack + .0010 * grit + .003 * own
    return {"colour": np.clip(c, .002, 1), "normal": tilt(relief, STONE_SIDE / w, STONE_SIDE / h), "relief": relief, "wet": np.clip(.70 - .2 * slime, .1, 1).astype(np.float32)}


@functools.lru_cache(1)
def floor_map():
    """The pool's floor, a square that repeats: pale painted concrete, scoured by brushes, algae in the hollows, dirt, a few dark specks."""
    h, w = STONE_MAP
    big, mid = fbm(h, w, 3, 3, 5, .5, 141, False, 1.2), fbm(h, w, 12, 12, 5, .55, 142, False, .8)
    brush = .5 * fbm(h, w, 90, 5, 4, .55, 143, False, 1.0) + .5 * fbm(h, w, 34, 4, 4, .55, 144, False, 1.4)             # streaks run away from the window (down the rows)
    grit = fbm(h, w, 300, 300, 2, .6, 145, False, 0)
    c = rgb(.66, .70, .66) * (.80 + .30 * big)[..., None] * (.93 + .14 * grit)[..., None]
    alga = ss(.50, .66, .55 * brush + .45 * mid + .10 * (big - .5))
    c = _blend(c, rgb(.24, .30, .20), .62 * alga)
    c = _blend(c, rgb(.40, .43, .36), .5 * ss(.52, .70, big))
    c = _blend(c, rgb(.80, .83, .80), .55 * ss(.55, .70, 1 - brush) * ss(.4, .6, mid))
    patch, own = cells(h, w, 7, 7, 146, 1.6)
    bald = (own > .90) * ss(.03, .10, patch) * ss(.45, .55, mid)
    c = _blend(c, rgb(.33, .34, .31), .55 * bald)                              # paint gone
    speck, k = cells(h, w, 46, 46, 147, .3)
    rng = np.random.default_rng(9)
    dots = np.zeros((h, w), np.float32)
    for _ in range(520):
        y, x, r = rng.integers(8, h - 8), rng.integers(8, w - 8), rng.uniform(.8, 3.4)
        yy, xx = np.mgrid[-7:8, -7:8]
        a = rng.uniform(0, np.pi)
        d = np.hypot((xx * np.cos(a) + yy * np.sin(a)) / rng.uniform(1, 2.2), -xx * np.sin(a) + yy * np.cos(a))
        dots[y - 7:y + 8, x - 7:x + 8] = np.maximum(dots[y - 7:y + 8, x - 7:x + 8], ss(r + .6, r - .4, d))
    c = _blend(c, rgb(.055, .050, .030), .85 * dots)
    relief = .0016 * mid + .0012 * brush + .004 * big + .0004 * grit + .0010 * dots
    return {"colour": np.clip(c, .002, 1), "normal": tilt(relief, FLOOR_SIDE / w, FLOOR_SIDE / h), "wet": np.full((h, w), .8, np.float32)}


def the_pool():
    return PS.Pool(K.SCENE, PS.ring_middle(K.SCENE["window"]))


def grid_mesh(wide=3.0, tall=1.8, cell=.025):
    """The test board (aq_penguins.grid): flat, facing the viewer (+z), its middle at its origin, a point every 2.5 cm so that the panel's bend, which moves
    points, shows inside each 5 cm square as it would on anything else; UV 0..1 across it."""
    x, y = np.arange(-wide / 2, wide / 2 + 1e-6, cell), np.arange(-tall / 2, tall / 2 + 1e-6, cell)
    Y, X = np.meshgrid(y, x, indexing="ij")
    P = np.stack([X, Y, np.zeros_like(X)], -1).reshape(-1, 3)
    n = len(x)
    i, j = np.meshgrid(np.arange(len(y) - 1), np.arange(n - 1), indexing="ij")
    a, b, c, d = i * n + j, i * n + j + 1, (i + 1) * n + j, (i + 1) * n + j + 1
    f = np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]).reshape(-1, 3)
    return P, f, np.stack([(P[:, 0] + wide / 2) / wide, 1 - (P[:, 1] + tall / 2) / tall], 1)


def floor_mesh(pool, step=(.16, .13)):
    """The pool's floor and banks. Its map is laid from above: a point's place on the map is (x, -z) / FLOOR_SIDE."""
    x = np.arange(SET["left"], SET["right"] + .01, step[0])
    o = np.concatenate([np.arange(-.36, 4.0, step[1] * .6), np.arange(4.0, SET["far"] + .01, step[1] * 1.5)])
    O, X = np.meshgrid(o, x, indexing="ij")
    z = -(O + pool.deep)
    y = pool.floor(X.ravel(), z.ravel()).reshape(X.shape)
    y = y + .012 * (F_noise(X * .9, z * .9) - .5) * 2 + .006 * (F_noise(X * 2.7 + 9, z * 2.7) - .5) * 2
    P = np.stack([X, y, z], -1).reshape(-1, 3)
    n = len(x)
    i, j = np.meshgrid(np.arange(len(o) - 1), np.arange(n - 1), indexing="ij")
    a, b, c, d = i * n + j, i * n + j + 1, (i + 1) * n + j, (i + 1) * n + j + 1
    f = np.concatenate([np.stack([a, b, d], -1), np.stack([a, d, c], -1)]).reshape(-1, 3)
    return P, f, np.stack([P[:, 0], -P[:, 2]], 1) / FLOOR_SIDE


@njit(cache=True)
def _field(x, y):
    out = np.empty(x.shape)
    a, b, o = x.ravel(), y.ravel(), out.ravel()
    for i in range(len(a)):
        o[i] = F.noise(a[i], b[i])
    return o.reshape(x.shape)


def F_noise(x, y):
    return _field(np.ascontiguousarray(x, np.float64), np.ascontiguousarray(y, np.float64))


def _sphere(n):
    """An evenly spread ball: a cube's faces, blown up."""
    g = np.tan(np.linspace(-1, 1, n) * np.pi / 4)
    a, b = np.meshgrid(g, g, indexing="ij")
    P, faces, k = [], [], 0
    one = np.ones_like(a)
    for ax, sg in ((0, 1), (0, -1), (1, 1), (1, -1), (2, 1), (2, -1)):
        q = [None, None, None]
        q[ax], q[(ax + 1) % 3], q[(ax + 2) % 3] = one * sg, a * sg, b
        P.append(np.stack(q, -1).reshape(-1, 3))
        i, j = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing="ij")
        c = k + i * n + j
        faces.append(np.concatenate([np.stack([c, c + n, c + n + 1], -1), np.stack([c, c + n + 1, c + 1], -1)]).reshape(-1, 3))
        k += n * n
    P = np.concatenate(P)
    P, same = np.unique(np.round(P / np.linalg.norm(P, axis=1, keepdims=True), 7), axis=0, return_inverse=True)
    return P, same.ravel()[np.concatenate(faces)]


# each shape of the scene file's set.shapes (its radii x, y, z at size 1; how far its middle stands above its foot), and its seed: a slim stack, a broad one, two
# boulders, two low humps, a long low shelf, an island
SEEDS = {"StackA": 21, "StackB": 5, "BoulderA": 8, "BoulderB": 9, "HumpA": 12, "HumpB": 14, "Ledge": 31, "Island": 33}
ROCKS = {k: (tuple(r), up, SEEDS[k]) for k, (r, up) in SET["shapes"].items()}


def rock(name, n=44):
    """Sculpted rock, as a zoo's builders make it after a sea cliff: several broken blocks grown into one another, each a lump cut by flat faces, worn at its edges, with cracks
    along its bedding, which is tilted."""
    r, up, seed = ROCKS[name]
    P, f = _sphere(n)
    rng = np.random.default_rng(seed)
    size, tall = float(np.mean(r)), ss(.9, 1.6, r[1] / r[0])
    warp = lambda s, k, q: (F_noise(q[:, 0] * s + 13 * k + seed, q[:, 1] * s + q[:, 2] * s * .8 + 5 * k) - .5) * 2
    d = P + .10 * np.stack([warp(1.7, c + 20, P) for c in range(3)], 1)         # no face is quite flat
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    bed = np.array([rng.normal(0, .22), 1.0, rng.normal(0, .22)])
    bed /= np.linalg.norm(bed)
    best, second = np.zeros(len(P)), np.zeros(len(P))
    for b in range(6 if tall > .5 else 5):
        c = rng.uniform(-1, 1, 3) * [.40, .42 if tall > .5 else .20, .40]       # each block about its own middle, all holding the rock's middle: so one ball can be blown up into them
        t = np.full(len(P), 9.0)
        turn = rng.uniform(0, np.pi)
        sides = [(np.cos(turn + a) + rng.normal(0, .12), rng.normal(.10, .16), np.sin(turn + a) + rng.normal(0, .12)) for a in np.arange(5) * 2 * np.pi / 5 + rng.normal(0, .22, 5)]
        for m, off in [(q, rng.uniform(.42, .60)) for q in sides] + [(bed, rng.uniform(.34, .62)), (-bed, .8), (rng.normal(0, 1, 3), .62), (rng.normal(0, 1, 3) + [0, 1, 0], .60)]:
            m = np.asarray(m) / np.linalg.norm(m)
            on = d @ m
            t = np.minimum(t, np.where(on > .02, (off + max(float(m @ c), -off + .12)) / np.maximum(on, .02), 9.0))
        t = np.minimum(t, 1.12)
        second = np.where(t > best, best, np.maximum(second, t))
        best = np.maximum(best, t)
    q = P * best[:, None] * r
    q[:, [0, 2]] *= (1 + .55 * ss(-.25, -.95, P[:, 1]))[:, None]                # a foot as broad as itself
    seam = np.exp(-((best - second) / .035) ** 2)                               # where two blocks meet there is a cleft
    lay = (q @ bed) / (.30 * size ** .7) + .22 * warp(1.6 / size, 5, q)         # the bedding: thin cracks, uneven, some of them only
    crack = np.exp(-(np.abs(lay - np.round(lay)) / .05) ** 2) * ss(-.1, .5, warp(1.3 / size, 6, q))
    k = 1 - .055 * seam - .040 * crack + .060 * warp(1.6 / size, 1, q) + .034 * warp(4.0 / size ** .5, 2, q) + .016 * warp(10.0, 3, q)
    q = q * k[:, None]
    q[:, 1] += up
    keep = (q[f][:, :, 1] > -.12).any(1)                                       # what lies in the floor is left out
    use, g = np.unique(f[keep], return_inverse=True)
    return q[use], g.reshape(-1, 3)


def boxes(items):
    """Plain boxes: (middle, half sizes) each."""
    P, faces = [], []
    c = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
    q = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    k = 0
    for mid, half in items:
        for f in q:
            P.append(np.asarray(mid) + c[list(f)] * half)
            faces += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
            k += 4
    return np.concatenate(P), np.array(faces)


def grille():
    """The floor drain: a dark frame with bars, its top at y = 0, about (0, 0, 0). The hole under it is the box at the bottom."""
    wide, long = K.GRILLE[1] - K.GRILLE[0], K.GRILLE[3] - K.GRILLE[2]
    it = [((0, -.030, 0), (wide / 2, .004, long / 2))]
    for s in (-1, 1):
        it += [((s * (wide / 2 - .02), -.004, 0), (.022, .010, long / 2)), ((0, -.004, s * (long / 2 - .02)), (wide / 2, .010, .022))]
    n = 26
    it += [((-wide / 2 + (k + .5) * wide / n, -.008, 0), (.0085, .008, long / 2 - .02)) for k in range(n)]
    it += [((0, -.012, z), (wide / 2 - .02, .006, .010)) for z in (-long / 6, long / 6)]
    return boxes(it)


def pipe(around=20):
    """The inlet: a short upright of grey pipe with a collar and a slotted cap."""
    r, h = SET["pipe"]["radius"], SET["pipe"]["high"]
    prof = np.array([(r * 1.55, 0), (r * 1.55, .018), (r * 1.05, .022), (r, .030), (r, h * .58), (r * 1.16, h * .59), (r * 1.16, h * .67), (r, h * .68), (r, h * .90), (r * 1.10, h * .91), (r * 1.10, h * .985),
                     (r * 1.02, h), (.001, h)])
    a = np.linspace(0, 2 * np.pi, around + 1)
    P = np.stack([prof[:, :1] * np.cos(a), np.repeat(prof[:, 1:], around + 1, 1), prof[:, :1] * np.sin(a)], -1).reshape(-1, 3)
    n = around + 1
    i, j = np.meshgrid(np.arange(len(prof) - 1), np.arange(around), indexing="ij")
    a_, b_, c_, d_ = i * n + j, i * n + j + 1, (i + 1) * n + j, (i + 1) * n + j + 1
    return P, np.concatenate([np.stack([a_, d_, b_], -1), np.stack([a_, c_, d_], -1)]).reshape(-1, 3)


def leaf(seed=2):
    """A fallen plane leaf, five lobed, 11 cm across, curled a little at its edges: flat in x and z, its upper side up. (points, faces, uv, colours, linear)"""
    rng = np.random.default_rng(seed)
    t = np.linspace(-np.pi * .93, np.pi * .93, 71)
    lobes = np.array([(0, 1.0, .20), (.95, .84, .20), (-.95, .84, .20), (1.95, .56, .24), (-1.95, .56, .24)])
    r = .34 + np.max([h * np.exp(-np.abs((t - a) / w / 1.25) ** 1.25) for a, h, w in lobes], 0) * .70
    r *= 1 + .045 * np.sin(t * 21) + .03 * rng.normal(0, 1, len(t))
    r *= .058
    rings = [.0, .35, .7, .9, 1.0]
    P, col = [], []
    for k in rings:
        x, z = r * k * np.sin(t), -r * k * np.cos(t)
        vein = np.max([np.exp(-((t - a) / .07) ** 2) for a, _, _ in lobes], 0)
        P.append(np.stack([x, .010 * (k ** 2) * (.6 + .5 * np.sin(2 * t + 1)) * (r / .058) + .0008 * vein, z], 1))
        base = rgb(.62, .235, .030) * (1 - .45 * k ** 3 * (.5 + .5 * np.sin(5 * t + 2)))[:, None] + vein[:, None] * rgb(.16, .10, .02)
        col.append(base)
    n = len(t)
    f = [(k * n + i, k * n + i + 1, (k + 1) * n + i + 1) for k in range(len(rings) - 1) for i in range(n - 1)] + [(k * n + i, (k + 1) * n + i + 1, (k + 1) * n + i) for k in range(len(rings) - 1) for i in range(n - 1)]
    P, col = np.concatenate(P), np.concatenate(col)
    s = np.array([[-.0009, 0, .004], [.0009, 0, .004], [-.0007, .004, .062], [.0007, .004, .062]])           # its stalk
    f += [(len(P), len(P) + 1, len(P) + 3), (len(P), len(P) + 3, len(P) + 2)]
    return np.concatenate([P, s]), np.array(f), np.concatenate([P, s])[:, [0, 2]] / .13 + .5, np.concatenate([col, np.tile(rgb(.36, .17, .04), (4, 1))])


# ------------------------------------------------------------------------------------------------------------- keeping them

def srgb(a):
    from aquarium.tools.penguins_bird_skin import srgb as s
    return s(a)


def maps():
    """All the set's maps as bytes, kept until this file changes."""
    def make():
        out = {}
        for name, m in (("stone", stone), ("floor", floor_map)):
            q = m()
            out[name], out[name + "_n"] = srgb(q["colour"]), (q["normal"] * 255 + .5).astype(np.uint8)
            more = q.get("edge", np.zeros_like(q["wet"]))
            out[name + "_m"] = (np.stack([q["wet"], np.full_like(q["wet"], .5), 0 * more], -1) * 255 + .5).astype(np.uint8)
        return out
    return F.kept("penguins-set", make, __file__, base.SCENES / "penguins.json")


def export():
    from aquarium.tools import scene_glb as G
    out = G.folder("penguins")
    pool = the_pool()

    def put(name, P, f, uv, col=None):
        n = G.smooth(P, f)
        G.glb(out / f"SM_Penguins_{name}.glb", f"SM_Penguins_{name}", P, f, n, [uv], np.ones((len(P), 4)) if col is None else col)
        print("   size", np.round(np.ptp(P, axis=0), 3))
    put("Floor", *floor_mesh(pool))
    for name in ROCKS:
        for level, n in ((0, 44), (1, 18)):
            P, f = rock(name, n)
            put(f"Rock_{name}" + (f"_L{level}" if level else ""), P, f, P[:, [0, 1]] / STONE_SIDE)
    for name, (P, f) in (("Grille", grille()), ("Inlet", pipe())):
        put(name, P, f, P[:, [0, 2]])
    P, f, uv, col = leaf()
    put("Leaf", P, f, uv, np.concatenate([np.clip(col, 0, 1) ** (1 / 2.2), np.ones((len(P), 1))], 1))
    put("Grid", *grid_mesh())
    names = {"stone": "T_Penguins_Stone", "floor": "T_Penguins_Floor"}
    for k, a in maps().items():
        base, _, kind = k.partition("_")
        Image.fromarray(a).save(out / f"{names[base]}_{kind.upper() or 'C'}.png")


if __name__ == "__main__":
    if sys.argv[1:] != ["export"]:
        raise SystemExit(__doc__)
    export()
