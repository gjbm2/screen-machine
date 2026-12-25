"""The giant grouper's fins, built from their rays: where each ray runs, the edge they leave (scalloped between their tips, a few nicks), how high
they stand from the web, and the marks on them, painted as one map to a fin. The mesh (bigtank_grouper.shape) takes the edge from here, the sheet
(bigtank_export_grouper.maps) and the processor's own pictures the maps: both show the same fin.

Beside photographs (bigtank_grouper.py names them; "GiantGrouper018" has the side fin close): the web is dark brown-black; the marks are thin
broken streaks along the rays, a few millimetres wide, of every length, thick in one place and sparse in the next, and gone at the root and the
rim; the rays stand as ridges and each parts in two on its way out; the edge is never a clean curve.

A place on a fin is (u, v): 0..1 from its root to its edge, and 0..1 from its front (or upper) edge to its hind one.
"""
from __future__ import annotations

import functools

import numpy as np

from aquarium.tools.bigtank_shark import step
from aquarium.tools.bigtank_shark_skin import fbm

PER = 2250.0                                  # texels to a metre of fin
WEB = np.array([.0118, .0086, .0062])         # the side fins' dark: as dark as the flank under them (linear)
# name: its size in metres out and across, its rays, how much lighter than a side fin it is, its seed
FINS = {"right": (.280, .200, 19, 1.0, 4), "left": (.280, .200, 19, 1.0, 14), "tail": (.280, .300, 17, 4.6, 6), "dorsal": (.130, .750, 26, 4.6, 2),
        "anal": (.115, .280, 11, 4.2, 3), "belly right": (.189, .130, 7, 2.2, 5), "belly left": (.189, .130, 7, 2.2, 15)}
MIDDLE = ("tail", "dorsal", "anal")           # upright, so the lamps graze them; a side fin held out has them square on: its dark is a quarter of theirs
SPINY = (11, .564)                            # the back fin: its spines, and how far along it they reach; soft rays behind them
ROOT = np.array([.062, .051, .040])           # the body's dark, that the tail and the fins of its middle line begin as
MARK = np.array([5.6, 6.3, 6.3])              # a mark, as a multiple of the web it is on
GUTTER = 16
# where each fin's map lies on the sheet, in texels from the free strip's first (bigtank_export_grouper: right of the body's bands)
PLACE = {"right": (0, 0), "left": (0, 466), "tail": (0, 932), "dorsal": (0, 1624), "anal": (326, 1624), "belly right": (0, 3350), "belly left": (0, 3690)}


def size(name):
    """Its map's texels, out and across."""
    out, across = FINS[name][:2]
    return int(round(out * PER)), int(round(across * PER))


def ray_at(name, v):
    """Which ray is at v: whole numbers on the rays, halves midway between them."""
    n = FINS[name][2]
    if name == "dorsal":
        return np.interp(v, [0, SPINY[1], 1], [0, SPINY[0], n])
    return np.asarray(v, float) * n


@functools.lru_cache(None)
def _nicks(name):
    """A few small tears in the web at the edge: (which ray it lies behind, how deep, how wide in rays), its own on each fin."""
    n, seed = FINS[name][2], FINS[name][4]
    rng = np.random.default_rng(700 + seed)
    first = SPINY[0] + 1 if name == "dorsal" else 1
    many = {"right": 2, "left": 3, "tail": 3, "dorsal": 3}.get(name, 1)
    at = rng.choice(np.arange(first, n - 1), many, replace=False) + .5 + rng.uniform(-.15, .15, many)
    return tuple(zip(at, rng.uniform(.035, .085, many), rng.uniform(.20, .38, many)))


def edge(name, u, v):
    """How far out a point really is, as a share of the smooth fin's: the web is drawn in between the rays' tips, no two rays are quite as long, and
    the nicks go in from the edge."""
    r, n, seed = ray_at(name, v), FINS[name][2], FINS[name][4]
    rng = np.random.default_rng(seed)
    uneven = np.interp(r, np.arange(n + 1), rng.uniform(-.022, .012, n + 1))
    soft = step(SPINY[0] - .5, SPINY[0] + 1, r) if name == "dorsal" else 1.0       # between the spines the web hangs in deeper notches of its own
    hang = (.5 - .5 * np.cos(2 * np.pi * r)) * rng.uniform(.15, 1.0, n + 2)[np.clip(np.floor(r), 0, n).astype(int)]      # some webs are taut, some torn back
    e = 1 + uneven * u ** 2 - .026 * soft * hang * u ** 5
    for at, deep, wide in _nicks(name):
        e = e - deep * np.maximum(1 - np.abs(r - at) / wide, 0) ** .8 * u ** 7
    return e


def ridge(name, u, v):
    """0 on the web, 1 on a ray. A soft ray parts in two on its way out, and in two again near the edge; a spine does not."""
    r = ray_at(name, v)
    from_ray = np.abs(r - np.round(r))
    soft = 1.0 if name != "dorsal" else step(SPINY[0] - .2, SPINY[0] + .2, r)
    one, two = .25 * step(.34, .80, u) * soft, .115 * step(.66, 1.0, u) * soft
    d = np.abs(np.abs(from_ray - one) - two)
    wide = .175 - .075 * step(.3, .8, u) * soft - .035 * step(.7, 1.0, u) * soft
    return np.exp(-(d / wide) ** 2)


def places(name, k=1):
    """(u, v) of every texel of its map."""
    h, w = (q // k for q in size(name))
    return np.broadcast_arrays(((np.arange(h) + .5) / h)[:, None], ((np.arange(w) + .5) / w)[None])


@functools.lru_cache(None)
def paint(name, k=1):
    """{"colour" (linear), "relief" (metres out of either face), "through" (how much light comes through)}: maps out x across, one texel in k."""
    out, across, n, light, seed = FINS[name]
    u, v = places(name, k)
    x, y = u * out, v * across                                           # metres
    at = lambda a, b, c: np.stack(np.broadcast_arrays(a, b, seed * 3.7 + c), -1)      # noqa: E731
    ray = ridge(name, u, v)
    # the marks: noise drawn out along the rays, pushed about, cut at a level that itself wanders. The rays part, so toward the edge it is finer
    push, pull = fbm(at(x * 55, y * 80, 0), 2, 60 + seed), fbm(at(x * 60, y * 60, 9), 2, 70 + seed)
    a, b = x + .0050 * pull, y + .0022 * push
    long = fbm(at(a * 24, b * 165, 1), 2, 80 + seed)
    short = fbm(at(a * 50, b * 185, 2), 2, 90 + seed)
    fine = fbm(at(a * 72, b * 235, 3), 2, 100 + seed)
    kind = step(-.25, .25, fbm(at(x * 14, y * 16, 4), 2, 110 + seed))
    out_there = step(.45, .95, u + .10 * pull)
    f = long * (1 - kind) + short * kind
    f = f * (1 - .7 * out_there) + fine * .85 * out_there
    much = .22 * fbm(at(x * 11, y * 15, 5), 2, 120 + seed) + .13 * fbm(at(x * 32, y * 32, 6), 2, 130 + seed)
    level = np.maximum(.070 - much, .035 + .05 * long.clip(0)) + .30 * step(.30, .04, u) + .30 * step(.90, 1.0, u + .03 * push)
    if name == "dorsal":                                                 # its spiny part is the body's: darker, sparser
        level = level + .06 * step(.60, .50, v)
    mark = step(level - .075, level + .085, f)
    mark = mark * np.clip(.72 + .55 * fbm(at(x * 60, y * 90, 7), 2, 140 + seed), .25, 1) * step(.02, .42, u)
    # the ground: blotchy, darker at the root and the rim and between the rays
    mid, small = fbm(at(x * 18, y * 22, 8), 3, 20 + seed), fbm(at(x * 160, y * 260, 8), 2, 30 + seed)
    g = light * (1 + .30 * mid + .20 * small) * (1 - .30 * step(.86, 1.0, u)) * (1 - .22 * step(.25, .0, u))
    c = WEB * g[..., None] * (1 + (MARK - 1) * (mark * (.80 if name in MIDDLE else 1))[..., None])
    c = c * (.66 + .46 * ray)[..., None]
    c = c * (1 + np.array([.04, .04, -.22]) * step(.50, 1.05, u + .16 * mid)[..., None])      # yellower toward the edge
    if name not in MIDDLE:                                               # its fleshy root is skin, brown: at the web's dark it was a black patch in the body's shade
        c = c + (.38 * ROOT * (1 + .30 * mid + .20 * small)[..., None] - c) * step(.30, .04, u + .08 * push)[..., None]
    if name in MIDDLE:
        c = c + (ROOT * (1 + .30 * mid + .20 * small)[..., None] - c) * step(.30, .02, u + .06 * push)[..., None]
    # the relief, metres: the rays, low bumps along them (they are jointed), the web's own creases
    joints = fbm(at(x * 260, np.round(ray_at(name, v)) * 7.0 / 10, 11), 1, 150 + seed)
    creases = fbm(at(x * 70, y * 170, 12), 2, 160 + seed)
    high = (.00095 - .00050 * u) * step(.0, .16, u)
    relief = high * ray * (1 + .20 * joints) + .00022 * creases * (1 - .5 * ray) + .00005 * small
    through = step(.12, .75, u) * (1 - .72 * ray) * (1 - .45 * mark)
    return {"colour": np.clip(c, .003, .6).astype(np.float32), "relief": relief.astype(np.float32), "through": through.astype(np.float32)}


def read(name, what, u, v, k=1):
    """A map's values at points of the fin."""
    from scipy.ndimage import map_coordinates
    m = paint(name, k)[what]
    q = [np.asarray(u) * m.shape[0] - .5, np.asarray(v) * m.shape[1] - .5]
    one = lambda a: map_coordinates(a, q, order=1, mode="nearest")        # noqa: E731
    return one(m) if m.ndim == 2 else np.stack([one(m[..., i]) for i in range(m.shape[2])], -1)


def sheet_uv(name, u, v, first, px):
    """Where a point of a fin is on the sheet (0..1 each way). `first`: the free strip's first texel."""
    h, w = size(name)
    x, y = PLACE[name]
    return np.stack([(first + GUTTER + x + np.clip(u, 0, 1) * h) / px, (GUTTER + y + np.clip(v, 0, 1) * w) / px], -1)


def lay(sheet, what, first, fill, turn=None):
    """Write every fin's map into the free strip of a sheet (down it, along the body), edges carried on into the gutters. `turn`: maps -> texels."""
    sheet[:, first:] = fill
    for name in FINS:
        a = paint(name)[what] if turn is None else turn(name)
        a = np.swapaxes(a, 0, 1)                                         # across the fin runs down the sheet, out along it
        a = np.pad(a, ((GUTTER, GUTTER), (GUTTER, GUTTER)) + ((0, 0),) * (a.ndim - 2), "edge")
        x, y = PLACE[name]
        if y + a.shape[0] > sheet.shape[0] or first + x + a.shape[1] > sheet.shape[1]:
            raise SystemExit(f"the {name} fin's map does not fit the sheet")
        sheet[y:y + a.shape[0], first + x:first + x + a.shape[1]] = a
    return sheet
